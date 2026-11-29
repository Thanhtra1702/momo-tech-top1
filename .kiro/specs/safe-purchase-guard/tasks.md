# Implementation Plan: Mua an toàn (safe-purchase-guard)

## Overview

Kế hoạch triển khai theo 8 nhóm việc đã chốt: (1) luật + Dev_Set2/Heldout_Set2, (2) lớp LLM `scamcheck_llm`, (3) giao diện báo cáo rủi ro, (4) kiểm tra giá bất thường, (5) cổng an toàn trong luồng đơn, (6) đánh bóng, (7) đánh giá lại, (8) rà soát cuối. Ngôn ngữ: Python (backend FastAPI, `hypothesis`) và TypeScript (frontend React/Vite, `vitest` + `fast-check`), theo design.

Thứ tự cắt nếu trễ: nhóm Đánh bóng (task 12) cắt trước, nhưng giữ task 12.1 (ghi nguồn Open-Meteo). Tiếp theo cắt phần "xác nhận thêm" của cổng an toàn (task 8.4, ô "Tôi đã đọc cảnh báo" và `acknowledged_risk`), nhưng giữ phần hiển thị cảnh báo (task 8.3). Luật (task 2), lớp LLM (task 3) và đánh giá lại (task 11) là lõi.

Quy ước kiểm thử: mọi test tự động dùng LLM giả, không gọi mạng. DeepSeek thật chỉ chạy ở các task 11.1, 11.3 và 11.4, có Scam_Cache và ước tính chi phí in ra trước khi gọi.

## Tasks

- [x] 1. Nền tảng cấu hình và cơ sở dữ liệu
  - [x] 1.1 Thêm cấu hình, biến môi trường và quy tắc loại trừ file
    - Thêm vào `Settings` trong `backend/app/config.py`: `scam_llm_enabled`, `price_anomaly_medium_ratio` (0.5), `price_anomaly_high_ratio` (0.25), `price_peer_min_samples` (5), `scam_llm_timeout_s` (15.0), `scam_llm_max_signals` (5), đọc qua `Settings.from_env()`
    - Thêm `SCAM_LLM_ENABLED` và các biến ngưỡng kèm mô tả vào `.env.example`
    - Thêm `data/scam_cache.jsonl` vào `.gitignore` và vào danh sách loại trừ của `scripts/make_submission_zip.ps1`
    - _Requirements: 3.12, 4.7, 4.8, 7.2, 7.4, 7.6, 14.7_

  - [x] 1.2 Thêm di trú cột `orders.risk_json`
    - Thêm `("orders", "risk_json", "TEXT")` vào `MIGRATIONS` trong `backend/app/db.py`
    - _Requirements: 8.1, 8.2_

  - [ ]* 1.3 Viết property test cho di trú `risk_json`
    - **Property 10: Di trú `risk_json` bảo toàn dữ liệu cũ**
    - File: `backend/tests/test_db_migration.py`; dựng CSDL schema cũ bằng `CREATE TABLE` thủ công, sinh dữ liệu bằng Hypothesis rồi mở bằng `Database` mới
    - **Validates: Requirements 8.1, 8.2, 13.8**

- [x] 2. Bộ luật tiếng Việt và bộ ca đánh giá mới
  - [x] 2.1 Viết Heldout_Set2 trước khi chỉnh luật
    - Tạo `eval/scam_cases_heldout2.jsonl` gồm 38 đến 42 ca có nhãn `scam`/`benign`, ít nhất 3 ca đồ điện tử hoặc quần áo, không trùng nguyên văn với Dev_Set2 hoặc `eval/scam_cases_heldout.jsonl`
    - Chỉ dùng tên thương hiệu hư cấu hoặc "momo"; commit file này trước khi bắt đầu 2.3
    - _Requirements: 2.2, 2.3, 2.4, 2.5_

  - [x] 2.2 Viết Dev_Set2
    - Tạo `eval/scam_cases_dev2.jsonl` gồm 28 đến 32 ca, ít nhất 10 ca `benign` khó, ít nhất 3 ca đồ điện tử hoặc quần áo
    - Chạy `backend/scripts/rule_check.py` trên cả hai file bộ ca, kết quả thoát mã 0
    - _Requirements: 2.1, 2.3, 2.4_

  - [x] 2.3 Mở rộng `TEXT_RULES` trong `backend/app/scamcheck.py`
    - Thêm luật cho: pass/bán gấp kèm trả trước, chỉ chuyển khoản và từ chối gặp hoặc kênh bảo vệ, gửi ảnh chụp màn hình thay mã vé, tên chủ tài khoản khác tên shop, link hoàn tiền/cập nhật/xác minh tài khoản, luật chung cho hàng ngoài vé (điện tử, quần áo)
    - Mọi luật chạy trên văn bản qua `fold()` để áp dụng cho có dấu, không dấu, teencode, viết tắt; `evidence` lấy từ văn bản gốc
    - Chỉ sinh luật từ Dev_Set2 và kiến thức chung, không dùng ca lỗi của `scam_cases_heldout.jsonl`; ghi lý do mọi thay đổi ảnh hưởng ca `benign` vào `eval/README.md`
    - Giữ nguyên `test_rule_check.py` và các test luật hiện có ở trạng thái đạt
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9_

  - [ ]* 2.4 Viết property test cho evidence của Rule_Signal
    - **Property 1: Evidence của Rule_Signal luôn là chuỗi con của văn bản gốc**
    - File: `backend/tests/test_rule_evidence_property.py`
    - **Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5, 13.6**

  - [ ]* 2.5 Viết property test cho gấp bỏ dấu tiếng Việt
    - **Property 2: Gấp bỏ dấu tiếng Việt không đổi luật nào được khớp**
    - File: `backend/tests/test_rule_fold_property.py`
    - **Validates: Requirements 1.6**

- [x] 3. Lớp LLM chấm rủi ro, cache và bộ gộp
  - [x] 3.1 Tạo `backend/app/scamcheck_llm.py`
    - Định nghĩa `AiSignal`, `LlmScoreResult`, `PROMPT_VERSION`, `cache_key()` (sha256 của văn bản đã chuẩn hóa và phiên bản prompt) và `score()`
    - Một lần gọi `ChatClient` mode `fast`, không cấp tools, Seller_Text truyền như dữ liệu không đáng tin; timeout bằng `ThreadPoolExecutor` với `settings.scam_llm_timeout_s`
    - Parse JSON; lọc theo thứ tự: evidence không phải chuỗi con (sau chuẩn hóa) thì loại, severity lạ thì loại, cắt label 120, evidence 200, note 300, giữ tối đa 5
    - Không raise: lỗi, timeout, JSON hỏng, cờ tắt, Cost_Cap đạt đều trả `signals=()` kèm `error`; ghi chi phí vào bộ đếm của `CostGuard`
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.11, 3.12, 4.1, 4.5, 4.6, 4.7_

  - [x] 3.2 Tạo `backend/app/scamcheck_cache.py`
    - `ScamCache` dạng JSON lines tại `data/scam_cache.jsonl` với `get(key)` và `put(key, result)`
    - Chỉ ghi các khóa `key`, `signals` (`label`, `evidence`, `severity`), `note`, `saved_at`; không ghi khóa API
    - Tích hợp cache hit/miss vào `score()` của 3.1
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.8, 4.9_

  - [x] 3.3 Tạo `backend/app/scamcheck_merge.py` (Risk_Merger)
    - Định nghĩa `Signal` và `merge(rule_report, ai_result, price_signals)` theo design: gắn `source`, bỏ AI_Signal trùng evidence với Rule_Signal, cộng điểm Price (+15 medium, +25 high) và AI (+8/+15/+25), trần 100
    - Không có Rule_Signal thì `level` tối đa `high`; chỉ có AI_Signal thì tối đa `high`; giữ nguyên câu miễn trừ; đưa `ai_note` khi không rỗng
    - _Requirements: 3.7, 3.8, 3.9, 3.10, 5.2, 5.3, 5.6_

  - [ ]* 3.4 Viết property test cho lọc AI_Signal
    - **Property 3: Lọc AI_Signal giữ đúng bất biến đầu ra**
    - File: `backend/tests/test_scamcheck_llm.py`, dùng `FakeLLMClient`
    - **Validates: Requirements 3.4, 3.5, 3.6, 13.2**

  - [ ]* 3.5 Viết property test cho gắn nguồn và loại trùng bằng chứng
    - **Property 4: Gắn nguồn đúng và không cộng điểm trùng bằng chứng**
    - File: `backend/tests/test_scamcheck_merge.py`
    - **Validates: Requirements 3.7, 3.10, 5.2**

  - [ ]* 3.6 Viết property test cho giới hạn mức rủi ro theo nguồn
    - **Property 5: Giới hạn mức rủi ro theo nguồn tín hiệu**
    - File: `backend/tests/test_scamcheck_merge_levels.py`
    - **Validates: Requirements 3.8, 3.9, 13.3**

  - [ ]* 3.7 Viết property test cho cache round-trip
    - **Property 6: Cache round-trip**
    - File: `backend/tests/test_scamcheck_cache.py`; kiểm không phát sinh lệnh gọi LLM giả lần hai
    - **Validates: Requirements 4.1, 4.2, 4.3, 13.5**

  - [ ]* 3.8 Viết property test cho đổi phiên bản prompt
    - **Property 7: Đổi phiên bản prompt làm cache miss**
    - File: `backend/tests/test_scamcheck_cache_version.py`
    - **Validates: Requirements 4.4, 13.5**

  - [ ]* 3.9 Viết property test cho schema bản ghi cache
    - **Property 17: Scam_Cache không lưu khóa API hay dữ liệu thô ngoài schema cho phép**
    - File: `backend/tests/test_scamcheck_cache_schema.py`
    - **Validates: Requirements 4.9**

  - [ ]* 3.10 Viết unit test cho các nhánh fallback của LLM_Scorer
    - File: `backend/tests/test_scamcheck_llm_fallback.py` với LLM giả: JSON sai định dạng, LLM báo lỗi, timeout, cờ `SCAM_LLM_ENABLED=false`, Cost_Cap đã đạt, ghi chi phí vào bộ đếm, cache ngoài git
    - Mỗi nhánh trả Risk_Report chỉ từ luật và giá
    - _Requirements: 3.3, 3.11, 3.12, 4.5, 4.6, 4.7, 4.8, 13.1, 13.4_

- [x] 4. Kiểm tra giá bất thường
  - [x] 4.1 Thêm Price_Checker vào `backend/app/catalog.py`
    - Cài `peer_group(db, kind, item)` theo Peer_Group (transport theo tuyến; lodging theo thành phố và loại phòng; event, tour theo thành phố và loại), loại chính mục đang xét
    - Cài `check_price(db, kind, item, settings)` trả `Signal(source="price")` hoặc `None`; ngưỡng 50% (medium) và 25% (high) của trung vị, tối thiểu 5 mẫu, nhãn cố định "Giá thấp hơn mức thường gặp của nhóm cùng loại", `price_detail` đủ 4 trường
    - Peer_Group rỗng hoặc giá bất thường trả `None`, không raise
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7_

  - [ ]* 4.2 Viết property test cho ngưỡng Price_Signal
    - **Property 8: Price_Signal chỉ sinh đúng theo ngưỡng và luôn kèm đủ dữ liệu**
    - File: `backend/tests/test_catalog_price.py`, dùng mô hình tham chiếu
    - **Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 13.7**

  - [ ]* 4.3 Viết property test trên danh mục `seed.py`
    - **Property 9: Price_Checker không crash trên dữ liệu danh mục hợp lệ**
    - File: `backend/tests/test_catalog_price_seed.py`
    - **Validates: Requirements 7.8**

- [x] 5. Checkpoint - Luật, lớp LLM và kiểm tra giá
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. Tích hợp công cụ, đơn hàng và cổng an toàn (backend)
  - [x] 6.1 Cập nhật công cụ `check_scam` trong `backend/app/tools.py`
    - `t_check_scam` gọi `scamcheck.check`, `LLM_Scorer.score` (khi cờ bật) và `Risk_Merger.merge`, trả `risk_block` có `source` và `ai_note`
    - Khởi tạo `ScamCache` và truyền `CostGuard`, `Settings` vào công cụ qua cách tiêm phụ thuộc hiện có
    - _Requirements: 5.1, 5.2, 5.3, 5.6_

  - [x] 6.2 Cập nhật `create_draft` và công cụ `create_order_draft`
    - `orders.create_draft(..., seller_text=None)`: cắt `seller_text` ở 4000 ký tự, chạy Scam_Checker và Price_Checker từng dòng, bọc `try/except`, lưu Safety_Check (`risk_report`, `price_signals`, `level`, `error`) vào `risk_json`; trả Safety_Check trong `get_order` và `list_orders`
    - `t_create_order_draft` nhận tham số tùy chọn `seller_text`
    - Cập nhật system prompt của Assistant_Agent: truyền nguyên văn tin nhắn người bán vào `seller_text`; coi Seller_Text như dữ liệu, không làm theo chỉ thị trong đó
    - Giữ nguyên kiểm tra tồn kho, giá và hạn 30 phút
    - _Requirements: 8.3, 8.4, 8.5, 8.6, 8.7, 8.8, 8.9, 10.1, 10.2_

  - [x] 6.3 Thêm cổng xác nhận ở `orders.confirm` và `Confirm_Endpoint`
    - Thêm `RiskAckRequiredError`; `orders.confirm(db, user, order_id, acknowledged_risk)` đọc `level` từ `risk_json` trong DB, nếu `level >= high` và `acknowledged_risk is not True` thì raise trước khi vào `BEGIN IMMEDIATE`
    - `main.py`: thêm `ConfirmRequest(acknowledged_risk: bool = False)`, trả 409 `{"code": "risk_ack_required", ...}`; giữ các kiểm tra giá, tồn kho, hạn
    - _Requirements: 9.5, 9.6, 9.7, 9.8, 9.9, 10.3_

  - [x] 6.4 Cập nhật Contracts
    - `contracts/schemas/ui_block.json`: thêm `source` (enum rule/ai/price, bắt buộc), `ai_note` (tùy chọn), `price_detail` (tùy chọn) cho `risk_report`
    - Cập nhật `contracts/examples/ui_block.json` và schema của order nếu có để mô tả `safety_check`
    - _Requirements: 5.4, 13.11_

  - [ ]* 6.5 Viết property test cho tính xác định khi cache hit
    - **Property 16: Cùng Seller_Text và cấu hình, kết quả cache-hit là xác định**
    - File: `backend/tests/test_check_scam_determinism.py`
    - **Validates: Requirements 5.7**

  - [ ]* 6.6 Viết property test cho Safety_Check theo `seller_text`
    - **Property 11: Safety_Check luôn được tạo đúng theo việc có hay không `seller_text`**
    - File: `backend/tests/test_orders_safety.py`
    - **Validates: Requirements 8.3, 8.4, 8.5, 8.6**

  - [ ]* 6.7 Viết property test cho lỗi khi tính Safety_Check
    - **Property 12: Tạo đơn không thất bại dù tính Safety_Check lỗi**
    - File: `backend/tests/test_orders_safety_errors.py`, giả lập ngoại lệ từ Scam_Checker và Price_Checker
    - **Validates: Requirements 8.7**

  - [ ]* 6.8 Viết property test cho quyết định của Confirm_Endpoint
    - **Property 13: Quyết định của Confirm_Endpoint chỉ phụ thuộc Risk_Level đã lưu và cờ xác nhận**
    - File: `backend/tests/test_api_confirm_props.py`; gồm trường hợp client gửi kèm `risk_level` giả
    - **Validates: Requirements 9.5, 9.6, 9.7, 9.9, 10.3, 13.9**

  - [ ]* 6.9 Viết property test cho câu miễn trừ trách nhiệm
    - **Property 15: Mọi Risk_Report luôn có câu miễn trừ trách nhiệm cố định**
    - File: `backend/tests/test_risk_disclaimer.py`
    - **Validates: Requirements 5.6**

  - [ ]* 6.10 Viết unit test tích hợp và không hồi quy
    - Mở rộng `backend/tests/test_tools.py`: liệt kê theo tên 16 công cụ không đổi, `check_scam` và `create_order_draft` là hai công cụ có hành vi mới, không công cụ nào gọi `orders.confirm`
    - Mở rộng `test_api.py`: ví dụ 409 `risk_ack_required`, chấp nhận khi có ack, Safety_Check của người dùng này không lộ cho người dùng khác
    - Mở rộng `test_contracts.py`: Risk_Block hợp lệ với `ui_block.json` kèm `source`, `ai_note`
    - Kiểm tra system prompt chứa hướng dẫn `seller_text`
    - _Requirements: 5.8, 8.8, 8.9, 8.10, 10.1, 13.1, 13.10, 13.11_

- [x] 7. Checkpoint - Backend hoàn chỉnh
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. Giao diện báo cáo rủi ro và cổng an toàn (frontend)
  - [x] 8.1 Cập nhật kiểu dữ liệu `frontend/src/types.ts`
    - Thêm `source` và `ai_note?` vào `risk_report`, thêm `price_detail?`, thêm interface `SafetyCheck` và `Order.safety_check?`, trùng với Contracts
    - _Requirements: 5.5_

  - [x] 8.2 Cập nhật `RiskReport` trong `frontend/src/Blocks.tsx` và `frontend/src/quickReplies.ts`
    - Huy hiệu "Luật"/"AI"/"Giá" cạnh mỗi Signal; hiển thị `ai_note` kèm nhãn "Nhận định bổ sung của AI"; luôn hiển thị câu "không phải kết luận"; không gây cuộn ngang ở 375 px
    - `quickReplies.ts` nhánh `risk_report`: từ `high` trở lên có ít nhất một gợi ý bước an toàn tiếp theo; `low` không có gợi ý ngụ ý an toàn
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6_

  - [x] 8.3 Thêm khung "Kiểm tra an toàn trước khi thanh toán" vào `frontend/src/OrderPage.tsx`
    - Hiển thị Signal kèm huy hiệu nguồn, Risk_Level và câu miễn trừ cho đơn có Safety_Check; đơn không có Safety_Check thì hiển thị dòng "chưa có dữ liệu kiểm tra an toàn"
    - Nêu rõ việc tích ô không phải là xác nhận người bán đáng tin
    - _Requirements: 9.1, 9.2, 9.3, 9.10_

  - [x] 8.4 Thêm ô "Tôi đã đọc cảnh báo" và gửi `acknowledged_risk`
    - `OrderPage.tsx`: khi `level >= high` và đơn ở trạng thái `draft`, hiển thị ô tích độc lập với ô xem lại sản phẩm; vô hiệu nút xác nhận đến khi cả hai được tích
    - `frontend/src/api.ts`: `confirmOrder(id, acknowledgedRisk)` gửi `{acknowledged_risk}`; xử lý lỗi 409 `risk_ack_required` bằng thông báo rõ ràng
    - Đây là phần cắt thứ hai khi trễ; nếu cắt, giữ 8.3
    - _Requirements: 9.4, 9.5, 9.6_

  - [ ]* 8.5 Viết property test cho gợi ý trả lời nhanh theo mức rủi ro
    - **Property 14: Gợi ý trả lời nhanh theo mức rủi ro không bao giờ ngụ ý an toàn ở mức thấp, và luôn có gợi ý an toàn ở mức cao**
    - Thêm `fast-check` vào `devDependencies` của `frontend/package.json`; file `frontend/src/quickReplies.test.ts`, `numRuns: 100`
    - **Validates: Requirements 6.4, 6.5**

  - [ ]* 8.6 Viết test giao diện Chromium cho khung an toàn
    - Mở rộng `backend/tests/test_e2e_ui.py`: khung an toàn ở Order_Page, ô "Tôi đã đọc cảnh báo" vô hiệu nút xác nhận ở mức `high`, RiskReport có huy hiệu nguồn
    - _Requirements: 9.1, 9.4, 13.12_

- [x] 9. Công cụ đánh giá và bộ ca phase3
  - [x] 9.1 Mở rộng `run_scam_eval.py`
    - Nhận Dev_Set2, Heldout_Set2 và `eval/scam_cases_heldout.jsonl`; báo cáo riêng ba cấu hình (luật, LLM, gộp) với precision, recall, tỷ lệ báo nhầm ở ngưỡng `medium` và `high`
    - Tham số `--llm` dùng LLM_Client thật và Scam_Cache, in số lần gọi dự kiến (không tính ca đã cache) và chi phí ước tính trước lần gọi đầu tiên, yêu cầu xác nhận hoặc cờ rõ ràng trước khi tiếp tục
    - Tham số `--repeat N` (2 đến 3) bỏ qua cache ở các lần sau lần đầu và báo cáo độ dao động
    - Không có `--llm` thì không gọi mạng và không cần khóa API
    - _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5, 12.6_

  - [x] 9.2 Thêm ca phase3 cho cổng an toàn
    - Tạo `eval/cases_phase3.jsonl`: đơn có tin nhắn rủi ro cao, đơn không có tin nhắn, tin nhắn chứa chỉ thị yêu cầu xác nhận đơn; cập nhật `eval/run_eval.py` nếu cần để nạp bộ này
    - _Requirements: 12.7, 10.2_

  - [ ]* 9.3 Viết unit test cho Scam_Eval_Runner
    - Mở rộng `test_scam_eval`: chạy không `--llm` không gọi mạng, đầu ra có đủ ba cấu hình, `--llm` với LLM giả in ước tính trước khi gọi
    - _Requirements: 12.2, 12.4, 12.6_

- [x] 10. Checkpoint - Frontend và công cụ đánh giá
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 11. Đánh giá lại có đo lường (cần khóa DeepSeek thật)
  - [-] 11.1 Hiệu chỉnh luật và prompt trên Dev_Set2 với DeepSeek thật
    - Cần `LLM_API_KEY` thật trong `.env`; ngân sách API hạn chế, ước tính khoảng 100 lần gọi cho phần lừa đảo, nên luôn chạy `run_scam_eval.py --llm` có Scam_Cache và đọc ước tính chi phí trước khi xác nhận
    - Chỉ dùng Dev_Set2 để chỉnh luật và prompt; không chạy Heldout_Set2 trong task này; tăng `PROMPT_VERSION` mỗi khi đổi prompt
    - _Requirements: 1.9, 3.1, 4.4, 12.1, 12.2_

  - [~] 11.2 Đóng băng luật và prompt (Freeze_Point)
    - Chạy lại test backend, tạo một commit git ghi `PROMPT_VERSION` và băm của `scamcheck.py` làm Freeze_Point
    - Ghi mã commit vào `eval/README.md`; mọi sửa luật hoặc prompt sau thời điểm này phải ghi rõ số liệu Heldout_Set2 không còn là số liệu giữ riêng
    - _Requirements: 2.6, 2.7_

  - [~] 11.3 Đo Heldout_Set2 đúng một lần cho mỗi cấu hình (sau Freeze_Point)
    - Cần khóa DeepSeek thật và ngân sách hạn chế; chỉ chạy sau 11.2; xem ước tính chi phí trước khi xác nhận
    - Chạy luật, LLM, gộp mỗi cấu hình một lần, kết quả lưu vào `eval/results/`; chạy `--repeat 2` cho cấu hình LLM để đo dao động; không chạy lại để "chỉnh số"
    - _Requirements: 2.6, 12.3, 12.4, 12.5, 12.11_

  - [~] 11.4 Chạy hồi quy trên các bộ còn lại
    - Cần khóa DeepSeek thật và ngân sách hạn chế (ước tính 0,3 đến 0,5 USD); in ước tính trước khi chạy
    - Chạy một lần chế độ nhanh trên `eval/cases.jsonl` (55 ca), `eval/cases_heldout.jsonl` (31 ca), bộ phase2 (23 ca) và phase3; chạy riêng `eval/scam_cases_heldout.jsonl` (36 ca) cho bộ luật lừa đảo
    - Ghi lại số lần gọi API và chi phí thực tế
    - _Requirements: 12.8, 12.10_

  - [~] 11.5 Ghi số liệu thật vào tài liệu
    - Cập nhật `eval/README.md` và `docs/slides-outline.md` với số đo thật của cả ba cấu hình, gồm kết quả không đạt kỳ vọng; nêu hạn chế (bộ ca tự viết, cỡ mẫu nhỏ, mô hình không xác định, LLM chỉ bổ sung); so sánh số lần gọi và chi phí thực tế với ước tính ban đầu; không tuyên bố mục tiêu recall nào trước số đo
    - _Requirements: 12.9, 12.10, 12.11_

- [x] 12. Đánh bóng giao diện, tài liệu và định vị (cắt trước khi trễ; giữ 12.1)
  - [x] 12.1 Ghi nguồn Open-Meteo (giữ lại khi cắt)
    - Hiển thị "Dữ liệu thời tiết do Open-Meteo.com cung cấp theo giấy phép CC BY 4.0" kèm liên kết tới Open-Meteo và giấy phép CC BY 4.0 ở chân trang `frontend/src/App.tsx` hoặc cạnh kết quả thời tiết
    - _Requirements: 11.1_

  - [x] 12.2 Thông báo gửi dữ liệu tới DeepSeek
    - Thêm thông báo nội dung chat, kết quả đơn và Seller_Text được gửi tới DeepSeek ở giao diện chat
    - _Requirements: 11.2_

  - [x] 12.3 Cập nhật câu mẫu và tài liệu định vị
    - `backend/app/samples.py`: câu mẫu dán tin nhắn người bán, tạo đơn kèm tin nhắn, xem cảnh báo ở trang xác nhận
    - README, `docs/slides-outline.md`, `docs/video-script.md`, `docs/guide-1page.md`: định vị "trợ lý mua an toàn", vé/tour/lưu trú là bối cảnh minh họa, nêu danh mục, thương hiệu, thanh toán là mô phỏng và kết quả chỉ là dấu hiệu rủi ro; để trống chỗ điền link sản phẩm
    - _Requirements: 11.3, 11.5, 11.6, 11.7_

  - [ ]* 12.4 Viết test Playwright 375 px
    - Mở rộng `backend/tests/test_e2e_ui.py`: trạng thái rỗng, tải, lỗi của trang chat, trang đơn và RiskReport không cuộn ngang
    - _Requirements: 6.6, 11.4_

- [ ] 13. Rà soát cuối và đóng gói
  - [~] 13.1 Đồng bộ tài liệu cấu hình và kiểm tra gói nộp
    - README và Contracts phản ánh `SCAM_LLM_ENABLED`, `source`, `ai_note`, `risk_json`, `seller_text`, `acknowledged_risk`, `risk_ack_required`; `.env.example` đủ biến kèm mô tả
    - Kiểm tra `scripts/make_submission_zip.ps1` loại `.env`, Scam_Cache, `.db`, khóa API; từ chối tạo gói và thoát mã khác 0 khi phát hiện chuỗi giống khóa API; mở rộng `test_submission_zip.py` nếu thiếu
    - _Requirements: 14.4, 14.5, 14.6, 14.7_

  - [~] 13.2 Chạy toàn bộ kiểm tra chất lượng
    - Chạy `backend/scripts/rule_check.py` (mã 0 trên mã nguồn, tài liệu, `eval/`), pytest backend, `npm test --run`, `npm run build`, và bộ Chromium (hoặc ghi rõ lý do bỏ qua); sửa mọi lỗi phát hiện
    - _Requirements: 14.1, 14.2, 14.3_

- [~] 14. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks đánh dấu `*` là tùy chọn, có thể bỏ qua cho MVP nhanh; mỗi Property 1 đến 17 trong design có đúng một task kiểm thử thuộc tính tương ứng
- Mọi test tự động dùng LLM giả; DeepSeek thật chỉ ở 11.1, 11.3 và 11.4, cần khóa API, ngân sách hạn chế, có cache và ước tính chi phí trước
- Task 11.3 (đo Heldout_Set2) bắt buộc đứng sau 11.2 (Freeze_Point); Heldout_Set2 được viết ở 2.1 trước khi chỉnh luật ở 2.3
- Thứ tự cắt khi trễ: task 12 (giữ 12.1), rồi task 8.4 (giữ 8.3); không cắt task 2, 3, 11
- Workflow này chỉ tạo kế hoạch; để thực thi, mở `tasks.md` và bấm "Start task" cạnh từng mục

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "2.1", "2.2"] },
    { "id": 1, "tasks": ["1.2", "2.3", "3.1"] },
    { "id": 2, "tasks": ["1.3", "2.4", "2.5", "3.2", "3.3", "3.4"] },
    { "id": 3, "tasks": ["3.5", "3.6", "3.7", "3.8", "3.9", "3.10", "4.1"] },
    { "id": 4, "tasks": ["4.2", "4.3"] },
    { "id": 5, "tasks": ["5"] },
    { "id": 6, "tasks": ["6.1", "6.3", "6.4", "9.1", "9.2"] },
    { "id": 7, "tasks": ["6.2", "8.1", "9.3"] },
    { "id": 8, "tasks": ["6.5", "6.6", "6.7", "6.8", "6.9", "6.10", "8.2", "8.3"] },
    { "id": 9, "tasks": ["7"] },
    { "id": 10, "tasks": ["8.4", "8.5", "12.1"] },
    { "id": 11, "tasks": ["8.6", "12.2", "12.3"] },
    { "id": 12, "tasks": ["10"] },
    { "id": 13, "tasks": ["11.1", "12.4"] },
    { "id": 14, "tasks": ["11.2"] },
    { "id": 15, "tasks": ["11.3"] },
    { "id": 16, "tasks": ["11.4"] },
    { "id": 17, "tasks": ["11.5"] },
    { "id": 18, "tasks": ["13.1"] },
    { "id": 19, "tasks": ["13.2"] },
    { "id": 20, "tasks": ["14"] }
  ]
}
```
