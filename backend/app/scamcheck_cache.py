"""Scam_Cache: bộ nhớ đệm dạng JSON lines cho kết quả của LLM_Scorer.

Mỗi dòng chỉ gồm các khóa `key`, `signals` (`label`, `evidence`, `severity`), `note`, `saved_at`.
Không lưu khóa API hay phản hồi thô của LLM. File nằm ngoài git (`data/scam_cache.jsonl`).
"""

from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime, timezone

from .scamcheck_llm import ALLOWED_SEVERITIES, AiSignal, LlmScoreResult

log = logging.getLogger("momo.scamcheck_cache")

DEFAULT_CACHE_PATH = "data/scam_cache.jsonl"


def _parse_line(line: str) -> tuple[str, LlmScoreResult] | None:
    """Đọc một dòng cache; dòng hỏng hoặc sai schema thì bỏ qua (trả None)."""
    try:
        rec = json.loads(line)
        key, note, raw = rec["key"], rec["note"], rec["signals"]
        if not isinstance(key, str) or not isinstance(note, str) or not isinstance(raw, list):
            return None
        signals = []
        for s in raw:
            label, evidence, severity = s["label"], s["evidence"], s["severity"]
            if not all(isinstance(v, str) for v in (label, evidence, severity)) or severity not in ALLOWED_SEVERITIES:
                return None
            signals.append(AiSignal(label=label, evidence=evidence, severity=severity))
        return key, LlmScoreResult(signals=tuple(signals), note=note, used_cache=True)
    except (ValueError, KeyError, TypeError):
        return None


class ScamCache:
    """Cache theo file. Dòng ghi sau cùng của cùng một khóa được ưu tiên."""

    def __init__(self, path: str = DEFAULT_CACHE_PATH):
        self.path = path
        self._lock = threading.Lock()
        self._entries: dict[str, LlmScoreResult] = {}
        self._load()

    def _load(self) -> None:
        if not os.path.exists(self.path):
            return
        try:
            with open(self.path, encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    parsed = _parse_line(line)
                    if parsed is None:
                        log.warning("Bỏ qua dòng Scam_Cache hỏng")
                        continue
                    self._entries[parsed[0]] = parsed[1]
        except OSError as exc:
            log.warning("Không đọc được Scam_Cache: %s", type(exc).__name__)

    def get(self, key: str) -> LlmScoreResult | None:
        with self._lock:
            return self._entries.get(key)

    def put(self, key: str, result: LlmScoreResult) -> None:
        """Ghi kết quả đã kiểm tra. Kết quả lỗi không được lưu. Lỗi ghi file không làm hỏng luồng gọi."""
        if result.error is not None:
            return
        stored = LlmScoreResult(signals=tuple(result.signals), note=result.note, used_cache=True)
        record = {
            "key": key,
            "signals": [{"label": s.label, "evidence": s.evidence, "severity": s.severity} for s in stored.signals],
            "note": stored.note,
            "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        with self._lock:
            self._entries[key] = stored
            try:
                folder = os.path.dirname(self.path)
                if folder:
                    os.makedirs(folder, exist_ok=True)
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
            except OSError as exc:
                log.warning("Không ghi được Scam_Cache: %s", type(exc).__name__)
