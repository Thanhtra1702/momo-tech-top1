"""Property 9: dữ liệu gửi tới dịch vụ ngoài (LLM, Open-Meteo) không chứa dữ liệu cá nhân ngoài nội dung chat.

Feature: contest-compliance-audit, Property 9: External-service payload excludes personal data beyond chat content
"""

import json
import shutil
from unittest.mock import patch

import pytest
from hypothesis import HealthCheck, given, settings as hsettings, strategies as st

from app import external, memory, orders
from app.agent import AgentDeps, Session, run_turn
from app.db import Database
from app.llm import FakeLLMClient

from .helpers import call, text_turn, tool_turn

USERNAME = "zz_sentinel_user"
SECRETS = {
    "pw_hash": "PWHASH_SENTINEL_9f3a77c1d2",
    "salt": "SALT_SENTINEL_51be0aa4",
    "token_raw": "RAWTOKEN_SENTINEL_Qx81Lm",
    "token_hash": "TOKENHASH_SENTINEL_c04e19",
    "api_key": "sk-" + "APIKEY-SENTINEL-77aa91",
    "admin_token": "ADMIN_SENTINEL_0042beef",
}
ALLOWED_MESSAGE_KEYS = {"role", "content", "tool_calls", "tool_call_id", "reasoning_content"}
ALLOWED_WEATHER_PARAMS = {"latitude", "longitude", "timezone", "forecast_days", "daily"}
CITY_NAMES = ["Hà Nội", "Đà Nẵng", "Đà Lạt", "Huế", "Nha Trang", "Phú Quốc", "Hội An", "Cần Thơ"]


@pytest.fixture(scope="module")
def populated_db(tmp_path_factory, seeded_db_path):
    path = str(tmp_path_factory.mktemp("payload") / "p.db")
    shutil.copy(seeded_db_path, path)
    db = Database(path)
    with db.conn() as c:
        c.execute("INSERT INTO users(username, pw_hash, salt) VALUES (?,?,?)",
                  (USERNAME, SECRETS["pw_hash"], SECRETS["salt"]))
        c.execute("INSERT INTO sessions(token_hash, username, expires_at) VALUES (?,?,?)",
                  (SECRETS["token_hash"], USERNAME, "2099-01-01T00:00:00+00:00"))
        ref = c.execute("SELECT id FROM events LIMIT 1").fetchone()["id"]
    memory.save(db, USERNAME, "home_city", "Hà Nội")
    memory.save(db, USERNAME, "interests", "phim")
    orders.create_draft(db, USERNAME, [{"ref_id": ref, "quantity": 1}])
    return db


def _history_msg():
    return st.fixed_dictionaries({"role": st.sampled_from(["user", "assistant"]),
                                  "content": st.text(max_size=80)})


def _run(db, history, text, image, mode, city, day_offset):
    from datetime import timedelta
    from app.seed import now_ict

    day = (now_ict().date() + timedelta(days=day_offset)).isoformat()
    llm = FakeLLMClient([
        tool_turn(call("get_my_orders", {}, cid="c1"), call("get_weather", {"city": city, "date": day}, cid="c2")),
        text_turn("xong"),
    ])
    sent_params: list[dict] = []

    def fake_get(url, params=None, **kw):
        sent_params.append({"url": url, "params": dict(params or {}), "extra": kw})
        raise RuntimeError("no network in tests")

    session = Session(history=list(history))
    with patch.object(external.httpx, "get", fake_get):
        list(run_turn(AgentDeps(db, llm), session, USERNAME, text, mode, image))
    return llm, sent_params


@given(
    history=st.lists(_history_msg(), max_size=6),
    text=st.text(min_size=1, max_size=120),
    image=st.one_of(st.none(), st.just("data:image/png;base64,AAAA")),
    mode=st.sampled_from(["fast", "deep"]),
    city=st.sampled_from(CITY_NAMES),
    day_offset=st.integers(min_value=0, max_value=15),
)
@hsettings(max_examples=120, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_external_payloads_exclude_personal_data(populated_db, history, text, image, mode, city, day_offset):
    """**Validates: Requirements 5.5**"""
    llm, weather_calls = _run(populated_db, history, text, image, mode, city, day_offset)

    assert len(llm.calls) == 2
    for c in llm.calls:
        blob = json.dumps(c, ensure_ascii=False)
        for name, secret in SECRETS.items():
            assert secret not in blob, f"{name} leaked into LLM payload"
        assert USERNAME not in blob
        assert set(c) == {"messages", "tools", "mode"}
        for m in c["messages"]:
            assert set(m) <= ALLOWED_MESSAGE_KEYS
            assert m["role"] in {"system", "user", "assistant", "tool"}

    # Prompt hệ thống chỉ chứa sở thích thuộc danh sách cho phép
    system = llm.calls[0]["messages"][0]["content"]
    assert "pw_hash" not in system and "salt" not in system

    # Kết quả get_my_orders (đơn của chính người dùng) có trong payload nhưng không có trường xác thực/hồ sơ
    tool_msgs = [m for m in llm.calls[1]["messages"] if m["role"] == "tool"]
    assert len(tool_msgs) == 2
    for m in tool_msgs:
        for banned in ("pw_hash", "salt", "token", "password", "api_key"):
            assert banned not in m["content"].lower()

    # Yêu cầu Open-Meteo chỉ gồm tọa độ thành phố và tham số dự báo
    assert len(weather_calls) == 1
    w = weather_calls[0]
    assert w["url"] == "https://api.open-meteo.com/v1/forecast"
    assert set(w["params"]) <= ALLOWED_WEATHER_PARAMS
    assert set(w["extra"]) <= {"timeout"}
    assert (w["params"]["latitude"], w["params"]["longitude"]) in set(external.COORDS.values())
    blob = json.dumps(w, ensure_ascii=False)
    assert USERNAME not in blob and not any(s in blob for s in SECRETS.values())


def test_user_text_and_image_do_reach_llm(populated_db):
    llm, _ = _run(populated_db, [], "xin chào", "data:image/png;base64,AAAA", "fast", "Huế", 1)
    user_msg = llm.calls[0]["messages"][-1]
    assert user_msg["role"] == "user"
    assert {p["type"] for p in user_msg["content"]} == {"text", "image_url"}
