"""Cổng an toàn ở orders.confirm và POST /orders/{id}/confirm (task 6.3). Dùng LLM giả."""

import json

import pytest
from hypothesis import HealthCheck, given, settings as hsettings, strategies as st

from app import catalog, orders
from app.llm import FakeLLMClient

from .test_api import login, make

LEVELS = ["low", "medium", "high", "critical"]


def _draft(app, user="demo1"):
    db = app.state.s.db
    f = catalog.search_transport(db, origin="Hà Nội", destination="Huế", limit=1)[0]
    return orders.create_draft(db, user, [{"ref_id": f["id"], "quantity": 1}])["id"]


def _store(app, oid, raw):
    with app.state.s.db.conn() as c:
        c.execute("UPDATE orders SET risk_json = ? WHERE id = ?", (raw, oid))


def _status(app, oid):
    with app.state.s.db.conn() as c:
        return c.execute("SELECT status FROM orders WHERE id = ?", (oid,)).fetchone()["status"]


def test_high_requires_ack_and_keeps_draft(settings):
    c, app = make(settings, FakeLLMClient())
    h = login(c)
    oid = _draft(app)
    _store(app, oid, json.dumps({"level": "high"}))
    r = c.post(f"/orders/{oid}/confirm", headers=h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "risk_ack_required"
    assert _status(app, oid) == "draft"
    r = c.post(f"/orders/{oid}/confirm", json={"acknowledged_risk": False}, headers=h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "risk_ack_required"
    r = c.post(f"/orders/{oid}/confirm", json={"acknowledged_risk": True}, headers=h)
    assert r.status_code == 200 and r.json()["status"] == "confirmed"


def test_client_cannot_lower_stored_level(settings):
    c, app = make(settings, FakeLLMClient())
    h = login(c)
    oid = _draft(app)
    _store(app, oid, json.dumps({"level": "critical"}))
    r = c.post(f"/orders/{oid}/confirm", json={"risk_level": "low", "level": "low"}, headers=h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "risk_ack_required"
    assert _status(app, oid) == "draft"


def test_low_null_and_missing_level_need_no_ack(settings):
    c, app = make(settings, FakeLLMClient())
    h = login(c)
    for raw in (None, json.dumps({"level": "low"}), json.dumps({"level": "medium"}), json.dumps({"error": "boom"})):
        oid = _draft(app)
        _store(app, oid, raw)
        assert c.post(f"/orders/{oid}/confirm", headers=h).status_code == 200


def test_corrupt_risk_json_fails_closed(settings):
    c, app = make(settings, FakeLLMClient())
    h = login(c)
    for raw in ("{not json", json.dumps({"level": "weird"}), json.dumps([1])):
        oid = _draft(app)
        _store(app, oid, raw)
        assert c.post(f"/orders/{oid}/confirm", headers=h).status_code == 409


def test_other_checks_still_run_after_ack(settings):
    c, app = make(settings, FakeLLMClient())
    h = login(c)
    oid = _draft(app)
    _store(app, oid, json.dumps({"level": "high"}))
    with app.state.s.db.conn() as conn:
        conn.execute("UPDATE transport SET price_vnd = price_vnd + 1000")
    r = c.post(f"/orders/{oid}/confirm", json={"acknowledged_risk": True}, headers=h)
    assert r.status_code == 409 and "thay đổi" in r.json()["detail"]


@hsettings(max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(level=st.sampled_from(LEVELS), ack=st.sampled_from([True, False, None]))
def test_decision_depends_only_on_stored_level_and_ack(settings, level, ack):
    c, app = make(settings, FakeLLMClient())
    h = login(c)
    oid = _draft(app)
    _store(app, oid, json.dumps({"level": level}))
    body = None if ack is None else {"acknowledged_risk": ack}
    r = c.post(f"/orders/{oid}/confirm", json=body, headers=h) if body else c.post(f"/orders/{oid}/confirm", headers=h)
    if level in ("high", "critical") and ack is not True:
        assert r.status_code == 409 and r.json()["detail"]["code"] == "risk_ack_required"
        assert _status(app, oid) == "draft"
    else:
        assert r.status_code == 200


def test_service_level_raises_before_state_change(settings):
    _, app = make(settings, FakeLLMClient())
    oid = _draft(app)
    _store(app, oid, json.dumps({"level": "high"}))
    db = app.state.s.db
    with pytest.raises(orders.RiskAckRequiredError):
        orders.confirm(db, "demo1", oid)
    assert orders.confirm(db, "demo1", oid, True)["status"] == "confirmed"
