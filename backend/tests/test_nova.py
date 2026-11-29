import json

import pytest

from app import catalog, orders
from app.config import Settings
from app.db import Database
from app.llm.client import FakeLLMClient, LLMError, TextDelta, TurnEnd
from app.llm.nova import _converse_request, _read_events

from .helpers import call, text_turn, tool_turn
from .test_api import chat, login, make


class EventBody:
    def __init__(self, *events):
        self.events = events

    def iter_lines(self):
        for event in self.events:
            yield b"data: " + json.dumps(event).encode()
            yield b""


def test_nova_production_does_not_require_deepseek_key():
    settings = Settings(llm_provider="nova", demo_users="judge:demo-test-strong")
    assert settings.production_problems() == ["thiếu AGENTCORE_RUNTIME_ARN"]
    assert not settings.with_overrides(agentcore_runtime_arn="arn:runtime").production_problems()


def test_converse_maps_images_and_groups_tool_results():
    messages = [
        {"role": "system", "content": "Hướng dẫn"},
        {"role": "user", "content": [
            {"type": "text", "text": "Đọc ảnh"},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,dGVzdA=="}},
        ]},
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": key, "function": {"name": "search_events", "arguments": '{"city":"Huế"}'}}
            for key in ("tool_1", "tool_2")
        ]},
        {"role": "tool", "tool_call_id": "tool_1", "content": '{"data":[]}'},
        {"role": "tool", "tool_call_id": "tool_2", "content": '{"error":"no match"}'},
    ]
    tools = [{"function": {"name": "search_events", "description": "Tìm vé",
                           "parameters": {"type": "object"}}}]

    request = _converse_request(messages, tools, "deep")
    user, assistant, results = request["messages"]
    assert request["system"] == [{"text": "Hướng dẫn"}]
    assert user["content"][1]["image"] == {"format": "png", "source": {"bytes": "dGVzdA=="}}
    assert assistant["content"][0]["toolUse"]["input"] == {"city": "Huế"}
    assert [block["toolResult"]["toolUseId"] for block in results["content"]] == ["tool_1", "tool_2"]
    assert request["toolConfig"]["tools"][0]["toolSpec"]["inputSchema"]["json"] == {"type": "object"}
    assert request["inferenceConfig"]["maxTokens"] > _converse_request(messages, tools, "fast")["inferenceConfig"]["maxTokens"]


def test_nova_stream_emits_text_and_complete_call_with_usage():
    body = EventBody(
        {"contentBlockDelta": {"contentBlockIndex": 0, "delta": {"text": "Đợi một chút"}}},
        {"contentBlockStart": {"contentBlockIndex": 1, "start": {"toolUse": {
            "toolUseId": "tool_1", "name": "search_events",
        }}}},
        {"contentBlockDelta": {"contentBlockIndex": 1, "delta": {"toolUse": {"input": '{"city":'}}}},
        {"contentBlockDelta": {"contentBlockIndex": 1, "delta": {"toolUse": {"input": '"Huế"}'}}}},
        {"messageStop": {"stopReason": "tool_use"}},
        {"metadata": {"usage": {"inputTokens": 30, "outputTokens": 10}}},
    )

    text, end = list(_read_events(body))
    assert text == TextDelta("Đợi một chút")
    assert isinstance(end, TurnEnd)
    assert json.loads(end.turn.tool_calls[0].arguments) == {"city": "Huế"}
    assert (end.turn.prompt_tokens, end.turn.completion_tokens) == (30, 10)


def test_incomplete_stream_cannot_emit_tool_call():
    body = EventBody({"contentBlockStart": {"contentBlockIndex": 0, "start": {"toolUse": {
        "toolUseId": "tool_1", "name": "create_order_draft",
    }}}})
    with pytest.raises(LLMError, match="kết thúc sớm"):
        list(_read_events(body))


def test_nova_weather_uses_estimate_without_calling_public_api(settings, monkeypatch):
    calls = []

    def forecast(*args):
        calls.append(args)

    monkeypatch.setattr("app.external._fetch_open_meteo", forecast)
    llm = FakeLLMClient([tool_turn(call("get_weather", {"city": "Đà Lạt"})), text_turn("Ước tính khí hậu")])
    client, _ = make(settings, llm, llm_provider="nova", llm_api_key="")

    response = chat(client, login(client), "Thời tiết Đà Lạt")

    assert response.status_code == 200 and not calls
    result = json.loads(llm.calls[1]["messages"][-1]["content"])["data"]
    assert result["source"] == "estimate" and result["rain_chance_pct"] is None


def test_nova_order_api_omits_external_links_for_existing_orders(settings):
    client, _ = make(settings, llm_provider="nova", llm_api_key="")
    headers = login(client)
    db = Database(settings.db_path)
    item = catalog.search_events(db)[0]
    draft = orders.create_draft(db, "demo1", [{"ref_id": item["id"], "quantity": 1}])
    assert draft["items"][0]["deeplink"]

    detail = client.get(f"/orders/{draft['id']}", headers=headers).json()
    listing = client.get("/orders", headers=headers).json()
    confirmed = client.post(f"/orders/{draft['id']}/confirm", headers=headers).json()
    for order in (detail, listing["orders"][0], confirmed):
        assert "deeplink" not in order["items"][0]
