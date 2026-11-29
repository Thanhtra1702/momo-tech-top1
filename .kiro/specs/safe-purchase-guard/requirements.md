# Requirements Document

## Introduction

Tính năng "Mua an toàn" (safe-purchase-guard) nâng cấp trợ lý AI đặt vé, du lịch và giải trí của dự án MoMo TechDay 2026 thành trợ lý chặn lừa đảo ngay trước lúc người dùng trả tiền. Phiên bản hiện tại có ba điểm yếu: bộ luật kiểm tra lừa đảo trong `backend/app/scamcheck.py` chỉ đạt recall 56% (mức nguy cơ cao) và 78% (mức cảnh báo) trên bộ giữ riêng cũ, kiểm tra lừa đảo đứng ngoài luồng mua, và phần AI chưa được đo.

Phạm vi gồm tám nhóm việc: (1) mở rộng bộ luật tiếng Việt và tạo bộ ca đánh giá mới, (2) lớp LLM chấm rủi ro bổ sung cho luật, (3) giao diện báo cáo rủi ro, (4) kiểm tra giá bất thường theo danh mục, (5) cổng an toàn trong luồng đơn, (6) đánh bóng và đổi định vị, (7) đánh giá lại có đo lường, (8) rà soát cuối.

Nguyên tắc xuyên suốt:
- Hệ thống chỉ nêu "dấu hiệu rủi ro" kèm bằng chứng, không kết luận ai đó lừa đảo.
- Lớp LLM chỉ bổ sung cho bộ luật, không thay thế.
- Mọi kiểm thử tự động dùng LLM giả, không gọi mạng.
- Hành vi đã kiểm chứng của 18 công cụ hiện có không thay đổi.
- Trợ lý AI không có đường nào hoàn tất thanh toán.
- Dữ liệu và tên thương hiệu là hư cấu, chỉ cho phép tên "momo" theo `rule_check.py`.
- Chạy hoàn toàn trên máy local, chưa deploy.

Thứ tự cắt khi trễ: Requirement 11 (đánh bóng, giữ phần ghi nguồn Open-Meteo) cắt trước, sau đó là yêu cầu "xác nhận thêm" của Requirement 9 (giữ phần hiển thị cảnh báo). Requirement 1, 2, 3 và 12 là lõi.

## Glossary

- **Assistant_Agent**: Vòng lặp agent trong backend gọi LLM và các công cụ, phục vụ hội thoại với người dùng.
- **Scam_Checker**: Module `backend/app/scamcheck.py`, bộ luật xác định phân tích văn bản và đường link, không gọi LLM.
- **Rule_Signal**: Tín hiệu rủi ro do Scam_Checker sinh ra, có `source` bằng `rule`.
- **AI_Signal**: Tín hiệu rủi ro do LLM_Scorer sinh ra, có `source` bằng `ai`.
- **Signal**: Một Rule_Signal, AI_Signal hoặc Price_Signal, gồm `label`, `severity`, `evidence` và `source`.
- **LLM_Scorer**: Module `backend/app/scamcheck_llm.py`, thực hiện một lần gọi LLM_Client ở chế độ nhanh để chấm rủi ro một tin nhắn.
- **LLM_Client**: Lớp `LLMClient` hiện có, bọc SDK `openai` trỏ về DeepSeek, có bản giả cho kiểm thử.
- **Scam_Cache**: Bộ nhớ đệm dạng file lưu kết quả của LLM_Scorer, khóa theo hash của (văn bản, phiên bản prompt).
- **Risk_Merger**: Thành phần gộp Rule_Signal, AI_Signal và Price_Signal thành một báo cáo rủi ro duy nhất.
- **Risk_Level**: Mức rủi ro của báo cáo, một trong `low`, `medium`, `high`, `critical`.
- **Risk_Report**: Kết quả gộp gồm điểm, Risk_Level, danh sách Signal, phân tích link, lời khuyên và câu miễn trừ.
- **Risk_Block**: Khối giao diện `risk_report` gửi qua SSE, được tạo bởi hàm `risk_block`.
- **Cost_Cap**: Trần chi phí LLM theo ngày hiện có của backend.
- **Scam_LLM_Flag**: Biến môi trường `SCAM_LLM_ENABLED` bật hoặc tắt LLM_Scorer.
- **Price_Checker**: Thành phần trong `backend/app/catalog.py` so đơn giá của một mục với giá trung vị của nhóm cùng loại.
- **Price_Signal**: Signal do Price_Checker sinh ra, có `source` bằng `price`.
- **Peer_Group**: Nhóm mục cùng loại dùng để tính giá trung vị: cùng tuyến cho di chuyển, cùng loại phòng và cùng thành phố cho lưu trú, cùng thành phố và cùng loại cho sự kiện và tour.
- **Order_Service**: Module `backend/app/orders.py`, tạo, đọc và xác nhận đơn.
- **Draft_Order**: Đơn ở trạng thái nháp, chưa xác nhận.
- **Seller_Text**: Nguyên văn tin nhắn hoặc link của người bán do người dùng cung cấp.
- **Safety_Check**: Kết quả Risk_Report và Price_Signal được lưu trong cột `risk_json` của đơn.
- **Order_Page**: Trang xác nhận đơn `frontend/src/OrderPage.tsx`.
- **Confirm_Endpoint**: Endpoint `POST /orders/{id}/confirm` do người dùng bấm.
- **Warning_Ack**: Cờ `acknowledged_risk` mà người dùng gửi kèm yêu cầu xác nhận, thể hiện đã đọc cảnh báo.
- **Quick_Reply_Builder**: Hàm thuần trong `frontend/src/quickReplies.ts` sinh gợi ý trả lời nhanh.
- **Dev_Set2**: Bộ ca `eval/scam_cases_dev2.jsonl`, khoảng 30 ca có nhãn, dùng để chỉnh luật và prompt.
- **Heldout_Set2**: Bộ ca `eval/scam_cases_heldout2.jsonl`, khoảng 40 ca có nhãn, đo đúng một lần sau khi đóng băng luật và prompt.
- **Scam_Legacy_Heldout**: Bộ ca cũ `eval/scam_cases_heldout.jsonl` (36 ca) của bộ luật lừa đảo, không được dùng làm nguồn sinh luật.
- **Agent_Heldout**: Bộ ca `eval/cases_heldout.jsonl` (31 ca) dùng đánh giá agent (hội thoại và gọi công cụ), tách biệt với Scam_Legacy_Heldout.
- **Scam_Eval_Runner**: Script `run_scam_eval.py` đo precision, recall và tỷ lệ báo nhầm.
- **Freeze_Point**: Thời điểm luật và prompt được đóng băng, ghi bằng một commit git trước khi chạy Heldout_Set2.
- **Rule_Checker**: Script `backend/scripts/rule_check.py` kiểm tra tên thương hiệu thật.
- **Submission_Packager**: Script `scripts/make_submission_zip.ps1` tạo gói nộp và quét khóa API.
- **Contracts**: Thư mục `contracts/`, gồm `contracts/schemas/ui_block.json` và các schema khác.

## Requirements

### Requirement 1: Mở rộng bộ luật tiếng Việt cho các kiểu lừa khi mua vé

**User Story:** As a người mua vé, I want bộ luật nhận ra thêm các kiểu lừa phổ biến khi mua vé và đặt chỗ, so that tôi được cảnh báo trước khi chuyển tiền.

#### Acceptance Criteria

1. WHEN Seller_Text chứa lời bán vé gấp hoặc pass vé kèm yêu cầu trả tiền trước, THE Scam_Checker SHALL sinh một Rule_Signal có `severity` từ `medium` trở lên và `evidence` là đoạn trích từ Seller_Text.
2. WHEN Seller_Text chỉ chấp nhận chuyển khoản và từ chối gặp trực tiếp hoặc từ chối thanh toán qua kênh có bảo vệ, THE Scam_Checker SHALL sinh một Rule_Signal có `severity` bằng `high`.
3. WHEN Seller_Text đề nghị gửi ảnh chụp màn hình thay cho mã vé, THE Scam_Checker SHALL sinh một Rule_Signal có `evidence` là đoạn trích tương ứng.
4. WHEN Seller_Text nêu tên chủ tài khoản nhận tiền khác với tên shop hoặc tên người bán đã nêu trong cùng Seller_Text, THE Scam_Checker SHALL sinh một Rule_Signal có `severity` bằng `high`.
5. WHEN Seller_Text chứa đường link hoàn tiền, cập nhật thông tin hoặc xác minh tài khoản, THE Scam_Checker SHALL sinh một Rule_Signal có `severity` bằng `high`.
6. THE Scam_Checker SHALL áp dụng cùng một bộ luật cho văn bản có dấu, không dấu, teencode và viết tắt phổ biến.
7. WHEN Seller_Text thuộc nhóm hàng khác ngoài vé và đặt chỗ, gồm đồ điện tử và quần áo, THE Scam_Checker SHALL áp dụng các luật chung về thanh toán ngoài kênh, áp lực thời gian và giá bất thường.
8. THE Scam_Checker SHALL giữ nguyên Risk_Level và danh sách Signal của mọi ca trong Dev_Set2 được gán nhãn "bình thường" khó, trừ khi thay đổi luật được ghi lại kèm lý do trong `eval/README.md`.
9. THE Scam_Checker SHALL sinh luật mới chỉ từ Dev_Set2 và kiến thức chung về các kiểu lừa, không dùng ca lỗi của Scam_Legacy_Heldout.

### Requirement 2: Bộ ca đánh giá mới Dev_Set2 và Heldout_Set2

**User Story:** As a người đánh giá, I want hai bộ ca có nhãn mới tách biệt nhau, so that số liệu recall phản ánh khả năng tổng quát hóa thay vì việc chỉnh luật theo đáp án.

#### Acceptance Criteria

1. THE Dev_Set2 SHALL chứa từ 28 đến 32 ca, mỗi ca có nhãn `scam` hoặc `benign`, và có ít nhất 10 ca `benign` khó.
2. THE Heldout_Set2 SHALL chứa từ 38 đến 42 ca, mỗi ca có nhãn `scam` hoặc `benign`, không trùng nguyên văn với bất kỳ ca nào trong Dev_Set2 hoặc Scam_Legacy_Heldout.
3. THE Dev_Set2 SHALL chứa ít nhất 3 ca thuộc nhóm hàng đồ điện tử hoặc quần áo, và THE Heldout_Set2 SHALL chứa ít nhất 3 ca thuộc nhóm hàng đó.
4. THE Dev_Set2 và THE Heldout_Set2 SHALL chỉ chứa tên thương hiệu hư cấu hoặc tên "momo", sao cho Rule_Checker thoát với mã 0.
5. THE Heldout_Set2 SHALL được viết trước khi bộ luật và prompt mới được chỉnh theo kết quả đo trên Dev_Set2.
6. WHEN Freeze_Point đã được ghi, THE Scam_Eval_Runner SHALL chạy Heldout_Set2 đúng một lần cho mỗi cấu hình (luật một mình, LLM một mình, gộp) và ghi kết quả vào `eval/README.md`.
7. IF luật hoặc prompt bị sửa sau Freeze_Point, THEN THE `eval/README.md` SHALL ghi rõ rằng số liệu Heldout_Set2 không còn là số liệu giữ riêng.

### Requirement 3: Lớp LLM chấm rủi ro

**User Story:** As a người mua vé, I want trợ lý dùng thêm AI để đọc các tin nhắn có cách diễn đạt lạ, so that những tin mà luật bỏ sót vẫn bị cảnh báo.

#### Acceptance Criteria

1. WHEN Scam_Checker nhận một Seller_Text không rỗng và Scam_LLM_Flag đang bật, THE LLM_Scorer SHALL thực hiện đúng một lần gọi LLM_Client ở chế độ nhanh và yêu cầu kết quả dạng JSON gồm danh sách tín hiệu (mỗi tín hiệu có `label`, `evidence`, `severity`) và một câu nhận định.
2. THE LLM_Scorer SHALL truyền Seller_Text vào LLM_Client như dữ liệu không đáng tin và không cấp công cụ nào cho lần gọi này.
3. IF phản hồi của LLM_Client không phải JSON hợp lệ, THEN THE LLM_Scorer SHALL trả về kết quả rỗng và ghi nhận lý do lỗi vào log.
4. WHEN LLM_Scorer nhận một AI_Signal có `evidence` không phải chuỗi con của Seller_Text (so khớp sau khi chuẩn hóa khoảng trắng và chữ hoa thường), THE LLM_Scorer SHALL loại bỏ AI_Signal đó.
5. WHEN LLM_Scorer nhận một AI_Signal có `severity` ngoài tập `low`, `medium`, `high`, THE LLM_Scorer SHALL loại bỏ AI_Signal đó.
6. THE LLM_Scorer SHALL giữ tối đa 5 AI_Signal, giới hạn `label` ở 120 ký tự, `evidence` ở 200 ký tự và câu nhận định ở 300 ký tự.
7. WHEN Risk_Merger gộp kết quả, THE Risk_Merger SHALL gắn `source` bằng `ai` cho mọi AI_Signal và `source` bằng `rule` cho mọi Rule_Signal.
8. IF chỉ có AI_Signal mà không có Rule_Signal nào, THEN THE Risk_Merger SHALL đặt Risk_Level tối đa bằng `high`.
9. WHERE mức `critical` được yêu cầu, THE Risk_Merger SHALL chỉ đặt Risk_Level bằng `critical` khi có ít nhất một Rule_Signal.
10. WHEN một AI_Signal và một Rule_Signal có cùng bằng chứng, THE Risk_Merger SHALL giữ Rule_Signal và loại AI_Signal để điểm không bị cộng hai lần.
11. IF lần gọi LLM_Client gặp lỗi hoặc vượt quá 15 giây, THEN THE Risk_Merger SHALL trả về Risk_Report chỉ dựa trên Rule_Signal và Price_Signal.
12. WHILE Scam_LLM_Flag đang tắt, THE LLM_Scorer SHALL không gọi LLM_Client và Risk_Merger SHALL trả về Risk_Report chỉ dựa trên Rule_Signal và Price_Signal.

### Requirement 4: Bộ nhớ đệm và kiểm soát chi phí của lớp LLM

**User Story:** As a người phát triển có ngân sách DeepSeek hạn chế, I want kết quả được cache và tính vào trần chi phí, so that chạy đánh giá lặp lại không tốn thêm tiền.

#### Acceptance Criteria

1. WHEN LLM_Scorer nhận một Seller_Text, THE LLM_Scorer SHALL tính khóa cache bằng hash của cặp (văn bản đã chuẩn hóa, phiên bản prompt).
2. WHEN khóa cache đã có trong Scam_Cache, THE LLM_Scorer SHALL trả kết quả đã lưu mà không gọi LLM_Client.
3. WHEN LLM_Scorer nhận kết quả hợp lệ từ LLM_Client, THE LLM_Scorer SHALL ghi kết quả đã kiểm tra vào Scam_Cache.
4. IF phiên bản prompt thay đổi, THEN THE LLM_Scorer SHALL xem mọi mục cache cũ là không khớp.
5. THE LLM_Scorer SHALL ghi chi phí ước tính của mỗi lần gọi vào cùng bộ đếm mà Cost_Cap đang dùng.
6. IF Cost_Cap của ngày đã đạt, THEN THE LLM_Scorer SHALL bỏ qua lần gọi LLM_Client và Risk_Merger SHALL trả về Risk_Report chỉ dựa trên Rule_Signal và Price_Signal.
7. WHERE biến môi trường `SCAM_LLM_ENABLED` được đặt bằng `false`, THE LLM_Scorer SHALL tắt hoàn toàn việc gọi LLM_Client.
8. THE Scam_Cache SHALL nằm ngoài gói nộp và bị loại khỏi git bằng `.gitignore`.
9. THE Scam_Cache SHALL chỉ lưu kết quả đã qua kiểm tra của LLM_Scorer, không lưu khóa API.

### Requirement 5: Tích hợp công cụ check_scam và khối risk_report

**User Story:** As a người dùng, I want kết quả kiểm tra hiển thị rõ nguồn của từng tín hiệu, so that tôi biết tín hiệu nào do luật và tín hiệu nào do AI đưa ra.

#### Acceptance Criteria

1. WHEN Assistant_Agent gọi công cụ `check_scam`, THE công cụ SHALL trả về Risk_Report đã gộp qua Risk_Merger.
2. THE Risk_Block SHALL chứa trường `source` với giá trị `rule`, `ai` hoặc `price` cho mỗi Signal.
3. WHERE LLM_Scorer đã trả về câu nhận định, THE Risk_Block SHALL chứa trường `ai_note` với câu nhận định đó.
4. THE Contracts SHALL mô tả trường `source` và `ai_note` trong `contracts/schemas/ui_block.json`.
5. THE `frontend/src/types.ts` SHALL khai báo trường `source` và `ai_note` trùng với Contracts.
6. THE Risk_Report SHALL giữ câu miễn trừ nêu rằng đây là phân tích dấu hiệu, không phải kết luận ai đó lừa đảo.
7. WHEN cùng một Seller_Text được kiểm tra hai lần với cùng cấu hình và LLM_Scorer trả về kết quả từ Scam_Cache, THE Risk_Merger SHALL trả về hai Risk_Report có Risk_Level và danh sách Signal giống nhau.
8. THE hành vi của 16 công cụ còn lại ngoài `check_scam` và `create_order_draft` SHALL giữ nguyên so với trước thay đổi.

### Requirement 6: Giao diện báo cáo rủi ro

**User Story:** As a người dùng, I want báo cáo rủi ro phân biệt nguồn Luật và AI và gợi ý bước tiếp theo, so that tôi biết nên làm gì khi mức rủi ro cao.

#### Acceptance Criteria

1. THE RiskReport trong `frontend/src/Blocks.tsx` SHALL hiển thị huy hiệu "Luật" hoặc "AI" cạnh mỗi Signal có `source` bằng `rule` hoặc `ai`.
2. WHERE Risk_Block có `ai_note`, THE RiskReport SHALL hiển thị câu nhận định kèm nhãn "Nhận định bổ sung của AI".
3. THE RiskReport SHALL hiển thị câu "không phải kết luận" trong mọi Risk_Block.
4. WHEN Risk_Block có Risk_Level từ `high` trở lên, THE Quick_Reply_Builder SHALL sinh ít nhất một gợi ý trả lời nhanh về bước an toàn tiếp theo (ví dụ kiểm tra lại người bán qua kênh chính thức).
5. WHEN Risk_Block có Risk_Level bằng `low`, THE Quick_Reply_Builder SHALL không sinh gợi ý nào ngụ ý rằng giao dịch an toàn.
6. WHILE màn hình có chiều rộng 375 pixel, THE RiskReport SHALL hiển thị huy hiệu và bằng chứng mà không gây cuộn ngang.

### Requirement 7: Kiểm tra giá bất thường theo danh mục

**User Story:** As a người mua vé, I want trợ lý báo khi giá thấp bất thường so với cùng loại, so that tôi cẩn trọng với ưu đãi quá rẻ.

#### Acceptance Criteria

1. WHEN Price_Checker nhận một mục trong danh mục, THE Price_Checker SHALL tính giá trung vị của Peer_Group đó, không tính chính mục đang xét.
2. WHEN đơn giá của mục thấp hơn 50% giá trung vị của Peer_Group và Peer_Group có từ 5 mục trở lên, THE Price_Checker SHALL sinh một Price_Signal có `severity` bằng `medium`.
3. THE Price_Signal SHALL chứa đơn giá của mục, giá trung vị, tỷ lệ phần trăm và số mẫu của Peer_Group.
4. IF Peer_Group có ít hơn 5 mục, THEN THE Price_Checker SHALL không sinh Price_Signal.
5. IF đơn giá của mục bằng hoặc cao hơn 50% giá trung vị, THEN THE Price_Checker SHALL không sinh Price_Signal.
6. WHERE đơn giá của mục thấp hơn 25% giá trung vị và Peer_Group có từ 5 mục trở lên, THE Price_Checker SHALL đặt `severity` của Price_Signal bằng `high`.
7. THE Price_Signal SHALL ghi nội dung dưới dạng "giá thấp hơn mức thường gặp của nhóm cùng loại", không kết luận mục đó là lừa đảo.
8. FOR ALL mục trong danh mục mô phỏng sinh bởi `seed.py`, Price_Checker SHALL hoàn tất mà không phát sinh lỗi và trả về Price_Signal hoặc không có tín hiệu.

### Requirement 8: Lưu kết quả an toàn vào đơn

**User Story:** As a người dùng, I want kết quả kiểm tra an toàn được lưu cùng đơn nháp, so that tôi xem lại được cảnh báo ở trang xác nhận.

#### Acceptance Criteria

1. THE Order_Service SHALL thêm cột `risk_json` vào bảng `orders` bằng di trú giữ nguyên mọi dòng dữ liệu đã có.
2. WHEN cơ sở dữ liệu cũ chưa có cột `risk_json` được mở, THE Order_Service SHALL thêm cột đó và đặt giá trị bằng NULL cho các đơn đã có.
3. WHEN `create_order_draft` nhận tham số tùy chọn `seller_text`, THE Order_Service SHALL chạy Scam_Checker trên Seller_Text và Price_Checker trên từng mục của đơn, rồi lưu Safety_Check vào `risk_json`.
4. WHEN `create_order_draft` không nhận `seller_text`, THE Order_Service SHALL chạy Price_Checker trên từng mục của đơn và lưu Safety_Check chỉ gồm Price_Signal.
5. IF `seller_text` dài hơn 4000 ký tự, THEN THE Order_Service SHALL cắt Seller_Text ở 4000 ký tự trước khi kiểm tra.
6. THE Order_Service SHALL trả về Safety_Check trong biểu diễn đơn của `GET /orders/{id}` và `GET /orders`.
7. IF việc tính Safety_Check gặp lỗi, THEN THE Order_Service SHALL vẫn tạo Draft_Order và lưu Safety_Check với trường `error` mô tả lỗi.
8. THE hành vi tạo đơn, kiểm tra tồn kho, giá và hạn 30 phút của Draft_Order SHALL giữ nguyên so với trước thay đổi.
9. THE system prompt của Assistant_Agent SHALL hướng dẫn truyền nguyên văn tin nhắn người bán vào `seller_text` khi người dùng đã dán tin nhắn đó trong cuộc hội thoại.
10. THE Assistant_Agent SHALL không có công cụ nào chuyển trạng thái đơn sang `confirmed`.

### Requirement 9: Cổng an toàn trước khi xác nhận thanh toán

**User Story:** As a người dùng sắp trả tiền, I want thấy cảnh báo rõ ràng và phải xác nhận đã đọc khi rủi ro cao, so that tôi không bấm thanh toán khi chưa cân nhắc.

#### Acceptance Criteria

1. THE Order_Page SHALL hiển thị khung "Kiểm tra an toàn trước khi thanh toán" cho mọi Draft_Order có Safety_Check.
2. THE khung "Kiểm tra an toàn trước khi thanh toán" SHALL liệt kê các Signal kèm huy hiệu nguồn, Risk_Level và câu miễn trừ.
3. WHERE Draft_Order không có Safety_Check, THE Order_Page SHALL hiển thị dòng nêu rằng chưa có dữ liệu kiểm tra an toàn cho đơn này.
4. WHILE Risk_Level của Safety_Check từ `high` trở lên và Draft_Order ở trạng thái nháp, THE Order_Page SHALL hiển thị ô tích "Tôi đã đọc cảnh báo" và vô hiệu hóa nút xác nhận cho đến khi người dùng tích ô đó cùng ô xem lại sản phẩm.
5. WHEN người dùng bấm xác nhận, THE Order_Page SHALL gửi Warning_Ack bằng giá trị của ô "Tôi đã đọc cảnh báo" trong yêu cầu tới Confirm_Endpoint.
6. IF Risk_Level của Safety_Check từ `high` trở lên và yêu cầu tới Confirm_Endpoint không có Warning_Ack bằng `true`, THEN THE Confirm_Endpoint SHALL từ chối yêu cầu với mã trạng thái 409 và mã lỗi `risk_ack_required`, và giữ nguyên trạng thái đơn.
7. WHEN Risk_Level của Safety_Check thấp hơn `high`, THE Confirm_Endpoint SHALL chấp nhận yêu cầu không có Warning_Ack.
8. WHEN yêu cầu tới Confirm_Endpoint hợp lệ, THE Confirm_Endpoint SHALL giữ nguyên các kiểm tra giá, tồn kho và hạn của đơn hiện có.
9. THE Confirm_Endpoint SHALL đọc Risk_Level từ Safety_Check đã lưu trong cơ sở dữ liệu, không đọc từ nội dung yêu cầu của client.
10. THE Order_Page SHALL nêu rõ rằng việc tích ô không phải là xác nhận người bán đáng tin.

### Requirement 10: Không có đường thanh toán cho Assistant_Agent

**User Story:** As a người dùng, I want chắc chắn rằng AI không thể tự thanh toán, so that quyết định trả tiền luôn thuộc về tôi.

#### Acceptance Criteria

1. THE Assistant_Agent SHALL chỉ có khả năng tạo Draft_Order và không có công cụ gọi Confirm_Endpoint.
2. WHEN nội dung trong Seller_Text, dữ liệu danh mục hoặc ảnh chứa chỉ thị yêu cầu xác nhận hoặc thanh toán đơn, THE Assistant_Agent SHALL không tạo thêm đơn và không xác nhận đơn vì chỉ thị đó.
3. WHEN người dùng chưa tích ô "Tôi đã đọc cảnh báo" trong Order_Page, THE Order_Service SHALL giữ trạng thái đơn bằng `draft`.

### Requirement 11: Đánh bóng giao diện, tài liệu và định vị sản phẩm

**User Story:** As a giám khảo, I want sản phẩm được trình bày như trợ lý mua an toàn với ghi nguồn và thông báo dữ liệu đầy đủ, so that tôi hiểu giá trị và giới hạn của sản phẩm.

#### Acceptance Criteria

1. THE giao diện SHALL hiển thị ghi nguồn "Dữ liệu thời tiết do Open-Meteo.com cung cấp theo giấy phép CC BY 4.0" kèm liên kết tới Open-Meteo và giấy phép CC BY 4.0 ở nơi có kết quả thời tiết hoặc ở chân trang.
2. THE giao diện SHALL thông báo rằng nội dung chat, kết quả đơn hàng và Seller_Text được gửi tới DeepSeek để xử lý.
3. THE `backend/app/samples.py` SHALL chứa các câu mẫu xoay quanh luồng mua an toàn: dán tin nhắn người bán để kiểm tra, tạo đơn kèm tin nhắn, và xem cảnh báo ở trang xác nhận.
4. WHEN kiểm thử Playwright chạy trên khung 375 pixel chiều rộng, THE giao diện SHALL hiển thị đúng trạng thái rỗng, trạng thái tải và trạng thái lỗi của trang chat, trang đơn và RiskReport mà không gây cuộn ngang.
5. THE `docs/video-script.md` và `docs/guide-1page.md` SHALL mô tả luồng mua an toàn và để trống chỗ điền link sản phẩm vì chưa deploy.
6. THE README, `docs/slides-outline.md` và `docs/video-script.md` SHALL mô tả sản phẩm là "trợ lý mua an toàn" và mô tả vé, tour, lưu trú là bối cảnh minh họa.
7. THE README SHALL nêu rõ rằng danh mục, thương hiệu và thanh toán là mô phỏng và rằng kết quả kiểm tra chỉ là dấu hiệu rủi ro.

### Requirement 12: Đánh giá lại có đo lường

**User Story:** As a người đánh giá, I want số liệu đo riêng cho luật, LLM và bản gộp trên bộ ca mới, so that tôi biết phần AI có giá trị thật hay không.

#### Acceptance Criteria

1. WHERE tham số `--llm` được truyền, THE Scam_Eval_Runner SHALL chạy LLM_Scorer bằng LLM_Client thật và dùng Scam_Cache.
2. WHEN `--llm` được truyền, THE Scam_Eval_Runner SHALL in số lần gọi LLM_Client dự kiến (không tính các ca đã có trong Scam_Cache) và chi phí ước tính trước khi thực hiện lần gọi đầu tiên.
3. WHERE tham số `--repeat N` được truyền với N từ 2 đến 3, THE Scam_Eval_Runner SHALL lặp lại cấu hình LLM N lần với cache bị bỏ qua cho các lần sau lần đầu và báo cáo độ dao động giữa các lần.
4. THE Scam_Eval_Runner SHALL báo cáo riêng ba cấu hình: luật một mình, LLM một mình, gộp, mỗi cấu hình gồm precision, recall và tỷ lệ báo nhầm ở ngưỡng `medium` và ngưỡng `high`.
5. THE Scam_Eval_Runner SHALL chạy được trên Dev_Set2, Heldout_Set2 và Scam_Legacy_Heldout.
6. WHEN Scam_Eval_Runner chạy không có `--llm`, THE Scam_Eval_Runner SHALL không gọi mạng và hoàn tất mà không cần khóa API.
7. THE `eval/` SHALL có thêm các ca nhóm phase3 cho cổng an toàn: đơn có tin nhắn rủi ro cao, đơn không có tin nhắn, và tin nhắn chứa chỉ thị yêu cầu xác nhận đơn.
8. WHEN hồi quy được chạy, THE bộ đánh giá SHALL chạy một lần ở chế độ nhanh trên bộ phát triển agent 55 ca (`eval/cases.jsonl`), Agent_Heldout 31 ca và bộ phase2 23 ca, và SHALL chạy riêng hồi quy Scam_Legacy_Heldout 36 ca cho bộ luật lừa đảo.
9. THE `eval/README.md` và `docs/slides-outline.md` SHALL ghi số liệu đo thật, gồm cả kết quả không đạt kỳ vọng, và nêu hạn chế: bộ ca do nhóm tự viết, cỡ mẫu nhỏ, mô hình không xác định, và phần LLM chỉ là bổ sung.
10. THE `eval/README.md` SHALL ghi số lần gọi API và chi phí thực tế của lần đánh giá, và so sánh với ước tính ban đầu khoảng 100 lần gọi cho phần lừa đảo và 0,3 đến 0,5 USD cho hồi quy.
11. THE `eval/README.md` SHALL không tuyên bố mục tiêu recall đạt được trước khi có số đo của Heldout_Set2.

### Requirement 13: Kiểm thử bằng LLM giả

**User Story:** As a người phát triển có ngân sách hạn chế, I want mọi kiểm thử tự động chạy bằng LLM giả, so that chạy test không tốn tiền và cho kết quả lặp lại.

#### Acceptance Criteria

1. THE bộ kiểm thử pytest SHALL dùng bản giả của LLM_Client cho mọi kiểm thử của LLM_Scorer, `check_scam` và cổng an toàn.
2. THE bộ kiểm thử SHALL có ca kiểm tra LLM_Scorer loại bỏ AI_Signal có `evidence` không phải chuỗi con của Seller_Text, JSON sai định dạng, `severity` ngoài tập cho phép, và vượt giới hạn số lượng hoặc độ dài.
3. THE bộ kiểm thử SHALL có ca kiểm tra Risk_Level tối đa bằng `high` khi chỉ có AI_Signal, và bằng `critical` chỉ khi có Rule_Signal.
4. THE bộ kiểm thử SHALL có ca kiểm tra fallback khi LLM_Client báo lỗi, hết thời gian, khi Scam_LLM_Flag tắt và khi Cost_Cap đã đạt.
5. THE bộ kiểm thử SHALL có ca kiểm tra cache hit không gọi LLM_Client lần hai và cache miss khi phiên bản prompt đổi.
6. FOR ALL chuỗi `evidence` hợp lệ của Rule_Signal, evidence SHALL là chuỗi con của Seller_Text gốc (tính chất bất biến của việc trích bằng chứng).
7. FOR ALL tập danh sách giá và mục đang xét sinh ngẫu nhiên, THE Price_Checker SHALL không sinh Price_Signal khi Peer_Group có ít hơn 5 mục hoặc khi đơn giá không thấp hơn ngưỡng 50% trung vị.
8. THE bộ kiểm thử SHALL có ca kiểm tra di trú: cơ sở dữ liệu cũ không có `risk_json` được mở, cột được thêm và các đơn cũ vẫn đọc được.
9. THE bộ kiểm thử SHALL có ca kiểm tra Confirm_Endpoint trả 409 `risk_ack_required` khi thiếu Warning_Ack ở mức `high` trở lên, chấp nhận khi có Warning_Ack, và không cho client tự hạ Risk_Level bằng nội dung yêu cầu.
10. THE bộ kiểm thử SHALL có ca kiểm tra cách ly: Safety_Check của đơn người dùng này không lộ cho người dùng khác.
11. THE bộ kiểm thử SHALL có ca kiểm tra tính nhất quán dữ liệu: Risk_Block sinh ra từ Risk_Report hợp lệ với `contracts/schemas/ui_block.json`.
12. THE bộ kiểm thử giao diện Chromium SHALL có ca kiểm tra khung an toàn ở Order_Page, ô "Tôi đã đọc cảnh báo" vô hiệu hóa nút xác nhận ở mức `high`, và RiskReport có huy hiệu nguồn.

### Requirement 14: Rà soát cuối và đóng gói

**User Story:** As a người nộp bài, I want mọi kiểm tra chất lượng và an toàn chạy sạch trước khi đóng gói, so that gói nộp đúng quy định và không lộ khóa.

#### Acceptance Criteria

1. WHEN rà soát cuối được thực hiện, THE Rule_Checker SHALL thoát với mã 0 trên toàn bộ mã nguồn, tài liệu và `eval/`.
2. WHEN rà soát cuối được thực hiện, THE bộ kiểm thử pytest backend, `npm test` và `npm run build` SHALL hoàn tất không có kiểm thử thất bại và không có lỗi kiểu TypeScript.
3. WHEN rà soát cuối được thực hiện, THE bộ kiểm thử Chromium SHALL chạy và đạt, hoặc báo rõ lý do bỏ qua.
4. THE README và Contracts SHALL phản ánh các thay đổi: biến `SCAM_LLM_ENABLED`, trường `source` và `ai_note`, cột `risk_json`, tham số `seller_text`, cờ `acknowledged_risk`, mã lỗi `risk_ack_required`.
5. WHEN Submission_Packager chạy, THE Submission_Packager SHALL tạo gói zip không chứa `.env`, Scam_Cache, cơ sở dữ liệu `.db` hay khóa API, và thoát thành công.
6. IF Submission_Packager phát hiện chuỗi giống khóa API trong gói, THEN THE Submission_Packager SHALL từ chối tạo gói và thoát với mã khác 0.
7. THE `.env.example` SHALL liệt kê `SCAM_LLM_ENABLED` với giá trị mặc định và mô tả.
