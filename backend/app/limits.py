"""Giới hạn tần suất và trần chi phí theo ngày."""

from __future__ import annotations

import threading
import time
import uuid
from collections import defaultdict, deque
from typing import Callable

from .config import Settings
from .db import Database
from .seed import now_ict

RATE_LIMIT_BUCKET_RETENTION_S = 24 * 60 * 60
RATE_LIMIT_CLEANUP_BATCH_SIZE = 250


class LimitError(Exception):
    def __init__(self, message: str, status: int = 429):
        super().__init__(message)
        self.message = message
        self.status = status


class RateLimiter:
    """Sliding-window limit, persisted in the shared database when one is supplied."""

    def __init__(self, max_per_window: int, window_s: float = 60.0, clock: Callable[[], float] | None = None,
                 db: Database | None = None, namespace: str = ""):
        self._max, self._window = max_per_window, window_s
        self._clock = clock or (time.time if db is not None else time.monotonic)
        self._db = db
        self._namespace = namespace
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        if self._db is not None:
            self._check_shared(key)
            return
        now = self._clock()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > self._window:
                q.popleft()
            if len(q) >= self._max:
                raise LimitError("Bạn gửi quá nhanh, vui lòng thử lại sau ít phút.")
            q.append(now)

    def _check_shared(self, key: str) -> None:
        """Serialize each bucket and periodically prune bounded batches across all keys."""
        assert self._db is not None
        bucket_key = f"{self._namespace}:{key}" if self._namespace else key
        now = self._clock()
        limited = False
        with self._db.conn() as c:
            if self._db.dialect == "sqlite":
                c.execute("BEGIN IMMEDIATE")
            c.execute("INSERT INTO rate_limit_buckets(bucket_key, last_seen, window_s) VALUES (?, ?, ?) "
                      "ON CONFLICT(bucket_key) DO NOTHING", (bucket_key, now, self._window))
            c.execute("UPDATE rate_limit_buckets SET last_seen = ?, window_s = ? WHERE bucket_key = ?",
                      (now, self._window, bucket_key))
            lock_suffix = " FOR UPDATE" if self._db.dialect == "postgresql" else ""
            c.execute("SELECT bucket_key FROM rate_limit_buckets WHERE bucket_key = ?" + lock_suffix,
                      (bucket_key,)).fetchone()
            c.execute("DELETE FROM rate_limit_hits WHERE bucket_key = ? AND hit_at < ?",
                      (bucket_key, now - self._window))
            self._prune_expired_hits(c, now)
            self._prune_stale_buckets(c, now)
            hits = c.execute("SELECT COUNT(*) FROM rate_limit_hits WHERE bucket_key = ?",
                             (bucket_key,)).fetchone()[0]
            if hits >= self._max:
                limited = True
            else:
                c.execute("INSERT INTO rate_limit_hits(hit_id, bucket_key, hit_at) VALUES (?, ?, ?)",
                          (uuid.uuid4().hex, bucket_key, now))
        if limited:
            raise LimitError("Bạn gửi quá nhanh, vui lòng thử lại sau ít phút.")

    def _prune_expired_hits(self, connection, now: float) -> None:
        """Delete a bounded batch of expired hits across every bucket."""
        lock_suffix = " FOR UPDATE OF h SKIP LOCKED" if self._db.dialect == "postgresql" else ""
        connection.execute(
            "DELETE FROM rate_limit_hits WHERE hit_id IN ("
            "SELECT h.hit_id FROM rate_limit_hits AS h "
            "JOIN rate_limit_buckets AS b ON b.bucket_key = h.bucket_key "
            "WHERE h.hit_at < ? - b.window_s ORDER BY h.hit_at LIMIT ?" + lock_suffix + ")",
            (now, RATE_LIMIT_CLEANUP_BATCH_SIZE),
        )

    def _prune_stale_buckets(self, connection, now: float) -> None:
        """Delete old, inactive buckets in a bounded, concurrency-safe batch."""
        lock_suffix = " FOR UPDATE OF b SKIP LOCKED" if self._db.dialect == "postgresql" else ""
        connection.execute(
            "DELETE FROM rate_limit_buckets WHERE bucket_key IN ("
            "SELECT b.bucket_key FROM rate_limit_buckets AS b "
            "WHERE b.last_seen < ? AND NOT EXISTS ("
            "SELECT 1 FROM rate_limit_hits AS h WHERE h.bucket_key = b.bucket_key "
            "AND h.hit_at >= ? - b.window_s) "
            "ORDER BY b.last_seen LIMIT ?" + lock_suffix + ")",
            (now - RATE_LIMIT_BUCKET_RETENTION_S, now, RATE_LIMIT_CLEANUP_BATCH_SIZE),
        )


class CostGuard:
    """Shared daily usage accounting with soft thresholds.

    Checks happen before the agent request and usage is recorded only after each model
    response. A single multi-step request can therefore exceed a daily threshold.
    """

    def __init__(self, db: Database, settings: Settings):
        self._db, self._s = db, settings

    @staticmethod
    def _today() -> str:
        return now_ict().date().isoformat()

    def spent(self, username: str | None = None) -> float:
        sql, params = "SELECT COALESCE(SUM(cost_usd), 0) FROM cost_log WHERE day = ?", [self._today()]
        if username:
            sql += " AND username = ?"
            params.append(username)
        with self._db.conn() as c:
            return float(c.execute(sql, params).fetchone()[0])

    def check(self, username: str) -> None:
        if self.spent() >= self._s.daily_cost_cap_usd:
            raise LimitError("Hệ thống đã đạt giới hạn sử dụng trong ngày. Vui lòng quay lại vào ngày mai.", 429)
        if self.spent(username) >= self._s.user_daily_cost_cap_usd:
            raise LimitError("Bạn đã dùng hết hạn mức trong ngày. Vui lòng quay lại vào ngày mai.", 429)

    def record(self, username: str, prompt_tokens: int, completion_tokens: int, cost_usd: float) -> None:
        with self._db.conn() as c:
            c.execute("INSERT INTO cost_log(username, day, prompt_tokens, completion_tokens, cost_usd) VALUES (?,?,?,?,?)",
                      (username, self._today(), prompt_tokens, completion_tokens, cost_usd))

    def report(self) -> dict:
        with self._db.conn() as c:
            rows = c.execute(
                "SELECT username, COUNT(*) AS requests, SUM(prompt_tokens) AS p, SUM(completion_tokens) AS o, SUM(cost_usd) AS usd "
                "FROM cost_log WHERE day = ? GROUP BY username", (self._today(),)).fetchall()
        return {"day": self._today(), "total_usd": round(sum(r["usd"] for r in rows), 6),
                "by_user": [{"username": r["username"], "requests": r["requests"], "prompt_tokens": r["p"],
                             "completion_tokens": r["o"], "cost_usd": round(r["usd"], 6)} for r in rows]}
