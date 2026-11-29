"""Gộp Rule_Signal, AI_Signal và Price_Signal thành một Risk_Report duy nhất (Risk_Merger).

Hàm thuần, không gọi mạng hay LLM. Mức `critical` chỉ đạt được khi có ít nhất một Rule_Signal;
chỉ có AI_Signal hoặc Price_Signal thì tối đa `high`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .risk_sources import matching_sources
from .scamcheck import ADVICE, LEVELS
from .scamcheck_llm import LlmScoreResult, normalize

PRICE_POINTS = {"medium": 15, "high": 25}
AI_POINTS = {"low": 8, "medium": 15, "high": 25}
MAX_SCORE = 100
LEVEL_ORDER = ("low", "medium", "high", "critical")
DEFAULT_DISCLAIMER = "Đây là phân tích dấu hiệu bằng luật tự động, không phải kết luận ai đó lừa đảo."


@dataclass(frozen=True)
class Signal:
    label: str
    severity: str
    source: str  # rule | ai | price
    evidence: str | None = None
    price_detail: dict | None = None  # chỉ cho source="price": unit_price_vnd, median_vnd, percent, peer_count
    code: str | None = None  # mã luật của Rule_Signal
    from_url: bool = False  # Rule_Signal sinh từ phân tích link (giao diện đã hiện ở mục link)

    def get(self, key: str, default: Any = None) -> Any:
        value = getattr(self, key, default)
        return default if value is None else value

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)

    def to_dict(self) -> dict:
        out: dict[str, Any] = {"label": self.label, "severity": self.severity, "source": self.source}
        if self.evidence:
            out["evidence"] = self.evidence
        if self.price_detail is not None:
            out["price_detail"] = self.price_detail
        if self.code:
            out["code"] = self.code
        if self.from_url:
            out["from_url"] = True
        return out


def _from_rule(raw: dict) -> Signal:
    return Signal(label=raw["label"], severity=raw["severity"], source="rule", evidence=raw.get("evidence"),
                  code=raw.get("code"), from_url=bool(raw.get("from_url")))


def merge(rule_report: dict, ai_result: LlmScoreResult, price_signals: list[Signal]) -> dict:
    """Risk_Report: {score, level, headline, signals, urls, advice, ai_note?, disclaimer}."""
    rule_signals = [_from_rule(s) for s in rule_report.get("signals", [])]
    seen_evidence = {normalize(s.evidence) for s in rule_signals if s.evidence}

    prices = [Signal(label=p.label, severity=p.severity, source="price", evidence=p.evidence,
                     price_detail=p.price_detail) for p in price_signals]

    ai_signals: list[Signal] = []
    for a in ai_result.signals:
        if normalize(a.evidence) in seen_evidence:  # Rule_Signal đã tính cùng bằng chứng: không cộng điểm hai lần
            continue
        ai_signals.append(Signal(label=a.label, severity=a.severity, source="ai", evidence=a.evidence))

    score = int(rule_report.get("score", 0))
    score += sum(PRICE_POINTS.get(p.severity, 0) for p in prices)
    score += sum(AI_POINTS.get(a.severity, 0) for a in ai_signals)
    score = max(0, min(score, MAX_SCORE))

    level, headline = next((lv, hd) for threshold, lv, hd in LEVELS if score >= threshold)
    if not rule_signals and level == "critical":
        level = "high"
        headline = next(hd for _, lv, hd in LEVELS if lv == "high")

    report: dict[str, Any] = {
        "score": score, "level": level, "headline": headline,
        "signals": rule_signals + prices + ai_signals,
        "urls": rule_report.get("urls", []),
        "advice": ADVICE[level],
    }
    if references := matching_sources(s.code for s in rule_signals):
        report["references"] = references
    note = (ai_result.note or "").strip()
    if note:
        report["ai_note"] = note
    report["disclaimer"] = ("Đánh giá tự động dựa trên dấu hiệu trong nội dung. Hãy xác minh người bán qua kênh chính thức."
                            if ai_signals or note else rule_report.get("disclaimer") or DEFAULT_DISCLAIMER)
    return report
