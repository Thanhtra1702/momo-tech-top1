# Design Document

## Overview

"Mua an toàn" (safe-purchase-guard) nâng cấp trợ lý đặt vé/du lịch hiện có (FastAPI + React/Vite + SQLite, LLM qua `openai` SDK trỏ DeepSeek) thành một cổng chặn lừa đảo chạy ngay trước lúc người dùng xác nhận thanh toán. Thiết kế giữ nguyên kiến trúc hiện tại (agent gọi tool, tool thuần Python, SQLite một kết nối mỗi lần dùng, SSE cho chat) và thêm bốn khối mới:

1. **LLM_Scorer** (`backend/app/scamcheck_llm.py`) — bổ sung cho `Scam_Checker` bằng một lần gọi LLM nhanh, có cache theo file và giới hạn chi phí.
2. **Risk_Merger** — gộp `Rule_Signal` (từ `scamcheck.check`), `AI_Signal` (từ `LLM_Scorer`) và `Price_Signal` (từ `Price_Checker` mới trong `catalog.py`) thành một `Risk_Report` duy nhất.
3. **Price_Checker** — so đơn giá một mục với giá trung vị `Peer_Group` cùng loại, lấy dữ liệu từ các bảng danh mục đã có.
4. **Cổng an toàn** — `orders.py` lưu `Safety_Check` vào cột mới `risk_json`; `Confirm_Endpoint` (`POST /orders/{id}/confirm`) từ chối xác nhận khi `Risk_Level >= high` và thiếu `Warning_Ack`; `OrderPage.tsx` hiển thị khung cảnh báo và checkbox.

Nguyên tắc giữ nguyên từ hệ thống hiện có: mọi con số (giá, chi phí, tồn kho) đến từ SQL/code, không từ LLM; nội dung bên ngoài (Seller_Text, dữ liệu danh mục) luôn được agent và LLM_Scorer xử lý như dữ liệu không đáng tin, không phải chỉ thị; Assistant_Agent không có đường gọi `Confirm_Endpoint`.

## Vấn đề cần làm rõ trước khi thiết kế chi tiết

### 1. Tên hai bộ giữ riêng (heldout) đang trùng và nhập nhằng

Repo hiện có hai cặp bộ dev/heldout độc lập, phục vụ hai mục đích khác nhau:

| Mục đích | File dev | File heldout | Số ca heldout |
|---|---|---|---|
| Đánh giá **agent** (tool-calling, hội thoại) | `eval/cases.jsonl` (55 ca) | `eval/cases_heldout.jsonl` | 31 ca |
| Đánh giá **bộ luật lừa đảo** (`scamcheck.check`) | `eval/scam_cases.jsonl` (54 ca) | `eval/scam_cases_heldout.jsonl` | 36 ca |

Thuật ngữ `Legacy_Heldout` trong `requirements.md` ("Legacy_Heldout: Bộ ca cũ `eval/scam_cases_heldout.jsonl`, không được dùng làm nguồn sinh luật") chỉ rõ **bộ thứ hai** (36 ca, luật lừa đảo) bằng đường dẫn file, nhưng cái tên "Legacy_Heldout" không tự nói lên điều đó — một người đọc nhanh dễ nhầm với `cases_heldout.jsonl` (31 ca, đánh giá agent) vì cả hai đều là "heldout". Yêu cầu 12.5 và 12.8 càng làm rõ sự nhập nhằng: 12.8 nói "Legacy_Heldout **31 ca**" — đó là số ca của `cases_heldout.jsonl` (bộ agent), không phải 36 ca của `scam_cases_heldout.jsonl`. Đây là một mâu thuẫn số liệu cần sửa trong `requirements.md`, không chỉ là vấn đề đặt tên.

**Đề xuất tên rõ ràng** (dùng xuyên suốt design/tasks, không đổi tên file thật để tránh phá vỡ test hiện có như `test_rule_check.py`, `run_scam_eval.py`):

- `Scam_Legacy_Heldout` = `eval/scam_cases_heldout.jsonl` (36 ca, bộ luật lừa đảo cũ, dùng để đo không hồi quy, không dùng để sinh luật mới).
- `Agent_Heldout` = `eval/cases_heldout.jsonl` (31 ca, đánh giá hội thoại/tool-calling của agent, **không** đổi — thuộc Requirement 12.8 "bộ đánh giá agent").
- `Scam_Dev_Set2` = `Dev_Set2` trong requirements (file mới, ví dụ `eval/scam_cases_dev2.jsonl`).
- `Scam_Heldout_Set2` = `Heldout_Set2` trong requirements (file mới, ví dụ `eval/scam_cases_heldout2.jsonl`).

**Cần sửa trong `requirements.md`:**
- Định nghĩa `Legacy_Heldout` trong Glossary: đổi tên thuật ngữ thành `Scam_Legacy_Heldout` để không trùng khái niệm với bộ heldout của agent.
- Yêu cầu 12.8: sửa "Legacy_Heldout 31 ca của bộ đánh giá agent" — câu này đang gán nhãn "Legacy_Heldout" (thuật ngữ luật lừa đảo) cho bộ agent (31 ca). Cần tách rõ: "chạy một lần ở chế độ nhanh trên bộ phát triển agent 55 ca (`cases.jsonl`), `Agent_Heldout` 31 ca (`cases_heldout.jsonl`) và bộ phase2 23 ca; và riêng biệt, hồi quy `Scam_Legacy_Heldout` 36 ca cho bộ luật lừa đảo."
- Yêu cầu 2.2: xác nhận lại Heldout_Set2 "không trùng nguyên văn với... Legacy_Heldout" — giữ nguyên ý (so với `scam_cases_heldout.jsonl`), chỉ cần đổi tên thuật ngữ.

Thiết kế này dùng tên đề xuất trong toàn bộ tài liệu còn lại để tránh lẫn lộn; mã nguồn vẫn dùng đường dẫn file thật.

### 2. Số công cụ: README ghi 18, Requirement 5.8 ghi 17

`backend/app/tools.py` hiện có đúng 18 `Tool` trong danh sách `TOOLS` (đếm được: search_events, search_transport, search_lodging, search_tours, get_weather, get_places, compare_options, build_itinerary, save_preference, recall_memory, create_order_draft, get_my_orders, check_scam, create_trip, set_trip_budget, add_expense, get_trip_budget, split_bill = 18). README mô tả đúng con số này ("18 công cụ").

Yêu cầu 5.8 nói "hành vi của 17 công cụ còn lại **ngoài** `check_scam` và `create_order_draft`" — nghĩa là 18 công cụ tổng, trừ 2 công cụ bị sửa (`check_scam` đổi để dùng Risk_Merger, `create_order_draft` đổi để nhận `seller_text` và lưu `risk_json`), còn lại 16 công cụ không đổi — không phải 17. Số "17" trong yêu cầu 5.8 là sai (18 − 2 = 16, hoặc nếu ý là "17 công cụ ngoài check_scam" thì chỉ trừ 1, không khớp với văn bản "ngoài check_scam và create_order_draft").

**Cần sửa trong `requirements.md`:** yêu cầu 5.8 đổi "17 công cụ" thành "16 công cụ", để khớp 18 (README) − 2 (`check_scam`, `create_order_draft` bị sửa) = 16. Thiết kế dưới đây dùng con số 16 làm căn cứ viết test không hồi quy (`test_tools.py` hiện có sẽ được mở rộng để đếm và liệt kê rõ danh sách 16 tool không đổi theo tên, không theo số đếm suông, để tránh lệch số lần nữa khi danh sách tool thay đổi).

### 3. Nơi đặt các ngưỡng đã giả định

Tất cả ngưỡng số dưới đây được đưa vào `Settings` (`backend/app/config.py`, đọc từ biến môi trường qua `Settings.from_env()`, có giá trị mặc định literal trong `@dataclass`) theo đúng cách các hằng số cấu hình hiện có (`daily_cost_cap_usd`, `rate_limit_per_min`...) — **không** hard-code trong module logic, để dev/eval có thể điều chỉnh khi hiệu chỉnh luật trên `Scam_Dev_Set2` mà không sửa code:

| Ngưỡng | Biến môi trường | Mặc định | Dùng ở |
|---|---|---|---|
| Ngưỡng giá "thấp bất thường" (medium) | `PRICE_ANOMALY_MEDIUM_RATIO` | `0.5` | `catalog.py` Price_Checker |
| Ngưỡng giá "thấp bất thường" (high) | `PRICE_ANOMALY_HIGH_RATIO` | `0.25` | `catalog.py` Price_Checker |
| Số mục tối thiểu của Peer_Group | `PRICE_PEER_MIN_SAMPLES` | `5` | `catalog.py` Price_Checker |
| Timeout gọi LLM_Scorer | `SCAM_LLM_TIMEOUT_S` | `15.0` | `scamcheck_llm.py` |
| Số AI_Signal tối đa giữ lại | `SCAM_LLM_MAX_SIGNALS` | `5` | `scamcheck_llm.py` |
| Độ dài tối đa `label` AI_Signal | (hằng số nội bộ, không cần biến môi trường — không có lý do vận hành để đổi) | `120` | `scamcheck_llm.py` |
| Độ dài tối đa `evidence` AI_Signal | (hằng số nội bộ) | `200` | `scamcheck_llm.py` |
| Độ dài tối đa câu nhận định (`ai_note`) | (hằng số nội bộ) | `300` | `scamcheck_llm.py` |
| Bật/tắt LLM_Scorer | `SCAM_LLM_ENABLED` | `true` | `config.py` → `Settings.scam_llm_enabled` |

Lý do tách 3 ngưỡng đầu và timeout/max_signals ra biến môi trường nhưng để 3 độ dài ký tự là hằng số nội bộ: ba ngưỡng giá và timeout/max_signals là thứ nhóm phát triển **sẽ hiệu chỉnh khi đo trên `Scam_Dev_Set2`/`Scam_Heldout_Set2`** (yêu cầu 7, 12) — cần đổi được không sửa code. Giới hạn độ dài ký tự (120/200/300) chỉ là hàng rào chống lạm dụng token/hiển thị UI, không ảnh hưởng recall/precision, nên giữ là hằng số module để đơn giản, giống cách `MAX_RESULT_CHARS` trong `tools.py` hiện tại là hằng số.

```python
# backend/app/config.py — thêm vào Settings (giữ nguyên các field hiện có)
scam_llm_enabled: bool = True
price_anomaly_medium_ratio: float = 0.5
price_anomaly_high_ratio: float = 0.25
price_peer_min_samples: int = 5
scam_llm_timeout_s: float = 15.0
scam_llm_max_signals: int = 5
```

## Architecture

```mermaid
flowchart TB
    subgraph Agent["Assistant_Agent (agent.py)"]
        T[tools.py: t_check_scam / t_create_order_draft]
    end

    subgraph ScamLayer["Lớp kiểm tra lừa đảo"]
        RC[Scam_Checker<br/>scamcheck.py<br/>bộ luật, không gọi LLM]
        LS[LLM_Scorer<br/>scamcheck_llm.py]
        Cache[(Scam_Cache<br/>file JSON, ngoài git)]
        RM[Risk_Merger<br/>scamcheck_merge.py]
    end

    subgraph PriceLayer["Price_Checker (catalog.py)"]
        PC[so đơn giá với<br/>median Peer_Group]
    end

    subgraph OrderLayer["Order_Service (orders.py)"]
        CD[create_draft<br/>+ seller_text tùy chọn]
        CF[confirm<br/>đọc Risk_Level từ DB]
        DB[(SQLite orders.risk_json)]
    end

    subgraph UI["Frontend"]
        OP[OrderPage.tsx<br/>khung an toàn + checkbox]
        RR[Blocks.tsx RiskReport<br/>huy hiệu Luật/AI]
        QR[quickReplies.ts]
    end

    T -->|Seller_Text| RC
    RC -->|Rule_Signal| RM
    T -->|nếu SCAM_LLM_ENABLED| LS
    LS <-->|hash key| Cache
    LS -->|AI_Signal đã lọc| RM
    PC -->|Price_Signal| RM
    RM -->|Risk_Report| T
    T -->|risk_block| RR
    RR --> QR

    CD -->|gọi khi có seller_text/items| RC
    CD --> PC
    CD -->|Safety_Check| DB
    DB -->|risk_json| OP
    OP -->|acknowledged_risk| CF
    CF -->|đọc risk_json đã lưu| DB
```

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant OP as OrderPage
    participant API as Confirm_Endpoint
    participant OS as Order_Service
    participant DB as SQLite

    U->>OP: Mở trang đơn (risk_level=high)
    OP->>OP: Hiện khung an toàn + checkbox (vô hiệu nút)
    U->>OP: Tích "Tôi đã đọc cảnh báo"
    OP->>API: POST /orders/{id}/confirm {acknowledged_risk: true}
    API->>OS: confirm(order_id, acknowledged_risk)
    OS->>DB: SELECT risk_json FROM orders WHERE id=?
    DB-->>OS: risk_json.level = "high"
    alt acknowledged_risk != true
        OS-->>API: lỗi risk_ack_required
        API-->>OP: 409 {code: "risk_ack_required"}
    else acknowledged_risk == true
        OS->>DB: kiểm tra giá/tồn kho (như trước), UPDATE status=confirmed
        OS-->>API: order đã confirmed
        API-->>OP: 200 order
    end
```

## Components and Interfaces

### `backend/app/scamcheck_llm.py` (mới) — LLM_Scorer

```python
@dataclass(frozen=True)
class AiSignal:
    label: str; evidence: str; severity: str  # low|medium|high

@dataclass(frozen=True)
class LlmScoreResult:
    signals: tuple[AiSignal, ...]
    note: str
    used_cache: bool
    error: str | None  # None nếu không lỗi

PROMPT_VERSION = "v1"  # tăng khi đổi nội dung prompt; làm mọi khóa cache cũ thành miss

def cache_key(text: str, prompt_version: str = PROMPT_VERSION) -> str:
    """sha256(chuẩn hoá(text) + '|' + prompt_version), chuẩn hoá = strip + lower + gộp khoảng trắng."""

def score(llm: ChatClient, cache: ScamCache, cost: CostGuard, settings: Settings,
          username: str, text: str) -> LlmScoreResult:
    """Một lần gọi LLM_Client ở mode='fast' nếu: settings.scam_llm_enabled, chưa đạt Cost_Cap,
    và cache miss. Luôn trả LlmScoreResult hợp lệ (không raise) — lỗi/timeout/JSON hỏng -> signals=(), error=<lý do>."""
```

`score()` không bao giờ ném lỗi ra `tools.py`/`orders.py`: mọi nhánh lỗi (JSON sai, severity lạ, timeout, flag tắt, cost cap đạt) trả `LlmScoreResult(signals=(), ...)` kèm `error` phục vụ log. Việc gọi LLM dùng cùng `ChatClient.stream(...)` hiện có với `mode="fast"`, không cấp `tools=` (đối số `tools` để `None`), và áp timeout bằng cách chạy trong một thread phụ với `concurrent.futures` hoặc tái dùng `settings.llm_timeout_s` nhỏ hơn cho riêng lời gọi này — thiết kế dùng `ThreadPoolExecutor(max_workers=1).submit(...).result(timeout=settings.scam_llm_timeout_s)` để không phụ thuộc SDK có hỗ trợ timeout riêng theo call hay không (SDK OpenAI hiện cấu hình timeout ở mức client trong `LLMClient.__init__`, là timeout chung cho mọi lời gọi — `check_scam` cần timeout riêng ngắn hơn (15s) nên bọc bằng future, không đổi timeout toàn cục).

Prompt yêu cầu JSON: `{"signals": [{"label": str, "evidence": str, "severity": "low"|"medium"|"high"}], "note": str}`. Parse bằng `json.loads`; nếu không phải JSON hợp lệ hoặc thiếu khoá `signals`/`note` → trả rỗng + log lý do (yêu cầu 3.3).

Lọc AI_Signal theo thứ tự (yêu cầu 3.4–3.6), áp dụng cho từng signal rồi cắt danh sách:
1. Chuẩn hoá `evidence` và `text` (strip + lower + gộp khoảng trắng); loại nếu `evidence` chuẩn hoá không phải substring của `text` chuẩn hoá.
2. Loại nếu `severity` ∉ {low, medium, high}.
3. Cắt `label` ở 120, `evidence` ở 200, `note` ở 300 ký tự.
4. Giữ tối đa 5 signal đầu tiên còn lại sau lọc (thứ tự theo phản hồi LLM).

### `backend/app/scamcheck_cache.py` (mới) — Scam_Cache

```python
class ScamCache:
    """Cache dạng file JSON lines, một dòng mỗi khoá. Đường dẫn ngoài git (data/scam_cache.jsonl)."""
    def __init__(self, path: str): ...
    def get(self, key: str) -> LlmScoreResult | None: ...
    def put(self, key: str, result: LlmScoreResult) -> None: ...
```

Chỉ lưu các trường đã qua kiểm tra của `LlmScoreResult` (label/evidence/severity/note đã lọc) — không có trường nào chứa khóa API hay payload gốc của LLM, thỏa yêu cầu 4.9. Đường dẫn mặc định `data/scam_cache.jsonl`, thêm vào `.gitignore` cạnh mục `data/*.db` đã có.

### `backend/app/scamcheck_merge.py` (mới) — Risk_Merger

```python
@dataclass(frozen=True)
class Signal:
    label: str; severity: str; source: str  # rule|ai|price
    evidence: str | None = None
    price_detail: dict | None = None  # chỉ cho source="price": {unit_price_vnd, median_vnd, percent, peer_count}

def merge(rule_report: dict, ai_result: LlmScoreResult, price_signals: list[Signal]) -> dict:
    """Risk_Report: {score, level, headline, signals: list[Signal], urls, advice, ai_note, disclaimer}."""
```

Quy tắc gộp (theo yêu cầu 3.7–3.10, 5.6):
1. Mọi `Rule_Signal` từ `scamcheck.check()` → `Signal(source="rule")`.
2. Mọi `Price_Signal` từ `Price_Checker` → `Signal(source="price")`.
3. Mọi `AiSignal` đã lọc → `Signal(source="ai")`, **trừ** khi có `Rule_Signal` nào cùng `evidence` (so khớp sau chuẩn hoá) — khi đó bỏ AI_Signal đó để không cộng điểm hai lần.
4. Điểm tổng = điểm luật (như hiện tại, tối đa 100) + điểm từ Price_Signal (mỗi price signal cộng cố định: `medium` +15, `high` +25) + điểm AI_Signal còn lại sau lọc trùng (mỗi AI_Signal cộng theo `severity`: low +8, medium +15, high +25), rồi `min(score, 100)`.
5. Tính `level` theo `LEVELS` hiện có của `scamcheck.py`, với ràng buộc bổ sung: nếu không có `Rule_Signal` nào, `level` bị chặn tối đa ở `"high"` (không lên `"critical"`) dù điểm số có đạt ngưỡng 70.
6. `disclaimer` giữ nguyên câu hiện có trong `scamcheck.check()`.
7. `ai_note` = `ai_result.note` nếu không rỗng, bỏ trường này nếu rỗng (yêu cầu 5.3, "WHERE LLM_Scorer đã trả về câu nhận định").

### `backend/app/catalog.py` — Price_Checker (bổ sung)

```python
def peer_group(db: Database, kind: str, item: dict) -> list[int]:
    """Giá các mục CÙNG LOẠI, cùng route/city/kind theo Peer_Group, KHÔNG gồm chính item đang xét.
    - transport: cùng (origin_norm, destination_norm)
    - lodging: cùng (city_norm, kind)
    - event, tour: cùng (city_norm, kind)
    """

def check_price(db: Database, kind: str, item: dict, settings: Settings) -> Signal | None:
    """None nếu peer_group có < settings.price_peer_min_samples mục, hoặc đơn giá
    >= settings.price_anomaly_medium_ratio * median(peer). Ngược lại trả Signal(source='price',
    severity='high' nếu tỉ lệ < price_anomaly_high_ratio else 'medium',
    label cố định 'Giá thấp hơn mức thường gặp của nhóm cùng loại',
    price_detail={unit_price_vnd, median_vnd, percent, peer_count})."""
```

`median()` dùng `statistics.median` trên danh sách giá đã loại chính item. Hàm này được gọi cho từng dòng của đơn trong `orders.create_draft` (khi `create_order_draft` build lines) — không cần API tool riêng, vì requirement 7 không yêu cầu một tool mới mà chỉ yêu cầu `Price_Checker` chạy khi tạo đơn (requirement 8.3/8.4).

### `backend/app/orders.py` (sửa) — lưu Safety_Check

```python
def create_draft(db: Database, username: str, items: list[dict], trip_id: str | None = None,
                  seller_text: str | None = None) -> dict:
    """Như hiện tại, cộng thêm: tính Safety_Check (an toàn cả khi lỗi — try/except quanh toàn bộ
    phần tính rủi ro, lỗi thì risk_json={'error': str(exc)}) và lưu vào cột risk_json khi INSERT."""
```

`Safety_Check` JSON (cột `orders.risk_json`, kiểu TEXT chứa JSON hoặc NULL):
```json
{"risk_report": {...Risk_Report nếu có seller_text...} | null,
 "price_signals": [...Signal source=price cho từng item...],
 "level": "low|medium|high|critical",
 "error": "..." }
```
`level` ở gốc Safety_Check = mức cao nhất giữa `risk_report.level` (nếu có) và mức suy ra từ `price_signals` (coi mọi Price_Signal như tối đa `medium`, vì Price_Signal một mình không đủ để lên `high`/`critical` — chỉ là tín hiệu "cẩn trọng", nhất quán với tinh thần yêu cầu 7.7 "không kết luận lừa đảo"). `Confirm_Endpoint` dùng đúng field `level` này để quyết định yêu cầu `Warning_Ack`.

### `backend/app/db.py` (sửa) — di trú `risk_json`

Thêm vào `MIGRATIONS`:
```python
MIGRATIONS = [
    ("orders", "trip_id", "TEXT"),
    ("order_items", "when_at", "TEXT"),
    ("orders", "risk_json", "TEXT"),  # mới — NULL cho đơn cũ, giữ nguyên toàn bộ dữ liệu khác
]
```
Cơ chế `ALTER TABLE ... ADD COLUMN` hiện có đã đáp ứng yêu cầu 8.1/8.2 không cần thay đổi logic migrate, chỉ thêm một dòng.

### `backend/app/main.py` (sửa) — `Confirm_Endpoint`

```python
class ConfirmRequest(BaseModel):
    acknowledged_risk: bool = False

@app.post("/orders/{order_id}/confirm")
def confirm_order(order_id: str, req: ConfirmRequest, user: str = Depends(current_user)) -> dict:
    try:
        return orders.confirm(state.db, user, order_id, req.acknowledged_risk)
    except orders.RiskAckRequiredError as exc:
        raise HTTPException(status_code=409, detail={"code": "risk_ack_required", "message": exc.message}) from exc
    except orders.OrderError as exc:
        ...  # như hiện tại
```

`orders.confirm` đọc `level` từ `risk_json` đã lưu trong DB (không phải tham số client), so với hằng số thứ tự mức (`low < medium < high < critical`); nếu `level >= "high"` và `acknowledged_risk is not True` → raise `RiskAckRequiredError` **trước** khi chạm tới `BEGIN IMMEDIATE`/kiểm tra tồn kho, giữ nguyên trạng thái đơn.

### Frontend

- `frontend/src/types.ts`: thêm `source: "rule" | "ai" | "price"` (bắt buộc) và `ai_note?: string` vào union `risk_report` của `UiBlock`; `OrderItem`/`Order` không đổi, thêm interface `SafetyCheck` khớp Safety_Check ở trên, dùng trong `Order.safety_check?: SafetyCheck | null`.
- `contracts/schemas/ui_block.json`: thêm `source` (enum rule/ai/price, required) và `ai_note` (string, optional) vào object `risk_report`; thêm thuộc tính tùy chọn `evidence`-cấp-giá (`price_detail`) cho signal khi `source=price`.
- `frontend/src/Blocks.tsx` (`RiskReport`): hiển thị huy hiệu "Luật"/"AI"/"Giá" cạnh mỗi signal theo `source`; hiển thị `ai_note` kèm nhãn "Nhận định bổ sung của AI" khi có; câu "không phải kết luận" giữ nguyên dòng đã có.
- `frontend/src/quickReplies.ts`: sửa nhánh `case "risk_report"` để dùng bảng quyết định theo `level` (xem Property 10 ở dưới) thay vì so sánh `low || medium`.
- `frontend/src/OrderPage.tsx`: thêm khung "Kiểm tra an toàn trước khi thanh toán" đọc `order.safety_check`; khi `level >= "high"` và `status === "draft"`, thêm checkbox "Tôi đã đọc cảnh báo" (độc lập với checkbox "đã xem lại sản phẩm" hiện có) và disable nút xác nhận cho tới khi cả hai được tích; gửi `acknowledged_risk` trong body của `confirmOrder`.
- `frontend/src/api.ts`: `confirmOrder(id, acknowledgedRisk: boolean)` gửi `POST .../confirm` với body `{acknowledged_risk}`.

## Data Models

```mermaid
erDiagram
    orders {
        TEXT id PK
        TEXT username
        TEXT status
        INTEGER total_vnd
        TEXT created_at
        TEXT confirmed_at
        TEXT trip_id
        TEXT risk_json "mới - JSON Safety_Check hoặc NULL"
    }
    order_items {
        TEXT order_id FK
        TEXT ref_id
        TEXT kind
        TEXT title
        INTEGER quantity
        INTEGER unit_price_vnd
    }
    orders ||--o{ order_items : "gồm"
```

**Risk_Report** (trả về từ `check_scam`, đóng gói trong `risk_block`):
```json
{
  "score": 72, "level": "high", "headline": "Nhiều dấu hiệu rủi ro",
  "signals": [
    {"label": "Yêu cầu chuyển khoản ngoài kênh có bảo vệ", "severity": "high", "evidence": "chuyển khoản trước", "source": "rule"},
    {"label": "Giọng điệu ép buộc bất thường", "severity": "medium", "evidence": "...", "source": "ai"}
  ],
  "urls": [...], "advice": [...],
  "ai_note": "Câu nhận định bổ sung của AI, tối đa 300 ký tự",
  "disclaimer": "Đây là phân tích dấu hiệu..., không phải kết luận ai đó lừa đảo."
}
```

**Safety_Check** (lưu trong `orders.risk_json`):
```json
{
  "risk_report": { ... Risk_Report hoặc null ... },
  "price_signals": [
    {"label": "Giá thấp hơn mức thường gặp của nhóm cùng loại", "severity": "medium", "source": "price",
     "price_detail": {"unit_price_vnd": 150000, "median_vnd": 400000, "percent": 37.5, "peer_count": 8}}
  ],
  "level": "medium",
  "error": null
}
```

**Scam_Cache entry** (một dòng JSON trong `data/scam_cache.jsonl`):
```json
{"key": "sha256...", "signals": [{"label": "...", "evidence": "...", "severity": "medium"}], "note": "...", "saved_at": "2026-..."}
```

## Correctness Properties

*Một property là đặc tính hay hành vi phải đúng trong mọi lần thực thi hợp lệ của hệ thống — một khẳng định hình thức về việc hệ thống phải làm gì. Property là cầu nối giữa đặc tả cho con người đọc và các bảo đảm đúng đắn kiểm chứng được bằng máy.*

**Phản tư rút gọn**: Nhiều mục trong prework trùng lặp hoặc được một property tổng quát hơn bao trùm. Cụ thể:
- 3.4/3.5/3.6 (lọc evidence-không-substring, severity sai, giới hạn số lượng/độ dài) gộp thành **Property 3** (một property lọc duy nhất, kiểm đồng thời cả 3 điều kiện bất biến đầu ra).
- 3.7, 5.2 (gắn source đúng) và 3.10 (loại AI trùng evidence với Rule) gộp thành **Property 4**.
- 3.8 và 3.9 (chặn critical khi không có rule, high khi chỉ có AI) là hai mặt của cùng một bất biến thứ tự mức, gộp thành **Property 5**.
- 7.2, 7.4, 7.5, 7.6, 7.3, 7.7 (toàn bộ logic ngưỡng giá + nội dung label cố định) gộp thành **Property 8** duy nhất dùng mô hình tham chiếu (reference model) so với cài đặt.
- 9.6, 9.7, 9.9, 10.3 (bảng quyết định của Confirm_Endpoint theo risk_level/ack, và việc client không thể tự hạ risk_level) gộp thành **Property 13**.
- 6.4 và 6.5 (quick reply theo risk_level) gộp thành **Property 14**.
- 4.1–4.4 (khóa cache, cache hit, ghi cache, đổi phiên bản prompt) gộp thành **Property 6** (round-trip cache) + **Property 7** (đổi phiên bản làm miss).
- 1.1–1.5 (các luật Seller_Text riêng lẻ) không viết thành property riêng cho từng luật (các luật cụ thể được chốt bằng case cụ thể trong `Scam_Dev_Set2`/`Scam_Heldout_Set2`, là ví dụ, không phải property); phần chung của mọi luật được giữ lại ở **Property 1** (evidence luôn là substring, bất biến bắt buộc cho toàn bộ `TEXT_RULES`) và **Property 2** (fold tiếng Việt không đổi kết quả khớp).

### Property 1: Evidence của Rule_Signal luôn là chuỗi con của văn bản gốc

Với mọi Seller_Text và mọi Rule_Signal mà `scamcheck.check(text)` sinh ra, giá trị `evidence` của Rule_Signal đó là một chuỗi con liên tiếp của `text` (không qua chuẩn hoá, khớp y nguyên theo vị trí ký tự gốc).

**Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5, 13.6**

### Property 2: Gấp bỏ dấu tiếng Việt không đổi luật nào được khớp

Với mọi văn bản có dấu khớp được một mã luật (`code`) của `TEXT_RULES`, phiên bản bỏ dấu + hạ chữ (`fold()`) của cùng văn bản đó vẫn khớp đúng mã luật đó khi đưa qua `fold()` lần nữa trong `check()` (vì `check()` luôn fold trước khi so khớp) — nói cách khác, tập các mã luật khớp được của `check(text)` và `check(upper_or_accented_variant_cùng_nghĩa(text))` là như nhau khi chỉ khác nhau về dấu/hoa-thường.

**Validates: Requirements 1.6**

### Property 3: Lọc AI_Signal giữ đúng bất biến đầu ra

Với mọi danh sách tín hiệu thô (có thể chứa `evidence` tuỳ ý, `severity` tuỳ ý, số lượng và độ dài tuỳ ý) mà `LLM_Scorer` nhận được từ phản hồi LLM, sau khi lọc, danh sách `AiSignal` kết quả luôn thoả đồng thời: (a) mọi `evidence` còn lại là chuỗi con của Seller_Text sau chuẩn hoá khoảng trắng/hoa-thường; (b) mọi `severity` còn lại ∈ {low, medium, high}; (c) độ dài tối đa 5 phần tử, `label` ≤ 120 ký tự, `evidence` ≤ 200 ký tự, và câu nhận định ≤ 300 ký tự.

**Validates: Requirements 3.4, 3.5, 3.6, 13.2**

### Property 4: Gắn nguồn đúng và không cộng điểm trùng bằng chứng

Với mọi tổ hợp Rule_Signal, AI_Signal (đã lọc) và Price_Signal đưa vào `Risk_Merger.merge()`, Signal kết quả luôn có `source` khớp đúng nguồn gốc (`rule`/`ai`/`price`); và với mọi cặp Rule_Signal và AI_Signal có `evidence` giống nhau sau chuẩn hoá, Risk_Report cuối cùng chỉ còn đúng Rule_Signal, không còn AI_Signal đó.

**Validates: Requirements 3.7, 3.10, 5.2**

### Property 5: Giới hạn mức rủi ro theo nguồn tín hiệu

Với mọi tập Signal đưa vào `Risk_Merger.merge()`: nếu tập không có Rule_Signal nào (có hoặc không AI_Signal/Price_Signal), `level` của Risk_Report không bao giờ là `critical`, và nếu tập chỉ có AI_Signal (không Rule_Signal, không Price_Signal), `level` không bao giờ vượt quá `high`.

**Validates: Requirements 3.8, 3.9, 13.3**

### Property 6: Cache round-trip

Với mọi Seller_Text và `prompt_version` cố định, nếu một kết quả đã được `ScamCache.put(cache_key(text, prompt_version), result)`, thì gọi `LLM_Scorer.score(...)` ngay sau đó với cùng `text` (hoặc một biến thể chỉ khác khoảng trắng/hoa-thường) và cùng `prompt_version` trả về đúng `result` đã lưu mà không phát sinh lệnh gọi `LLM_Client` mới.

**Validates: Requirements 4.1, 4.2, 4.3, 13.5**

### Property 7: Đổi phiên bản prompt làm cache miss

Với mọi khoá cache đã lưu ở `prompt_version` A, tính `cache_key` cho cùng văn bản với `prompt_version` B ≠ A luôn sinh ra một khoá khác A, nên `ScamCache.get()` với khoá đó luôn trả `None` (cache miss), buộc gọi lại `LLM_Client`.

**Validates: Requirements 4.4, 13.5**

### Property 8: Price_Signal chỉ sinh đúng theo ngưỡng và luôn kèm đủ dữ liệu

Với mọi `Peer_Group` (danh sách giá, không gồm mục đang xét) và đơn giá của mục đang xét: Price_Checker không sinh Price_Signal khi `len(peer_group) < price_peer_min_samples` hoặc khi `đơn_giá >= price_anomaly_medium_ratio * median(peer_group)`; ngược lại, nó sinh đúng một Price_Signal với `severity = "high"` khi `đơn_giá < price_anomaly_high_ratio * median(peer_group)` và `"medium"` khi không, với `label` cố định "Giá thấp hơn mức thường gặp của nhóm cùng loại" (không chứa từ "lừa đảo"), và `price_detail` chứa đúng `unit_price_vnd`, `median_vnd`, `percent`, `peer_count` khớp với dữ liệu đầu vào.

**Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 13.7**

### Property 9: Price_Checker không crash trên dữ liệu danh mục hợp lệ

Với mọi mục trong danh mục do `seed.py` sinh (events, transport, lodging, tours với giá và các trường bắt buộc hợp lệ), gọi `check_price()` luôn hoàn tất và trả về `None` hoặc một `Signal` hợp lệ, không ném ngoại lệ.

**Validates: Requirements 7.8**

### Property 10: Di trú `risk_json` bảo toàn dữ liệu cũ

Với mọi tập dòng `orders`/`order_items` hợp lệ đã tồn tại trong một CSDL được tạo trước khi có cột `risk_json` (schema cũ), mở CSDL đó bằng `Database` phiên bản mới luôn thêm đúng một cột `risk_json` kiểu TEXT, đặt giá trị `NULL` cho mọi dòng đã có từ trước, và mọi giá trị ở các cột khác của mọi dòng (id, username, status, total_vnd, created_at, confirmed_at, trip_id và toàn bộ `order_items`) giữ nguyên không đổi.

**Validates: Requirements 8.1, 8.2**

### Property 11: Safety_Check luôn được tạo đúng theo việc có hay không `seller_text`

Với mọi danh sách `items` hợp lệ cho `create_draft`: nếu gọi kèm `seller_text` không rỗng, `risk_json` của đơn tạo ra luôn chứa một `risk_report` không null (kết quả của Scam_Checker trên `seller_text`, cắt về tối đa 4000 ký tự nếu dài hơn) và `price_signals` cho từng mục; nếu gọi không có `seller_text` (hoặc rỗng), `risk_json.risk_report` luôn là `null` và `price_signals` vẫn được tính đầy đủ cho từng mục. Trong cả hai trường hợp, đọc lại đơn bằng `get_order`/`list_orders` ngay sau khi tạo trả về đúng `risk_json` đã lưu.

**Validates: Requirements 8.3, 8.4, 8.5, 8.6**

### Property 12: Tạo đơn không thất bại dù tính Safety_Check lỗi

Với mọi lỗi giả lập xảy ra trong quá trình tính `risk_report`/`price_signals` (ví dụ ngoại lệ ngẫu nhiên từ Scam_Checker hoặc Price_Checker), `create_draft` vẫn trả về một `Draft_Order` hợp lệ ở trạng thái `draft`, với `risk_json.error` là một chuỗi mô tả lỗi khác rỗng.

**Validates: Requirements 8.7**

### Property 13: Quyết định của Confirm_Endpoint chỉ phụ thuộc Risk_Level đã lưu và cờ xác nhận

Với mọi tổ hợp `(level đã lưu trong risk_json ∈ {low, medium, high, critical}, acknowledged_risk ∈ {true, false, thiếu})` và mọi giá trị `risk_level`/`acknowledged_risk` mà client cố ý gửi kèm trong thân yêu cầu (có thể khác với giá trị thật trong DB): kết quả của `Confirm_Endpoint` tuân theo đúng bảng quyết định — từ chối với mã 409 và `risk_ack_required` khi và chỉ khi `level` đã lưu ≥ `high` và `acknowledged_risk` đã gửi (theo field `acknowledged_risk` hợp lệ của request, không theo field "risk_level" giả client gửi kèm nếu có) không phải `true`; chấp nhận (tiếp tục kiểm tra giá/tồn kho như trước) trong mọi trường hợp còn lại. Khi bị từ chối, trạng thái đơn trong DB không đổi.

**Validates: Requirements 9.5, 9.6, 9.7, 9.9, 10.3**

### Property 14: Gợi ý trả lời nhanh theo mức rủi ro không bao giờ ngụ ý an toàn ở mức thấp, và luôn có gợi ý an toàn ở mức cao

Với mọi `risk_report` block có `level ∈ {high, critical}`, `quickReplies()` trả về danh sách có ít nhất một gợi ý; với mọi block có `level = "low"`, danh sách trả về không chứa gợi ý nào mang nghĩa khẳng định giao dịch an toàn (không chứa các cụm cố định dùng để nhận diện ý "an toàn/yên tâm chuyển tiền" trong `quickReplies.ts`).

**Validates: Requirements 6.4, 6.5**

### Property 15: Mọi Risk_Report luôn có câu miễn trừ trách nhiệm cố định

Với mọi Seller_Text hợp lệ (không rỗng) đưa vào `check_scam`, Risk_Report trả về luôn chứa trường `disclaimer` bằng đúng chuỗi cố định "Đây là phân tích dấu hiệu bằng luật tự động, không phải kết luận ai đó lừa đảo." (không đổi theo input).

**Validates: Requirements 5.6**

### Property 16: Cùng Seller_Text và cấu hình, kết quả cache-hit là xác định

Với mọi Seller_Text đã có kết quả AI trong cache, gọi `check_scam` hai lần liên tiếp với cùng Seller_Text và cùng cấu hình (Scam_LLM_Flag, Cost_Cap chưa đạt) trả về hai Risk_Report có cùng `level` và cùng tập `signals` (không kể thứ tự).

**Validates: Requirements 5.7**

### Property 17: Scam_Cache không lưu khóa API hay dữ liệu thô ngoài schema cho phép

Với mọi `LlmScoreResult` hợp lệ được `ScamCache.put()` ghi xuống, bản ghi JSON Lines tương ứng trên đĩa chỉ chứa đúng các khoá `{key, signals, note, saved_at}` và các khoá con `{label, evidence, severity}` trong mỗi signal — không có khoá nào khác, đặc biệt không có khoá nào chứa giá trị bằng với `settings.llm_api_key`.

**Validates: Requirements 4.9**

## Error Handling

Theo đúng mẫu lỗi hiện có của hệ thống (`ToolError`/`CatalogError` → thông báo tiếng Việt gửi lại LLM; `OrderError` với `code` → HTTP status trong `main.py`):

- **LLM_Scorer lỗi/timeout**: không ném ra ngoài; `score()` bắt mọi exception từ `ChatClient.stream`/`future.result(timeout=...)`, log bằng `logging.getLogger("momo.scamcheck_llm")`, trả `LlmScoreResult(signals=(), note="", used_cache=False, error=<lý do>)`. `Risk_Merger` coi `ai_result.signals` rỗng như không có AI_Signal nào — không có nhánh lỗi riêng ở tầng merge.
- **JSON phản hồi LLM sai định dạng**: bắt `json.JSONDecodeError` và `KeyError`/`TypeError` khi truy cập `signals`/`note`, cùng nhánh xử lý như trên.
- **Cost_Cap đã đạt khi gọi LLM_Scorer**: kiểm tra `CostGuard.spent()` trước khi gọi `LLM_Client`; nếu đạt, bỏ qua lời gọi (không raise `LimitError` — khác với luồng chat chính, vì `check_scam`/`create_order_draft` không nên chặn hẳn người dùng, chỉ giảm về luật+giá).
- **`create_draft` lỗi khi tính Safety_Check**: bọc toàn bộ đoạn gọi `scamcheck.check` + `check_price` trong `try/except Exception`; lỗi ghi vào `risk_json.error`, đơn vẫn được tạo (yêu cầu 8.7) — đây là ngoại lệ duy nhất trong `orders.py` không được re-raise thành `OrderError`, vì tính Safety_Check không phải điều kiện tạo đơn hợp lệ.
- **`Confirm_Endpoint` thiếu Warning_Ack ở mức cao**: `orders.confirm` raise `RiskAckRequiredError` (subclass mới của `OrderError`-style, không kế thừa `OrderError` để tránh lẫn với các `code` hiện có); `main.py` bắt riêng, trả **409** với body `{"code": "risk_ack_required", "message": ...}`, **trước** khi chạm DB transaction, giữ nguyên trạng thái đơn.
- **`seller_text` dài hơn 4000 ký tự**: cắt về 4000 ký tự trước khi đưa cho `scamcheck.check` (dùng lại `MAX_TEXT` đã có trong `scamcheck.py`), không raise lỗi.
- **Price_Checker gặp `Peer_Group` rỗng hoặc dữ liệu giá bất thường** (ví dụ giá 0): coi như không đủ mẫu hoặc không có tín hiệu, trả `None` — không raise, vì đây là chuyện dữ liệu, không phải lỗi hệ thống.

## Testing Strategy

**Hai lớp kiểm thử bổ sung cho nhau**: unit test cho ví dụ cụ thể/trường hợp biên/tích hợp (tool, LLM giả, API, UI), và property-based test cho các bất biến tổng quát liệt kê ở trên.

**Thư viện PBT**: backend dùng `hypothesis` (đã có trong `requirements-dev.txt`, đã dùng trong `.hypothesis/` cache hiện tại của repo) — tiếp tục dùng, không thêm thư viện mới. Frontend (`quickReplies.ts`, Property 13) hiện chưa có thư viện PBT trong `frontend/package.json`; thêm `fast-check` vào `devDependencies` vì `vitest` đã có sẵn và `fast-check` tích hợp trực tiếp với Vitest/Jest-style test (`import fc from "fast-check"`).

**Cấu hình chạy**: mỗi property test chạy tối thiểu 100 ví dụ (`@given(...)` của Hypothesis dùng `settings(max_examples=100)`; `fast-check` dùng `fc.assert(fc.property(...), { numRuns: 100 })`). Mỗi test gắn comment tag theo định dạng bắt buộc:
`# Feature: safe-purchase-guard, Property N: <tên property>`.

**Vị trí file test:**
- `backend/tests/test_scamcheck_llm.py` — Property 1, 2 (mở rộng `test_scamcheck_lists.py` nếu phù hợp hơn), Property 3 (lọc AI_Signal), dùng `FakeLLMClient` với các script trả JSON hợp lệ/hỏng/signal sai để vừa unit test (3.1, 3.2, 3.3, 3.11, 3.12 — các nhánh xác định/cấu hình) vừa property test (3).
- `backend/tests/test_scamcheck_merge.py` — Property 4, 5, 15.
- `backend/tests/test_scamcheck_cache.py` — Property 6, 7, 17; unit test cho 4.5–4.8 (ghi chi phí, Cost_Cap, cờ tắt, vị trí file ngoài git — test đường dẫn/`.gitignore` giống cách `test_submission_zip.py` đã kiểm tra loại trừ file).
- `backend/tests/test_catalog_price.py` — Property 8, 9.
- `backend/tests/test_db_migration.py` (hoặc mở rộng file test `db.py` nếu đã có) — Property 10, dựng CSDL tạm bằng schema cũ (thủ công `CREATE TABLE` không có cột `risk_json`) rồi mở bằng `Database` mới, sinh dữ liệu ngẫu nhiên bằng Hypothesis trước khi di trú.
- `backend/tests/test_orders_safety.py` — Property 11, 12; unit test cho 8.9 (nội dung system prompt), 8.10 (không tool nào gọi confirm — kiểm `TOOLS_BY_NAME` không chứa hàm tham chiếu `orders.confirm`).
- `backend/tests/test_api.py` (mở rộng) — Property 13 (property test cho các tổ hợp `level`/`acknowledged_risk`/giá trị giả mạo client gửi), cộng unit test ví dụ 409 cụ thể.
- `backend/tests/test_contracts.py` (mở rộng) — ví dụ mới cho `risk_report` có `source`/`ai_note`/`price` trong `contracts/examples/ui_block.json`.
- `backend/tests/test_tools.py` (mở rộng) — unit test không hồi quy: liệt kê rõ tên 16 tool không đổi (yêu cầu 5.8, đã sửa số liệu ở phần "Vấn đề cần làm rõ"), xác nhận `check_scam`/`create_order_draft` là 2 tool duy nhất có hành vi mới.
- `frontend/src/quickReplies.test.ts` (mới, cạnh `logic.test.ts` hiện có) — Property 14 bằng `fast-check`.
- `backend/tests/test_e2e_ui.py` (mở rộng, Chromium/Playwright) — ví dụ UI: khung an toàn ở `OrderPage`, checkbox vô hiệu nút ở mức `high`, huy hiệu nguồn trong `RiskReport` (yêu cầu 9.4, 13.12) — không PBT, vì đây là test giao diện.
- `eval/` — mở rộng `run_scam_eval.py` để nhận `Scam_Dev_Set2`/`Scam_Heldout_Set2` và 3 cấu hình (luật/LLM/gộp) theo yêu cầu 12; đây là công cụ đo, không phải unit/property test, tiếp tục không gọi mạng khi không có `--llm` (yêu cầu 12.6, kiểm bằng `test_eval.py`/`test_scam_eval` mở rộng kiểu hiện có).

**Không hồi quy**: toàn bộ test hiện có (`test_tools.py`, `test_agent.py`, `test_api.py`, `test_rule_check.py`, `test_contracts.py`, `test_submission_zip.py`, `eval/run_eval.py` trên `cases.jsonl`/`Agent_Heldout`/`cases_phase2.jsonl`) phải tiếp tục chạy đạt sau khi thêm các thay đổi trên, vì các module sửa (`orders.py`, `tools.py`, `main.py`, `db.py`) đều mở rộng tham số có giá trị mặc định tương thích ngược (`seller_text=None`, `acknowledged_risk` mặc định `False` chỉ ảnh hưởng khi `level>=high`).
