"""Database backend selection and PostgreSQL adapter contracts."""

from __future__ import annotations

import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.db import Database, _postgres_sql, _postgres_schema


def test_database_defaults_to_sqlite_and_keeps_indexable_rows(tmp_path):
    db = Database(str(tmp_path / "local.db"))

    assert db.dialect == "sqlite"
    with db.conn() as conn:
        conn.execute("INSERT INTO users(username, pw_hash, salt) VALUES (?,?,?)", ("u", "hash", "salt"))
    with db.conn() as conn:
        row = conn.execute("SELECT username, pw_hash FROM users").fetchone()

    assert row[0] == "u"
    assert row["pw_hash"] == "hash"


def test_postgres_sql_translation_preserves_literals_and_converts_placeholders():
    sql = "SELECT '?' AS marker FROM sessions WHERE token_hash = ? AND username = ?"

    assert _postgres_sql(sql) == "SELECT '?' AS marker FROM sessions WHERE token_hash = %s AND username = %s"


def test_postgres_sql_translation_converts_sqlite_insert_ignore():
    sql = "INSERT OR IGNORE INTO users(username, pw_hash, salt) VALUES (?,?,?)"

    assert _postgres_sql(sql) == "INSERT INTO users(username, pw_hash, salt) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING"


def test_postgres_schema_has_native_serial_ids_and_no_sqlite_autoincrement():
    schema = _postgres_schema()

    assert "BIGSERIAL PRIMARY KEY" in schema
    assert "AUTOINCREMENT" not in schema
    assert "CREATE TABLE IF NOT EXISTS rag_sources" in schema
    assert "CREATE TABLE IF NOT EXISTS rag_document_versions" in schema
    assert "CREATE TABLE IF NOT EXISTS rag_chunks" in schema


def test_sqlite_persists_relational_rag_records_across_connections(tmp_path):
    from app.rag.store import ChunkRecord, DocumentVersion, RagStore, SourceRecord

    db = Database(str(tmp_path / "rag.db"))
    store = RagStore(db)
    source = SourceRecord("source-1", "MoMo", "https://example.com/policy")
    store.upsert_source(source)
    version_id = store.save_document_version(DocumentVersion(
        source_id=source.id,
        canonical_url=source.canonical_url,
        title="Policy",
        content_hash="a" * 64,
        retrieved_at="2026-11-30T00:00:00+00:00",
        parser_version="test-v1",
    ))
    store.replace_chunks(version_id, [ChunkRecord(ordinal=0, title="Policy", content="Test content")])

    with db.conn() as conn:
        rows = conn.execute(
            "SELECT s.issuer, d.title, c.content FROM rag_sources s "
            "JOIN rag_document_versions d ON d.source_id = s.id "
            "JOIN rag_chunks c ON c.document_version_id = d.id WHERE s.id = ?",
            (source.id,),
        ).fetchall()

    assert [(row["issuer"], row["title"], row["content"]) for row in rows] == [
        ("MoMo", "Policy", "Test content")
    ]


def test_duplicate_confirmation_rechecks_locked_order_before_consuming_stock(tmp_path, monkeypatch):
    from app import catalog, orders
    from app.seed import seed_catalog

    db = Database(str(tmp_path / "confirm.db"))
    seed_catalog(db)
    item = catalog.search_transport(db, origin="Hà Nội", destination="Huế", limit=1)[0]
    with db.conn() as conn:
        conn.execute("UPDATE transport SET seats_left = 1 WHERE id = ?", (item["id"],))
    draft = orders.create_draft(db, "sqlite-test-user", [{"ref_id": item["id"], "quantity": 1}])

    # Force both callers to observe the draft before either begins its confirmation transaction.
    barrier = threading.Barrier(2)
    thread_state = threading.local()
    original_get_order = orders.get_order

    def synchronized_get_order(database, username, order_id):
        result = original_get_order(database, username, order_id)
        if not getattr(thread_state, "initial_read", False):
            thread_state.initial_read = True
            barrier.wait(timeout=5)
        return result

    monkeypatch.setattr(orders, "get_order", synchronized_get_order)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: orders.confirm(db, "sqlite-test-user", draft["id"]), range(2)))

    assert [result["status"] for result in results] == ["confirmed", "confirmed"]
    with db.conn() as conn:
        remaining = conn.execute("SELECT seats_left FROM transport WHERE id = ?", (item["id"],)).fetchone()[0]
    assert remaining == 0


def test_postgres_backend_uses_parameterized_queries_when_local_test_db_is_configured():
    dsn = os.environ.get("MOMO_TEST_DATABASE_URL", "")
    if not dsn:
        pytest.skip("MOMO_TEST_DATABASE_URL is not configured for a disposable local PostgreSQL database")

    import psycopg
    from psycopg.conninfo import conninfo_to_dict, make_conninfo

    params = conninfo_to_dict(dsn)
    host = params.get("host", "localhost")
    database = params.get("dbname", "")
    assert host in {"localhost", "127.0.0.1", "::1"}, "PostgreSQL integration tests only allow a local host"
    assert database.startswith(("test_", "momo_test_")), "Use a disposable test database name"

    schema = "momo_test_" + uuid.uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(f'CREATE SCHEMA "{schema}"')
    test_dsn = make_conninfo(dsn, options=f"-c search_path={schema}")
    try:
        db = Database(test_dsn)
        with db.conn() as conn:
            conn.execute("INSERT INTO users(username, pw_hash, salt) VALUES (?,?,?)", ("u", "hash", "salt"))
            row = conn.execute("SELECT username FROM users WHERE username = ?", ("u",)).fetchone()
        assert row["username"] == "u"

        # Concurrent confirmation of the same simulated order must consume stock once.
        from app import catalog, orders
        from app.seed import seed_catalog

        seed_catalog(db)
        item = catalog.search_transport(db, origin="Hà Nội", destination="Huế", limit=1)[0]
        with db.conn() as conn:
            conn.execute("UPDATE transport SET seats_left = 1 WHERE id = ?", (item["id"],))
        draft = orders.create_draft(db, "pg-test-user", [{"ref_id": item["id"], "quantity": 1}])
        with ThreadPoolExecutor(max_workers=2) as pool:
            confirmed = list(pool.map(lambda _: orders.confirm(db, "pg-test-user", draft["id"]), range(2)))
        assert all(order["status"] == "confirmed" for order in confirmed)
        with db.conn() as conn:
            remaining = conn.execute("SELECT seats_left FROM transport WHERE id = ?", (item["id"],)).fetchone()[0]
        assert remaining == 0
    finally:
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute(f'DROP SCHEMA "{schema}" CASCADE')
