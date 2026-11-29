"""Đơn nháp và xác nhận mô phỏng.

Agent chỉ gọi create_draft. Chỉ endpoint do người dùng bấm mới gọi confirm.
"""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timedelta

import logging

from . import catalog, scamcheck, scamcheck_merge
from .catalog import KINDS
from .config import Settings
from .db import Database
from .scamcheck_llm import LlmScoreResult
from .seed import now_ict

log = logging.getLogger("momo.orders")
MAX_SELLER_TEXT = 4000

MAX_ITEMS = 5
MAX_QTY = 10
DRAFT_TTL = timedelta(minutes=30)


class OrderError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code  # not_found | invalid | conflict
        self.message = message


class RiskAckRequiredError(OrderError):
    """Đơn có mức rủi ro từ high trở lên nhưng người dùng chưa xác nhận đã đọc cảnh báo."""

    def __init__(self, message: str = "Đơn này có dấu hiệu rủi ro cao, cần xác nhận đã đọc cảnh báo trước khi tiếp tục"):
        super().__init__("risk_ack_required", message)


_LEVEL_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}


def _stored_level(db: Database, username: str, order_id: str) -> str | None:
    """Mức rủi ro đã lưu trong risk_json của đơn (nguồn tin duy nhất, không lấy từ client).

    NULL hoặc không có khóa level: không có mức. JSON hỏng hoặc mức lạ: coi là 'high' (từ chối an toàn).
    """
    with db.conn() as c:
        row = c.execute("SELECT risk_json FROM orders WHERE id = ? AND username = ?", (order_id, username)).fetchone()
    raw = row["risk_json"] if row else None
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return "high"
    if not isinstance(data, dict):
        return "high"
    level = data.get("level")
    if level is None:
        return None
    return level if level in _LEVEL_ORDER else "high"


def _required_stock(kind: str, quantity: int) -> int:
    # Lưu trú: quantity là số đêm, mỗi đêm cần 1 phòng trống. Các loại khác cần đủ số lượng.
    return 1 if kind == "lodging" else quantity


_WHEN_FIELD = {"event": "starts_at", "transport": "departs_at", "tour": "departs_on"}


def _safety_check(db: Database, kind_items: list[tuple[str, dict]], seller_text: str | None, settings: Settings,
                  seller_score: LlmScoreResult | None = None) -> dict:
    """Safety_Check của đơn: Scam_Checker trên seller_text (nếu có) và Price_Checker trên từng mục.

    Không bao giờ raise: lỗi được ghi vào trường error và mức rủi ro để ở low.
    """
    try:
        report = None
        if seller_text and seller_text.strip():
            rule_report = scamcheck.check(seller_text[:MAX_SELLER_TEXT])
            merged = scamcheck_merge.merge(rule_report, seller_score or LlmScoreResult(), [])
            report = {k: merged[k] for k in ("score", "level", "headline", "urls", "advice", "disclaimer")}
            report.update({k: merged[k] for k in ("ai_note", "references") if k in merged})
            report["signals"] = [s.to_dict() for s in merged["signals"]]
            report["urls"] = [{k: u[k] for k in ("host", "official_for", "issues")} for u in merged["urls"]]
        prices = [p for kind, item in kind_items if (p := catalog.check_price(db, kind, item, settings)) is not None]
        level = report["level"] if report else "low"
        if prices and _LEVEL_ORDER[level] < _LEVEL_ORDER["medium"]:
            level = "medium"  # giá thấp bất thường chỉ là tín hiệu cần thận trọng, không tự nâng lên high
        return {"risk_report": report, "price_signals": [p.to_dict() for p in prices], "level": level, "error": None}
    except Exception as exc:  # noqa: BLE001 - tính Safety_Check không được làm hỏng việc tạo đơn
        log.exception("không tính được Safety_Check")
        return {"risk_report": None, "price_signals": [], "level": "low", "error": f"{type(exc).__name__}: {exc}"[:300]}


def create_draft(db: Database, username: str, items: list[dict], trip_id: str | None = None,
                 seller_text: str | None = None, settings: Settings | None = None, *,
                 seller_score: LlmScoreResult | None = None) -> dict:
    if not isinstance(items, list) or not items:
        raise OrderError("invalid", "Cần ít nhất một mục")
    if len(items) > MAX_ITEMS:
        raise OrderError("invalid", f"Tối đa {MAX_ITEMS} mục mỗi đơn")
    if trip_id is not None:
        with db.conn() as c:
            if not c.execute("SELECT 1 FROM trips WHERE id = ? AND username = ?", (trip_id, username)).fetchone():
                raise OrderError("not_found", "Không tìm thấy chuyến đi này")
    lines = []
    kind_items: list[tuple[str, dict]] = []
    for it in items:
        ref_id = str(it.get("ref_id", ""))
        try:
            qty = int(it.get("quantity", 1))
        except (TypeError, ValueError) as exc:
            raise OrderError("invalid", "quantity phải là số nguyên") from exc
        if not 1 <= qty <= MAX_QTY:
            raise OrderError("invalid", f"quantity phải từ 1 đến {MAX_QTY}")
        found = catalog.get_item(db, ref_id)
        if not found:
            raise OrderError("not_found", f"Không tìm thấy mục {ref_id}")
        kind, item = found
        price, stock, title = catalog.unit_price_and_stock(item, kind)
        if stock < _required_stock(kind, qty):
            raise OrderError("conflict", f"{title} không còn đủ chỗ")
        when_at = item.get(_WHEN_FIELD[kind]) if kind in _WHEN_FIELD else None
        if kind == "tour" and when_at:  # tour chỉ có ngày khởi hành: đổi sang date-time đầu ngày giờ Việt Nam
            when_at = f"{when_at}T00:00:00+07:00"
        lines.append((ref_id, kind, title, qty, price, item["deeplink"], when_at))
        kind_items.append((kind, item))
    total = sum(q * p for _, _, _, q, p, _, _ in lines)
    order_id = "ord_" + secrets.token_hex(4)
    created = now_ict().isoformat()
    safety = _safety_check(db, kind_items, seller_text if isinstance(seller_text, str) else None,
                           settings or Settings.from_env(), seller_score)
    with db.conn() as c:
        c.execute("INSERT INTO orders(id, username, status, total_vnd, created_at, confirmed_at, trip_id, risk_json) "
                  "VALUES (?,?,?,?,?,NULL,?,?)",
                  (order_id, username, "draft", total, created, trip_id, json.dumps(safety, ensure_ascii=False)))
        c.executemany("INSERT INTO order_items(order_id, ref_id, kind, title, quantity, unit_price_vnd, deeplink, when_at) "
                      "VALUES (?,?,?,?,?,?,?,?)", [(order_id, *line) for line in lines])
    return get_order(db, username, order_id)


def get_order(db: Database, username: str, order_id: str) -> dict:
    with db.conn() as c:
        o = c.execute("SELECT * FROM orders WHERE id = ? AND username = ?", (order_id, username)).fetchone()
        if not o:
            raise OrderError("not_found", "Không tìm thấy đơn")
        rows = c.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
    return _order_dict(o, rows)


def _safety_dict(raw) -> dict | None:
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _order_dict(o, rows) -> dict:
    status = o["status"]
    if status == "draft" and now_ict() - datetime.fromisoformat(o["created_at"]) > DRAFT_TTL:
        status = "expired"
    return {
        "id": o["id"], "status": status, "trip_id": o["trip_id"],
        "expires_at": (datetime.fromisoformat(o["created_at"]) + DRAFT_TTL).isoformat() if o["status"] == "draft" else None,
        "items": [{"ref_id": r["ref_id"], "kind": r["kind"], "title": r["title"], "quantity": r["quantity"],
                   "unit_price_vnd": r["unit_price_vnd"], "deeplink": r["deeplink"], "when_at": r["when_at"]} for r in rows],
        "total_vnd": o["total_vnd"], "created_at": o["created_at"], "confirmed_at": o["confirmed_at"],
        "safety_check": _safety_dict(o["risk_json"]),
    }


def list_orders(db: Database, username: str, limit: int = 50) -> list[dict]:
    """Đơn của một người dùng, mới nhất trước. Chỉ đọc đúng dữ liệu của người đó."""
    with db.conn() as c:
        orders_rows = c.execute("SELECT * FROM orders WHERE username = ? ORDER BY created_at DESC LIMIT ?", (username, limit)).fetchall()
        ids = [o["id"] for o in orders_rows]
        items = c.execute(f"SELECT * FROM order_items WHERE order_id IN ({','.join('?' * len(ids))})", ids).fetchall() if ids else []
    by_order: dict[str, list] = {}
    for r in items:
        by_order.setdefault(r["order_id"], []).append(r)
    return [_order_dict(o, by_order.get(o["id"], [])) for o in orders_rows]


def upcoming(db: Database, username: str, within_days: int | None = None) -> list[dict]:
    """Các mục của đơn đã xác nhận có thời điểm trong tương lai, sớm nhất trước."""
    now = now_ict().isoformat()
    out = []
    for order in list_orders(db, username):
        if order["status"] != "confirmed":
            continue
        for it in order["items"]:
            when = it.get("when_at")
            if when and when >= now:
                out.append({"order_id": order["id"], "ref_id": it["ref_id"], "kind": it["kind"], "title": it["title"],
                            "quantity": it["quantity"], "when_at": when})
    out.sort(key=lambda x: x["when_at"])
    if within_days is not None:
        limit = (now_ict() + timedelta(days=within_days)).isoformat()
        out = [x for x in out if x["when_at"] <= limit]
    return out


def confirm(db: Database, username: str, order_id: str, acknowledged_risk: bool = False) -> dict:
    """Xác nhận mô phỏng. Kiểm tra lại giá và tồn kho tại thời điểm xác nhận.

    Nếu mức rủi ro đã lưu trong DB từ high trở lên thì cần acknowledged_risk is True.
    """
    order = get_order(db, username, order_id)
    if order["status"] == "confirmed":
        return order
    if order["status"] == "expired":
        raise OrderError("conflict", "Đơn nháp đã hết hạn, hãy tạo lại")
    if order["status"] != "draft":
        raise OrderError("conflict", "Đơn không ở trạng thái có thể xác nhận")
    level = _stored_level(db, username, order_id)
    if level is not None and _LEVEL_ORDER[level] >= _LEVEL_ORDER["high"] and acknowledged_risk is not True:
        raise RiskAckRequiredError()
    with db.conn() as c:
        c.execute("BEGIN IMMEDIATE")
        for it in order["items"]:
            kind = it["kind"]
            table, _, price_col, stock_col = KINDS[kind]
            row = c.execute(f"SELECT {price_col} AS p, {stock_col} AS s FROM {table} WHERE id = ?", (it["ref_id"],)).fetchone()
            if not row:
                raise OrderError("conflict", f"{it['title']} không còn tồn tại")
            if row["p"] != it["unit_price_vnd"]:
                raise OrderError("conflict", f"Giá của {it['title']} đã thay đổi, hãy tạo lại đơn")
            if row["s"] < _required_stock(kind, it["quantity"]):
                raise OrderError("conflict", f"{it['title']} đã hết chỗ")
        for it in order["items"]:
            table, _, _, stock_col = KINDS[it["kind"]]
            c.execute(f"UPDATE {table} SET {stock_col} = {stock_col} - ? WHERE id = ?",
                      (_required_stock(it["kind"], it["quantity"]), it["ref_id"]))
        c.execute("UPDATE orders SET status='confirmed', confirmed_at=? WHERE id=? AND username=? AND status='draft'",
                  (now_ict().isoformat(), order_id, username))
    return get_order(db, username, order_id)
