import json

from app import scamcheck_llm
from app.config import Settings
from app.limits import CostGuard
from app.llm import FakeLLMClient
from app.scamcheck_cache import ScamCache
from app.scamcheck_llm import AiSignal, LlmScoreResult, cache_key, score

from .helpers import text_turn

TEXT = "Pass vé gấp, chuyển khoản trước giúp mình nhé"
REPLY = json.dumps({"signals": [{"label": "Trả tiền trước", "evidence": "chuyển khoản trước", "severity": "high"}],
                    "note": "Có yêu cầu trả tiền trước."}, ensure_ascii=False)


def make(db, tmp_path, **kw):
    s = Settings(db_path=str(tmp_path / "x.db"), llm_api_key="k", **kw)
    return s, CostGuard(db, s), ScamCache(str(tmp_path / "sub" / "scam_cache.jsonl"))


def test_miss_then_hit_calls_llm_once(db, tmp_path):
    s, cost, cache = make(db, tmp_path)
    llm = FakeLLMClient([text_turn(REPLY)])
    first = score(llm, cache, cost, s, "demo1", TEXT)
    second = score(llm, cache, cost, s, "demo1", "  " + TEXT.upper() + "  ")  # chỉ khác khoảng trắng/hoa thường
    assert len(llm.calls) == 1
    assert not first.used_cache and second.used_cache
    assert second.signals == first.signals and second.note == first.note


def test_cache_persists_across_instances_and_stores_only_allowed_keys(db, tmp_path):
    s, cost, cache = make(db, tmp_path)
    score(FakeLLMClient([text_turn(REPLY)]), cache, cost, s, "demo1", TEXT)
    lines = (tmp_path / "sub" / "scam_cache.jsonl").read_text(encoding="utf-8").splitlines()
    rec = json.loads(lines[0])
    assert set(rec) == {"key", "signals", "note", "saved_at"}
    assert set(rec["signals"][0]) == {"label", "evidence", "severity"}
    assert "k" not in rec and "llm_api_key" not in json.dumps(rec)
    reopened = ScamCache(str(tmp_path / "sub" / "scam_cache.jsonl"))
    assert reopened.get(cache_key(TEXT)).signals == (AiSignal("Trả tiền trước", "chuyển khoản trước", "high"),)


def test_prompt_version_change_is_a_miss(db, tmp_path, monkeypatch):
    s, cost, cache = make(db, tmp_path)
    llm = FakeLLMClient([text_turn(REPLY), text_turn(REPLY)])
    score(llm, cache, cost, s, "demo1", TEXT)
    monkeypatch.setattr(scamcheck_llm, "PROMPT_VERSION", "v2")
    monkeypatch.setattr(scamcheck_llm.cache_key, "__defaults__", (scamcheck_llm.PROMPT_VERSION,))
    score(llm, cache, cost, s, "demo1", TEXT)
    assert len(llm.calls) == 2


def test_errors_are_not_cached_and_corrupt_lines_are_skipped(db, tmp_path):
    s, cost, cache = make(db, tmp_path)
    llm = FakeLLMClient([text_turn("không phải json"), text_turn(REPLY)])
    assert score(llm, cache, cost, s, "demo1", TEXT).error
    assert cache.get(cache_key(TEXT)) is None
    assert not score(llm, cache, cost, s, "demo1", TEXT).error
    path = tmp_path / "sub" / "scam_cache.jsonl"
    path.write_text("{hỏng\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
    assert ScamCache(str(path)).get(cache_key(TEXT)) is not None


def test_put_ignores_error_results(tmp_path):
    cache = ScamCache(str(tmp_path / "c.jsonl"))
    cache.put("k1", LlmScoreResult(error="lỗi"))
    assert cache.get("k1") is None and not (tmp_path / "c.jsonl").exists()
