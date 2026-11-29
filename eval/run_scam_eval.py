"""Đo bộ kiểm tra lừa đảo trên các ca có nhãn, theo ba cấu hình: luật một mình, LLM một mình, gộp.

Mặc định chạy offline (chỉ luật), không gọi mạng, không cần khóa API:

    cd backend
    .\\.venv\\Scripts\\python ..\\eval\\run_scam_eval.py --set dev2

Chọn bộ ca bằng `--set`: dev (scam_cases.jsonl, mặc định), dev2, heldout2, legacy (scam_cases_heldout.jsonl).
`--heldout` giữ lại như cách viết cũ của `--set legacy`.

Thêm `--llm` để chạy thêm cấu hình LLM và gộp bằng LLM_Client thật (DeepSeek) và Scam_Cache. Trước lần gọi đầu tiên,
script in số lần gọi dự kiến (không tính ca đã có trong cache) cùng chi phí ước tính, rồi hỏi xác nhận (hoặc dùng `--yes`).
`--estimate-only` chỉ in ước tính rồi thoát. `--repeat N` (2 đến 3) lặp cấu hình LLM N lần, các lần sau lần đầu bỏ qua cache,
và báo cáo độ dao động giữa các lần.

Với cấu hình LLM, ca nào gọi lỗi hoặc không có tín hiệu sẽ tính như "không cảnh báo". Heldout_Set2 chỉ nên đo một lần
mỗi cấu hình sau Freeze_Point, không chạy lại để chỉnh số.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))

from app.llm import estimate_cost  # noqa: E402
from app.scamcheck import MAX_TEXT, check  # noqa: E402
from app.scamcheck_llm import SYSTEM_PROMPT, LlmScoreResult, cache_key, score  # noqa: E402
from app.scamcheck_merge import merge  # noqa: E402

ORDER = ["low", "medium", "high", "critical"]
CASE_FILES = {
    "dev": "scam_cases.jsonl",
    "dev2": "scam_cases_dev2.jsonl",
    "heldout2": "scam_cases_heldout2.jsonl",
    "legacy": "scam_cases_heldout.jsonl",
}
SET_NOTES = {
    "dev": "Bộ phát triển cũ (đã dùng để chỉnh luật, số liệu lạc quan)",
    "dev2": "Dev_Set2 (bộ dùng để chỉnh luật và prompt)",
    "heldout2": "Heldout_Set2 (giữ riêng; chỉ đo một lần mỗi cấu hình sau Freeze_Point)",
    "legacy": "Scam_Legacy_Heldout (bộ giữ riêng cũ, dùng đo không hồi quy)",
}
THRESHOLDS = (("medium", "Cảnh báo (trung bình trở lên)"), ("high", "Nguy cơ cao (cao trở lên)"))
CONFIGS = (("rule", "Luật một mình"), ("llm", "LLM một mình"), ("merged", "Gộp luật + LLM"))
EST_COMPLETION_TOKENS = 250  # JSON ngắn: vài tín hiệu và một câu nhận định
CHARS_PER_TOKEN = 3  # tiếng Việt, ước lượng thiên cao
EMPTY_AI = LlmScoreResult()
EMPTY_RULE = {"score": 0, "signals": [], "urls": []}


def load(path: Path = HERE / "scam_cases.jsonl") -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def is_positive(case: dict) -> bool:
    return case["label"] in (1, "scam")


def rule_reports(cases: list[dict]) -> list[dict]:
    return [check(c["text"]) for c in cases]


def evaluate(cases: list[dict], min_level: str, reports: list[dict] | None = None) -> dict:
    """Đếm TP/FP/FN/TN. `reports` là báo cáo theo từng ca (mặc định: báo cáo của bộ luật)."""
    if reports is None:
        reports = rule_reports(cases)
    tp = fp = fn = tn = 0
    wrong: list[dict] = []
    for c, report in zip(cases, reports):
        flagged = ORDER.index(report["level"]) >= ORDER.index(min_level)
        positive = is_positive(c)
        if flagged and positive:
            tp += 1
        elif flagged:
            fp += 1
            wrong.append({"id": c["id"], "kind": "báo nhầm", "level": report["level"], "text": c["text"][:70]})
        elif positive:
            fn += 1
            wrong.append({"id": c["id"], "kind": "bỏ sót", "level": report["level"], "text": c["text"][:70]})
        else:
            tn += 1
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {"min_level": min_level, "tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision, "recall": recall,
            "false_positive_rate": fp / (fp + tn) if fp + tn else 0.0, "wrong": wrong}


def build_reports(rules: list[dict], ai_results: list[LlmScoreResult] | None) -> dict[str, list[dict]]:
    """Báo cáo theo từng cấu hình. Không có kết quả LLM thì chỉ có cấu hình luật."""
    out = {"rule": rules}
    if ai_results is not None:
        out["llm"] = [merge(EMPTY_RULE, ai, []) for ai in ai_results]
        out["merged"] = [merge(r, ai, []) for r, ai in zip(rules, ai_results)]
    return out


# ---------------------------------------------------------------- ước tính và gọi LLM


def estimate_llm(cases: list[dict], cache, repeat: int = 1, *, provider: str = "deepseek") -> tuple[int, float]:
    """Số lần gọi LLM dự kiến và chi phí ước tính (USD). Ca đã có trong cache và ca trùng văn bản không tính ở lần đầu."""
    seen: set[str] = set()
    first_texts: list[str] = []
    all_texts: list[str] = []
    for c in cases:
        text = (c["text"] or "")[:MAX_TEXT]
        if not text.strip():
            continue
        all_texts.append(text)
        key = cache_key(text, provider=provider)
        if key in seen:
            continue
        seen.add(key)
        if cache is None or cache.get(key) is None:
            first_texts.append(text)
    texts = first_texts + all_texts * max(0, repeat - 1)  # các lần sau bỏ qua cache nên gọi lại toàn bộ
    cost = sum(estimate_cost((len(SYSTEM_PROMPT) + len(t)) // CHARS_PER_TOKEN + 20, EST_COMPLETION_TOKENS) for t in texts)
    return len(texts), cost


class CountingClient:
    """Bọc ChatClient để đếm số lần gọi thực tế."""

    def __init__(self, inner):
        self._inner = inner
        self.calls = 0

    def stream(self, messages, tools=None, mode="fast"):
        self.calls += 1
        return self._inner.stream(messages, tools, mode)


def run_llm(cases: list[dict], llm, cache, settings, cost_guard) -> list[LlmScoreResult]:
    return [score(llm, cache, cost_guard, settings, "eval", c["text"]) for c in cases]


# ---------------------------------------------------------------- in kết quả


def print_config(name: str, reports: list[dict], cases: list[dict]) -> None:
    print(f"== {name} ==")
    for level, title in THRESHOLDS:
        r = evaluate(cases, level, reports)
        print(f"{title}: precision {r['precision']:.0%}, recall {r['recall']:.0%}, báo nhầm {r['false_positive_rate']:.0%} "
              f"(TP {r['tp']}, FP {r['fp']}, FN {r['fn']}, TN {r['tn']})")
        for w in r["wrong"]:
            print(f"   - {w['id']} {w['kind']} (mức {w['level']}): {w['text']}")
    print()


def print_variation(runs: list[dict[str, list[dict]]], cases: list[dict]) -> None:
    """Độ dao động giữa các lần chạy LLM: khoảng min-max của recall, báo nhầm và số ca đổi quyết định."""
    print(f"== Độ dao động giữa {len(runs)} lần chạy LLM ==")
    for key, name in CONFIGS[1:]:
        for level, title in THRESHOLDS:
            res = [evaluate(cases, level, run[key]) for run in runs]
            rec = [r["recall"] for r in res]
            fpr = [r["false_positive_rate"] for r in res]
            flags = [[ORDER.index(rep["level"]) >= ORDER.index(level) for rep in run[key]] for run in runs]
            changed = sum(1 for col in zip(*flags) if len(set(col)) > 1)
            print(f"{name}, {title}: recall {min(rec):.0%}-{max(rec):.0%} (độ lệch chuẩn {statistics.pstdev(rec):.3f}), "
                  f"báo nhầm {min(fpr):.0%}-{max(fpr):.0%}, {changed}/{len(cases)} ca đổi quyết định")
    print()


def confirm_proceed(calls: int, cost: float, assume_yes: bool, ask: Callable[[str], str] | None) -> bool:
    if assume_yes:
        return True
    if ask is None:
        ask = input if sys.stdin.isatty() else None
    if ask is None:
        print("Không có cờ --yes và không có đầu vào tương tác: dừng trước khi gọi LLM.")
        return False
    return ask(f"Gọi khoảng {calls} lần, chi phí ước tính {cost:.3f} USD. Tiếp tục? [y/N] ").strip().lower() in ("y", "yes", "có")


def run(args: argparse.Namespace, llm=None, cache=None, ask: Callable[[str], str] | None = None) -> int:
    """Chạy đánh giá. `llm`/`cache`/`ask` cho phép tiêm LLM giả khi kiểm thử."""
    name = args.set
    cases = load(HERE / CASE_FILES[name])
    print(SET_NOTES[name])
    pos = sum(is_positive(c) for c in cases)
    print(f"{len(cases)} ca ({pos} có dấu hiệu lừa đảo, {len(cases) - pos} bình thường)\n")
    rules = rule_reports(cases)

    if not args.llm:
        print_config(CONFIGS[0][1], rules, cases)
        return 0

    from app.config import Settings
    from app.db import Database
    from app.limits import CostGuard
    from app.scamcheck_cache import DEFAULT_CACHE_PATH, ScamCache
    settings = Settings.from_env()

    if cache is None:
        cache = ScamCache(str(HERE.parent / DEFAULT_CACHE_PATH))
    repeat = max(1, min(args.repeat, 3))
    calls, cost = estimate_llm(cases, cache, repeat, provider=settings.llm_provider)
    print(f"Ước tính: khoảng {calls} lần gọi LLM (không tính ca đã có trong cache), chi phí khoảng {cost:.3f} USD "
          f"(ước tính theo số ký tự, chưa phải số đo)")
    if args.estimate_only:
        return 0
    if calls and not confirm_proceed(calls, cost, args.yes, ask):
        print("Đã hủy, chưa gọi LLM.")
        return 1

    if llm is None:
        from app.llm import create_client
        llm = create_client(settings)
    counter = CountingClient(llm)

    runs: list[dict[str, list[dict]]] = []
    with tempfile.TemporaryDirectory() as tmp:
        guard = CostGuard(Database(str(Path(tmp) / "scam_eval.db")), settings)
        for i in range(repeat):
            ai = run_llm(cases, counter, cache if i == 0 else None, settings, guard)
            runs.append(build_reports(rules, ai))
        spent = guard.spent()
    print(f"Số lần gọi LLM thực tế: {counter.calls}, chi phí ghi nhận khoảng {spent:.4f} USD\n")

    for key, title in CONFIGS:
        print_config(title + (" (lần 1)" if repeat > 1 and key != "rule" else ""), runs[0][key], cases)
    if repeat > 1:
        print_variation(runs, cases)
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Đo bộ kiểm tra lừa đảo (luật, LLM, gộp).")
    ap.add_argument("--set", choices=list(CASE_FILES), default="dev", help="bộ ca cần đo")
    ap.add_argument("--heldout", action="store_true", help="cách viết cũ của --set legacy")
    ap.add_argument("--llm", action="store_true", help="chạy thêm LLM theo LLM_PROVIDER; có tốn chi phí")
    ap.add_argument("--repeat", type=int, default=1, choices=[1, 2, 3], help="lặp cấu hình LLM N lần (2 đến 3), bỏ qua cache từ lần 2")
    ap.add_argument("--yes", action="store_true", help="bỏ qua bước hỏi xác nhận sau khi in ước tính")
    ap.add_argument("--estimate-only", action="store_true", help="với --llm: chỉ in ước tính rồi thoát")
    args = ap.parse_args(argv)
    if args.heldout:
        args.set = "legacy"
    if args.repeat > 1 and not args.llm:
        ap.error("--repeat cần đi cùng --llm")
    return args


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    return run(parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
