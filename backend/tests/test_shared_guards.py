from __future__ import annotations

import sqlite3

import pytest

import app.limits as limits
from app.config import Settings
from app.db import Database, MIGRATIONS, RATE_LIMIT_BUCKET_INDEX_SQL, _postgres_schema
from app.limits import (RATE_LIMIT_BUCKET_RETENTION_S, CostGuard, LimitError, RateLimiter)


def test_database_backed_rate_limit_is_shared_between_instances(tmp_path):
    path = str(tmp_path / "shared-limits.db")
    first_db = Database(path)
    second_db = Database(path)
    first = RateLimiter(1, db=first_db, namespace="chat")
    second = RateLimiter(1, db=second_db, namespace="chat")

    first.check("demo-user")
    with pytest.raises(LimitError, match="quá nhanh"):
        second.check("demo-user")
    with first_db.conn() as c:
        tables = {row[0] for row in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        indexes = {row[0] for row in c.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    assert {"rate_limit_buckets", "rate_limit_hits"}.issubset(tables)
    assert "idx_rate_limit_hits_bucket_time" in indexes
    assert "idx_rate_limit_hits_hit_at" in indexes


def test_postgres_schema_contains_shared_rate_limit_tables():
    schema = _postgres_schema()

    assert "CREATE TABLE IF NOT EXISTS rate_limit_buckets" in schema
    assert "CREATE TABLE IF NOT EXISTS rate_limit_hits" in schema
    assert "idx_rate_limit_hits_bucket_time" in schema


def test_database_backed_rate_limit_uses_separate_namespaces(tmp_path):
    db = Database(str(tmp_path / "namespaces.db"))
    chat = RateLimiter(1, db=db, namespace="chat")
    login = RateLimiter(1, db=db, namespace="login")

    chat.check("demo-user")
    login.check("demo-user")


def test_cost_guard_usage_is_shared_between_instances(tmp_path):
    path = str(tmp_path / "shared-cost.db")
    first = CostGuard(Database(path), Settings(daily_cost_cap_usd=1.0, user_daily_cost_cap_usd=0.5))
    second = CostGuard(Database(path), Settings(daily_cost_cap_usd=1.0, user_daily_cost_cap_usd=0.5))

    first.record("demo-user", prompt_tokens=100, completion_tokens=20, cost_usd=0.5)
    assert second.spent("demo-user") == 0.5
    with pytest.raises(LimitError, match="hạn mức"):
        second.check("demo-user")


def test_global_cleanup_prunes_expired_hits_and_stale_buckets_but_keeps_active_window(tmp_path):
    now = {"value": 1_000_000.0}
    db = Database(str(tmp_path / "global-cleanup.db"))
    limiter = RateLimiter(1, 60, clock=lambda: now["value"], db=db, namespace="chat")

    limiter.check("stale")
    now["value"] += RATE_LIMIT_BUCKET_RETENTION_S / 2
    limiter.check("recent")
    now["value"] += RATE_LIMIT_BUCKET_RETENTION_S / 2 + 61
    login_limiter = RateLimiter(1, 300, clock=lambda: now["value"], db=db, namespace="login")
    login_limiter.check("still-active")
    limiter.check("active")

    with db.conn() as c:
        buckets = {row[0] for row in c.execute("SELECT bucket_key FROM rate_limit_buckets")}
        hit_buckets = {row[0] for row in c.execute("SELECT DISTINCT bucket_key FROM rate_limit_hits")}
    assert "chat:stale" not in buckets
    assert "chat:recent" in buckets
    assert "chat:active" in buckets
    assert "chat:stale" not in hit_buckets
    assert "chat:recent" not in hit_buckets
    assert "chat:active" in hit_buckets
    assert "login:still-active" in hit_buckets

    with pytest.raises(LimitError, match="quá nhanh"):
        limiter.check("active")
    with pytest.raises(LimitError, match="quá nhanh"):
        login_limiter.check("still-active")


def test_rate_limit_schema_migrates_existing_sqlite_rows_without_dropping_active_hits(tmp_path):
    path = str(tmp_path / "legacy-rate-limits.db")
    with sqlite3.connect(path) as conn:
        conn.executescript(
            """
            CREATE TABLE rate_limit_buckets (bucket_key TEXT PRIMARY KEY);
            CREATE TABLE rate_limit_hits (
              hit_id TEXT PRIMARY KEY,
              bucket_key TEXT NOT NULL REFERENCES rate_limit_buckets(bucket_key) ON DELETE CASCADE,
              hit_at DOUBLE PRECISION NOT NULL
            );
            INSERT INTO rate_limit_buckets(bucket_key) VALUES ('chat:legacy');
            INSERT INTO rate_limit_hits(hit_id, bucket_key, hit_at) VALUES ('hit-1', 'chat:legacy', 1000000);
            """
        )

    db = Database(path)
    with db.conn() as c:
        columns = {row[1] for row in c.execute("PRAGMA table_info(rate_limit_buckets)")}
        indexes = {row[1] for row in c.execute("PRAGMA index_list(rate_limit_buckets)")}
        bucket = c.execute("SELECT last_seen, window_s FROM rate_limit_buckets WHERE bucket_key = ?",
                           ("chat:legacy",)).fetchone()
    assert {"last_seen", "window_s"}.issubset(columns)
    assert "idx_rate_limit_buckets_last_seen" in indexes
    assert bucket[0] == 1_000_000
    assert bucket[1] >= 60

    limiter = RateLimiter(1, 60, clock=lambda: 1_000_030.0, db=db, namespace="chat")
    with pytest.raises(LimitError, match="quá nhanh"):
        limiter.check("legacy")


def test_postgres_rate_limit_schema_and_migrations_include_global_cleanup_fields():
    schema = _postgres_schema()

    assert "last_seen DOUBLE PRECISION NOT NULL DEFAULT 0" in schema
    assert "window_s DOUBLE PRECISION NOT NULL DEFAULT 86400" in schema
    assert "last_seen" in RATE_LIMIT_BUCKET_INDEX_SQL
    assert "idx_rate_limit_hits_hit_at" in schema
    assert any(table == "rate_limit_buckets" and column == "last_seen" for table, column, _ in MIGRATIONS)
    assert any(table == "rate_limit_buckets" and column == "window_s" for table, column, _ in MIGRATIONS)


def test_global_bucket_cleanup_is_bounded_per_check(tmp_path, monkeypatch):
    monkeypatch.setattr(limits, "RATE_LIMIT_CLEANUP_BATCH_SIZE", 2)
    now = 2_000_000.0
    db = Database(str(tmp_path / "bounded-cleanup.db"))
    with db.conn() as c:
        c.executemany(
            "INSERT INTO rate_limit_buckets(bucket_key, last_seen, window_s) VALUES (?, ?, ?)",
            [(f"stale:{idx}", now - RATE_LIMIT_BUCKET_RETENTION_S - 1, 60) for idx in range(5)],
        )
    limiter = RateLimiter(10, 60, clock=lambda: now, db=db, namespace="chat")

    limiter.check("trigger-one")
    with db.conn() as c:
        remaining = c.execute(
            "SELECT COUNT(*) FROM rate_limit_buckets WHERE bucket_key LIKE 'stale:%'"
        ).fetchone()[0]
    assert remaining == 3

    limiter.check("trigger-two")
    with db.conn() as c:
        remaining = c.execute(
            "SELECT COUNT(*) FROM rate_limit_buckets WHERE bucket_key LIKE 'stale:%'"
        ).fetchone()[0]
    assert remaining == 1
