"""SQLite/PostgreSQL persistence with a fresh connection per unit of work."""

from __future__ import annotations

import sqlite3
import logging
import re
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Sequence


logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, title_norm TEXT NOT NULL,
  venue TEXT NOT NULL, city TEXT NOT NULL, city_norm TEXT NOT NULL, starts_at TEXT NOT NULL,
  price_vnd INTEGER NOT NULL, seats_left INTEGER NOT NULL, rating REAL NOT NULL,
  tags TEXT NOT NULL DEFAULT '[]', tags_norm TEXT NOT NULL DEFAULT '', deeplink TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_city ON events(city_norm, starts_at);

CREATE TABLE IF NOT EXISTS transport (
  id TEXT PRIMARY KEY, mode TEXT NOT NULL, carrier TEXT NOT NULL,
  origin TEXT NOT NULL, origin_norm TEXT NOT NULL, destination TEXT NOT NULL, destination_norm TEXT NOT NULL,
  departs_at TEXT NOT NULL, arrives_at TEXT NOT NULL, price_vnd INTEGER NOT NULL,
  seats_left INTEGER NOT NULL, baggage_kg INTEGER NOT NULL DEFAULT 0, refundable INTEGER NOT NULL DEFAULT 0,
  deeplink TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_transport_route ON transport(origin_norm, destination_norm, departs_at);

CREATE TABLE IF NOT EXISTS lodging (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, name_norm TEXT NOT NULL, kind TEXT NOT NULL,
  city TEXT NOT NULL, city_norm TEXT NOT NULL, price_per_night_vnd INTEGER NOT NULL,
  rooms_left INTEGER NOT NULL, rating REAL NOT NULL, amenities TEXT NOT NULL DEFAULT '[]',
  amenities_norm TEXT NOT NULL DEFAULT '', free_cancellation INTEGER NOT NULL DEFAULT 0, deeplink TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_lodging_city ON lodging(city_norm);

CREATE TABLE IF NOT EXISTS tours (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, name_norm TEXT NOT NULL, city TEXT NOT NULL, city_norm TEXT NOT NULL,
  duration_days REAL NOT NULL, price_per_person_vnd INTEGER NOT NULL, slots_left INTEGER NOT NULL,
  rating REAL NOT NULL, highlights TEXT NOT NULL DEFAULT '[]', highlights_norm TEXT NOT NULL DEFAULT '',
  departs_on TEXT, deeplink TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tours_city ON tours(city_norm);

CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, pw_hash TEXT NOT NULL, salt TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS memory (
  username TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, updated_at TEXT NOT NULL,
  PRIMARY KEY (username, key)
);
CREATE TABLE IF NOT EXISTS orders (
  id TEXT PRIMARY KEY, username TEXT NOT NULL, status TEXT NOT NULL, total_vnd INTEGER NOT NULL,
  created_at TEXT NOT NULL, confirmed_at TEXT
);
CREATE TABLE IF NOT EXISTS order_items (
  order_id TEXT NOT NULL REFERENCES orders(id), ref_id TEXT NOT NULL, kind TEXT NOT NULL,
  title TEXT NOT NULL, quantity INTEGER NOT NULL, unit_price_vnd INTEGER NOT NULL, deeplink TEXT
);
CREATE TABLE IF NOT EXISTS trips (
  id TEXT PRIMARY KEY, username TEXT NOT NULL, name TEXT NOT NULL, budget_vnd INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_trips_user ON trips(username, created_at);
CREATE TABLE IF NOT EXISTS expenses (
  id INTEGER PRIMARY KEY AUTOINCREMENT, trip_id TEXT NOT NULL REFERENCES trips(id), username TEXT NOT NULL,
  label TEXT NOT NULL, amount_vnd INTEGER NOT NULL, category TEXT NOT NULL, paid_by TEXT, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_expenses_trip ON expenses(trip_id);
CREATE TABLE IF NOT EXISTS conversations (
  username TEXT NOT NULL, session_id TEXT NOT NULL, history TEXT NOT NULL, seen_refs TEXT NOT NULL,
  display TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY (username, session_id)
);
CREATE INDEX IF NOT EXISTS idx_conv_user ON conversations(username, updated_at);
CREATE TABLE IF NOT EXISTS cost_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL, day TEXT NOT NULL,
  prompt_tokens INTEGER NOT NULL, completion_tokens INTEGER NOT NULL, cost_usd REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cost_day ON cost_log(day, username);
CREATE TABLE IF NOT EXISTS rate_limit_buckets (
  bucket_key TEXT PRIMARY KEY,
  last_seen DOUBLE PRECISION NOT NULL DEFAULT 0,
  window_s DOUBLE PRECISION NOT NULL DEFAULT 86400
);
CREATE TABLE IF NOT EXISTS rate_limit_hits (
  hit_id TEXT PRIMARY KEY,
  bucket_key TEXT NOT NULL REFERENCES rate_limit_buckets(bucket_key) ON DELETE CASCADE,
  hit_at DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_rate_limit_hits_bucket_time ON rate_limit_hits(bucket_key, hit_at);
CREATE INDEX IF NOT EXISTS idx_rate_limit_hits_hit_at ON rate_limit_hits(hit_at);

CREATE TABLE IF NOT EXISTS rag_sources (
  id TEXT PRIMARY KEY,
  issuer TEXT NOT NULL,
  canonical_url TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'paused', 'retired')),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rag_document_versions (
  id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL REFERENCES rag_sources(id) ON DELETE RESTRICT,
  canonical_url TEXT NOT NULL,
  title TEXT NOT NULL,
  published_at TEXT,
  retrieved_at TEXT NOT NULL,
  last_checked_at TEXT NOT NULL,
  effective_from TEXT,
  effective_until TEXT,
  content_hash TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'superseded', 'expired', 'unavailable', 'pending_review', 'rejected')),
  parser_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE (source_id, canonical_url, content_hash)
);
CREATE INDEX IF NOT EXISTS idx_rag_document_versions_source_status
  ON rag_document_versions(source_id, status, retrieved_at DESC);
CREATE INDEX IF NOT EXISTS idx_rag_document_versions_url_status
  ON rag_document_versions(canonical_url, status, retrieved_at DESC);
CREATE TABLE IF NOT EXISTS rag_chunks (
  id TEXT PRIMARY KEY,
  document_version_id TEXT NOT NULL REFERENCES rag_document_versions(id) ON DELETE RESTRICT,
  ordinal INTEGER NOT NULL CHECK (ordinal >= 0),
  parent_chunk_id TEXT REFERENCES rag_chunks(id) ON DELETE RESTRICT,
  title TEXT NOT NULL,
  heading TEXT NOT NULL DEFAULT '',
  content TEXT NOT NULL,
  content_norm TEXT NOT NULL,
  char_start INTEGER,
  char_end INTEGER,
  created_at TEXT NOT NULL,
  UNIQUE (document_version_id, ordinal)
);
CREATE INDEX IF NOT EXISTS idx_rag_chunks_document_ordinal
  ON rag_chunks(document_version_id, ordinal);
"""

RATE_LIMIT_BUCKET_INDEX_SQL = (
    "CREATE INDEX IF NOT EXISTS idx_rate_limit_buckets_last_seen "
    "ON rate_limit_buckets(last_seen, bucket_key)"
)

CATALOG_TABLES = ("events", "transport", "lodging", "tours")
MIGRATIONS = [
    ("orders", "trip_id", "TEXT"),
    ("order_items", "when_at", "TEXT"),
    ("rate_limit_buckets", "last_seen", "DOUBLE PRECISION NOT NULL DEFAULT 0"),
    ("rate_limit_buckets", "window_s", "DOUBLE PRECISION NOT NULL DEFAULT 86400"),
]


def _postgres_sql(sql: str) -> str:
    """Translate the small SQLite SQL subset used by this app to psycopg placeholders."""
    ignore_conflicts = bool(re.match(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\b", sql, flags=re.IGNORECASE))
    sql = re.sub(r"^(\s*)INSERT\s+OR\s+IGNORE\s+INTO\b", r"\1INSERT INTO", sql, flags=re.IGNORECASE)
    out: list[str] = []
    quote: str | None = None
    i = 0
    while i < len(sql):
        char = sql[i]
        if quote:
            out.append(char)
            if char == quote:
                if i + 1 < len(sql) and sql[i + 1] == quote:
                    out.append(sql[i + 1])
                    i += 1
                else:
                    quote = None
        elif char in ("'", '"'):
            quote = char
            out.append(char)
        elif char == "?":
            out.append("%s")
        else:
            out.append(char)
        i += 1
    translated = "".join(out)
    if ignore_conflicts:
        suffix = ";" if translated.rstrip().endswith(";") else ""
        translated = translated.rstrip().removesuffix(";").rstrip() + " ON CONFLICT DO NOTHING" + suffix
    return translated


def _postgres_schema() -> str:
    schema = re.sub(
        r"\bINTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT\b",
        "BIGSERIAL PRIMARY KEY",
        SCHEMA,
        flags=re.IGNORECASE,
    )
    return re.sub(r"\bREAL\b", "DOUBLE PRECISION", schema, flags=re.IGNORECASE)


class _HybridRow(dict[str, Any]):
    """Mapping row that retains sqlite3.Row's positional indexing for existing callers."""

    def __init__(self, names: Sequence[str], values: Sequence[Any]):
        super().__init__(zip(names, values))
        self._names = tuple(names)

    def __getitem__(self, key: str | int) -> Any:
        if isinstance(key, int):
            key = self._names[key]
        return super().__getitem__(key)


def _postgres_row_factory(cursor):
    names = [column.name for column in cursor.description]

    def make_row(values):
        return _HybridRow(names, values)

    return make_row


class _PostgresConnection:
    """Small adapter so domain SQL can share placeholders and row access on both stores."""

    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql: str, parameters: Sequence[Any] = ()):
        return self.raw.execute(_postgres_sql(sql), parameters)

    def executemany(self, sql: str, parameters: Sequence[Sequence[Any]]):
        return self.raw.cursor().executemany(_postgres_sql(sql), parameters)

    def executescript(self, sql: str) -> None:
        for statement in sql.split(";"):
            if statement.strip():
                self.execute(statement)


class Database:
    def __init__(self, path: str):
        self.path = path
        normalized = path.lower()
        self.dialect = "postgresql" if normalized.startswith(("postgres://", "postgresql://")) else "sqlite"
        if self.dialect == "sqlite" and path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        logger.info("database backend selected dialect=%s", self.dialect)
        with self.conn() as c:
            if self.dialect == "sqlite" and path != ":memory:":
                c.execute("PRAGMA journal_mode = WAL")  # đọc và ghi đồng thời không chặn nhau, bền hơn khi mất điện
            logger.info("database schema initialization started dialect=%s", self.dialect)
            c.executescript(SCHEMA if self.dialect == "sqlite" else _postgres_schema())
            # Di trú nhẹ cho DB tạo từ phiên bản cũ: thêm cột còn thiếu, không mất dữ liệu.
            for table, column, decl in MIGRATIONS:
                if self.dialect == "sqlite":
                    cols = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
                else:
                    cols = {
                        r["name"] for r in c.execute(
                            "SELECT column_name AS name FROM information_schema.columns "
                            "WHERE table_schema = current_schema() AND table_name = ?",
                            (table,),
                        )
                    }
                if column not in cols:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")
            c.execute(
                "UPDATE rate_limit_buckets SET last_seen = COALESCE(("
                "SELECT MAX(hit_at) FROM rate_limit_hits "
                "WHERE rate_limit_hits.bucket_key = rate_limit_buckets.bucket_key), 0) "
                "WHERE last_seen = 0"
            )
            # Build after migrations so old SQLite files without this column remain readable.
            c.execute(RATE_LIMIT_BUCKET_INDEX_SQL)
        logger.info("database schema initialization completed dialect=%s", self.dialect)

    @contextmanager
    def conn(self) -> Iterator[Any]:
        if self.dialect == "postgresql":
            try:
                import psycopg
                raw = psycopg.connect(self.path, connect_timeout=15, row_factory=_postgres_row_factory)
                c = _PostgresConnection(raw)
            except Exception as exc:
                # Driver errors may contain connection details; log only the exception type.
                logger.error("database connection failed dialect=postgresql error_type=%s", type(exc).__name__)
                raise RuntimeError("PostgreSQL database connection failed") from None
        else:
            raw = sqlite3.connect(self.path, timeout=15)
            raw.row_factory = sqlite3.Row
            raw.execute("PRAGMA foreign_keys = ON")
            raw.execute("PRAGMA synchronous = NORMAL")
            c = raw
        try:
            yield c
            raw.commit()
        except Exception as exc:
            raw.rollback()
            logger.warning("database transaction rolled back dialect=%s error_type=%s", self.dialect, type(exc).__name__)
            raise
        finally:
            raw.close()
