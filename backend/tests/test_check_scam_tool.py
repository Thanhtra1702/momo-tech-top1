"""Công cụ check_scam gộp Rule + AI qua Risk_Merger. Dùng LLM giả, không gọi mạng."""

import json

import pytest

from app.config import Settings
from app.limits import CostGuard
from app.llm import AssistantTurn, FakeLLMClient
from app.scamcheck_cache import ScamCache
from app.tools import ToolContext, run_tool

TEXT = "Chuyển khoản trước giúp mình, vé pass gấp, hết hạn tối nay nhé"
AI_JSON = json.dumps({
    "signals": [{"label": "Giọng điệu thúc ép", "evidence": "hết hạn tối nay", "severity": "medium"},
                {"label": "Bằng chứng bịa", "evidence": "không có trong tin nhắn", "severity": "high"}],
    "note": "Tin nhắn có dấu hiệu thúc ép.",
})


def _ctx(db, llm, tmp_path, enabled=True):
    s = Settings(scam_llm_enabled=enabled)
    return ToolContext(db=db, username="demo1", llm=llm, cost=CostGuard(db, s), settings=s,
                       scam_cache=ScamCache(str(tmp_path / "cache.jsonl")))


def _run(ctx, text=TEXT):
    out, block, err = run_tool(ctx, "check_scam", json.dumps({"text": text}))
    assert not err, out
    return json.loads(out)["data"], block


def test_without_llm_dependencies_only_rules(db):
    data, block = _run(ToolContext(db=db, username="demo1"))
    assert "ai_note" not in data and "ai_note" not in block
    assert block["signals"] and all(s["source"] == "rule" for s in block["signals"])


def test_ai_signals_merged_with_source_and_note(db, tmp_path):
    llm = FakeLLMClient([AssistantTurn(text=AI_JSON, prompt_tokens=50, completion_tokens=20)])
    data, block = _run(_ctx(db, llm, tmp_path))
    assert len(llm.calls) == 1 and llm.calls[0]["tools"] is None and llm.calls[0]["mode"] == "fast"
    ai = [s for s in block["signals"] if s["source"] == "ai"]
    assert [s["evidence"] for s in ai] == ["hết hạn tối nay"]  # evidence bịa bị loại
    assert block["ai_note"] == data["ai_note"] == "Tin nhắn có dấu hiệu thúc ép."
    assert {s["source"] for s in data["signals"]} <= {"rule", "ai"}  # Signal đã được to_dict, JSON hóa được


def test_second_call_uses_cache(db, tmp_path):
    llm = FakeLLMClient([AssistantTurn(text=AI_JSON, prompt_tokens=50, completion_tokens=20)])
    ctx = _ctx(db, llm, tmp_path)
    first, _ = _run(ctx)
    second, _ = _run(ctx)
    assert len(llm.calls) == 1 and first == second


@pytest.mark.parametrize("script", [[AssistantTurn(text="không phải json")], []])
def test_llm_failure_falls_back_to_rules(db, tmp_path, script):
    llm = FakeLLMClient(script, reply="không phải json")
    _, block = _run(_ctx(db, llm, tmp_path))
    assert "ai_note" not in block and all(s["source"] == "rule" for s in block["signals"])


def test_flag_off_does_not_call_llm(db, tmp_path):
    llm = FakeLLMClient(reply=AI_JSON)
    _run(_ctx(db, llm, tmp_path, enabled=False))
    assert llm.calls == []
