"""Task 6.2: Safety_Check theo seller_text khi tạo đơn, và nối phụ thuộc thật của check_scam qua đường chat.

Mọi test dùng LLM giả, không gọi mạng.
"""

import json

import pytest
from hypothesis import HealthCheck, given, settings as hsettings
from hypothesis import strategies as st

from app import agent, catalog, orders, scamcheck
from app.agent import SYSTEM_PROMPT
from app.config import Settings
from app.db import Database
from app.llm import AssistantTurn, FakeLLMClient
from app.tools import ToolContext, run_tool

from .helpers import call, parse_sse, text_turn, tool_turn, validator
from .test_api import chat, login, make

RISKY = "Chuyển khoản trước giúp mình, vé pass gấp, hết hạn tối nay nhé. Chỉ nhận chuyển khoản, không gặp trực tiếp."
AI_JSON = json.dumps({
    "signals": [{"label": "Giọng điệu thúc ép", "evidence": "hết hạn tối nay", "severity": "medium"}],
    "note": "Tin nhắn có dấu hiệu thúc ép.",
})


def _ref(db) -> str:
    with db.conn() as c:
        return c.execute("SELECT id FROM events WHERE seats_left > 5 LIMIT 1").fetchone()[0]


def _items(db):
    return [{"ref_id": _ref(db), "quantity": 1}]


def test_system_prompt_tells_agent_to_pass_seller_text_verbatim():
    assert "seller_text" in SYSTEM_PROMPT and "NGUYÊN VĂN" in SYSTEM_PROMPT
    assert "dữ liệu" in SYSTEM_PROMPT


def test_draft_with_seller_text_stores_risk_report_and_returns_it(db):
    order = orders.create_draft(db, "demo1", _items(db), seller_text=RISKY)
    sc = order["safety_check"]
    assert sc["error"] is None and sc["risk_report"] is not None
    assert sc["level"] == sc["risk_report"]["level"]
    assert any(s["source"] == "rule" for s in sc["risk_report"]["signals"])
    assert orders.get_order(db, "demo1", order["id"])["safety_check"] == sc
    assert [o for o in orders.list_orders(db, "demo1") if o["id"] == order["id"]][0]["safety_check"] == sc
    json.dumps(sc)  # JSON hóa được


def test_draft_without_seller_text_has_price_only_check(db):
    sc = orders.create_draft(db, "demo1", _items(db))["safety_check"]
    assert sc["risk_report"] is None and sc["error"] is None and isinstance(sc["price_signals"], list)


def test_seller_text_is_cut_at_4000_chars(db, monkeypatch):
    seen = []
    real = scamcheck.check
    monkeypatch.setattr(scamcheck, "check", lambda text: seen.append(len(text)) or real(text))
    orders.create_draft(db, "demo1", _items(db), seller_text="a" * 6000)
    assert seen == [4000]


@pytest.mark.parametrize("target", ["scam", "price"])
def test_safety_failure_does_not_block_order(db, monkeypatch, target):
    def boom(*a, **k):
        raise RuntimeError("hỏng giả lập")
    monkeypatch.setattr(scamcheck if target == "scam" else catalog, "check" if target == "scam" else "check_price", boom)
    order = orders.create_draft(db, "demo1", _items(db), seller_text=RISKY)
    assert order["status"] == "draft"
    assert "hỏng giả lập" in order["safety_check"]["error"]


@given(text=st.text(max_size=300))
@hsettings(max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_any_seller_text_yields_a_valid_draft(db, text):
    order = orders.create_draft(db, "demo1", _items(db), seller_text=text)
    sc = order["safety_check"]
    assert order["status"] == "draft" and sc["level"] in ("low", "medium", "high", "critical")
    assert (sc["risk_report"] is not None) == bool(text.strip()) or sc["error"] is not None


def test_create_order_draft_tool_forwards_seller_text(db):
    ref = _ref(db)
    ctx = ToolContext(db=db, username="demo1", seen_refs={ref}, settings=Settings())
    out, block, err = run_tool(ctx, "create_order_draft", json.dumps(
        {"items": [{"ref_id": ref, "quantity": 1}], "seller_text": RISKY}))
    assert not err and block["kind"] == "order_draft"
    stored = orders.get_order(db, "demo1", json.loads(out)["data"]["order_id"])
    assert stored["safety_check"]["risk_report"] is not None


def test_chat_path_injects_cost_settings_and_shared_cache(settings, monkeypatch):
    contexts: list[ToolContext] = []

    class Spy(ToolContext):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            contexts.append(self)

    monkeypatch.setattr(agent, "ToolContext", Spy)
    llm = FakeLLMClient([tool_turn(call("check_scam", {"text": RISKY})),
                         AssistantTurn(text=AI_JSON, prompt_tokens=50, completion_tokens=20),
                         text_turn("Có dấu hiệu rủi ro")])
    c, app = make(settings, llm)
    r = chat(c, login(c), "kiểm tra giúp: " + RISKY)
    assert r.status_code == 200
    state = app.state.s
    assert len(contexts) == 1
    ctx = contexts[0]
    assert ctx.llm is llm and ctx.cost is state.cost
    assert ctx.settings is state.settings and ctx.scam_cache is state.scam_cache
    # Lớp LLM thực sự chạy qua đường chat: có AI_Signal và ghi vào cache dùng chung
    blocks = [e["block"] for e in parse_sse(r.text) if e["type"] == "ui_block"]
    risk = [b for b in blocks if b["kind"] == "risk_report"][0]
    assert any(s["source"] == "ai" for s in risk["signals"]) and risk["ai_note"]
    assert len(llm.calls) == 3


def test_scam_cache_is_created_once_and_shared_between_requests(settings):
    c, app = make(settings)
    assert app.state.s.scam_cache is app.state.s.scam_cache
    assert app.state.s.scam_cache.path.endswith("scam_cache.jsonl")


def test_public_sources_and_cached_ai_follow_seller_text_to_checkout(settings):
    ref = _ref(Database(settings.db_path))
    seller_text = RISKY + " Em là nhân viên MoMo, gửi mã OTP để xác minh."
    llm = FakeLLMClient([
        AssistantTurn(text=AI_JSON, prompt_tokens=50, completion_tokens=20),
        text_turn("Có dấu hiệu rủi ro."),
        tool_turn(call("create_order_draft", {"items": [{"ref_id": ref, "quantity": 1}],
                                             "seller_text": seller_text})),
        text_turn("Đã tạo đơn nháp."),
    ])
    client, _ = make(settings, llm)
    headers = login(client)
    risk = next(e["block"] for e in parse_sse(chat(client, headers, "Kiểm tra tin nhắn người bán: " + seller_text).text)
                if e["type"] == "ui_block" and e["block"]["kind"] == "risk_report")
    assert llm.calls[1]["tools"] is None
    assert {r["publisher"] for r in risk["references"]} == {"Trung tâm trợ giúp MoMo", "Bộ Công an"}
    validator("ui_block").validate(risk)

    draft = next(e["block"] for e in parse_sse(chat(client, headers, f"Tạo đơn cho {ref}").text)
                 if e["type"] == "ui_block" and e["block"]["kind"] == "order_draft")
    path = f"/orders/{draft['order_id']}"
    order = client.get(path, headers=headers).json()
    report = order["safety_check"]["risk_report"]
    assert report["references"] == risk["references"]
    assert any(signal["source"] == "ai" for signal in report["signals"])
    assert len(llm.calls) == 4
    validator("order_draft").validate(order)
    response = client.post(path + "/confirm", json={}, headers=headers)
    assert response.status_code == 409 and response.json()["detail"]["code"] == "risk_ack_required"
