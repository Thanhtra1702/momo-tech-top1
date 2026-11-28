# Kiểm toán mức độ đáp ứng MoMo TechDay và hành trình demo

Ngày kiểm toán: 2026-11-29  
Revision mã nguồn được kiểm tra: `75527cb9541493dd36a91a1706927239e715e6df`  
Phạm vi: source, contract, tài liệu và các kiểm tra/eval chạy trong workspace này. Các lệnh được chạy ngày 2026-11-29 ICT (2026-11-28 UTC); thời điểm riêng từng lệnh không được runner lưu lại. Đây không phải xác nhận sản phẩm đang hoạt động trên Internet.

[← README](../README.md)

## Kết luận nhanh

- **Yêu cầu sản phẩm trong đề:** đạt hoàn toàn `3/6 = 50%`; nếu tính cả tiêu chí đạt một phần thì `4/6 = 66,7%`.
- **Bốn thành phần bài nộp:** đạt hoàn toàn `0/4`; một thành phần ở trạng thái một phần (`1/4 = 25%` nếu tính phần nào đã chuẩn bị).
- **Hành trình demo được ánh xạ:** MOMO hỗ trợ đầy đủ hoặc một phần `16/20 = 80%` bước; tự động hoàn tất `6/20 = 30%` bước theo định nghĩa chặt bên dưới.
- **Hiệu quả với người dùng thật:** **Chưa đo**. Repo ghi rõ chưa deploy công khai; không có nghiên cứu người dùng đại diện trong tài liệu đã rà soát.
- Đây là demo có AI hội thoại, công cụ và tính toán nghiệp vụ, nhưng **chưa đáp ứng điều kiện dùng thử trực tuyến của cuộc thi**. Giá vé/chuyến đi/lưu trú/tour và xác nhận đơn vẫn mô phỏng; mua Ticketbox và mua vé rạp là bước người dùng tự làm ngoài ứng dụng.

Các tỷ lệ dưới đây đếm tiêu chí/bước ngang trọng số, không phải xác suất thành công hay điểm chất lượng. Không gộp tỷ lệ coverage với eval runtime.

## 1. Đối chiếu yêu cầu bắt buộc của đề

Đề trong [`momo_techday_2026.md`](../momo_techday_2026.md) yêu cầu sản phẩm thuộc ít nhất một trong ba chủ đề; các loại trợ lý trong bảng là ví dụ/phạm vi lựa chọn, không phải nghĩa vụ làm đủ mọi loại. Sáu tiêu chí sản phẩm dưới đây là phép tách nhỏ có thể kiểm chứng của brief.

| Tiêu chí bắt buộc | Trạng thái | Bằng chứng và lý do |
|---|---|---|
| Có một sản phẩm cụ thể (ứng dụng, dịch vụ API hoặc công cụ) | Đạt | Có frontend React, backend FastAPI, API chat và công cụ trong [`README.md`](../README.md), [`backend/app/main.py`](../backend/app/main.py). |
| Nêu rõ đối tượng người dùng đã chọn | Một phần | README mô tả trợ lý chuyến đi/giải trí và hành trình demo cho người dùng, nhưng chưa tuyên bố rõ một nhóm đối tượng mục tiêu cụ thể như đề yêu cầu. |
| Có thể dùng trực tuyến | Chưa hỗ trợ | [`PLAN.md`](../PLAN.md), README, guide và [`render.yaml`](../render.yaml) đều cho thấy chưa deploy/xác nhận dịch vụ công khai; Render mới là cấu hình chưa thử. Không tìm thấy URL sản phẩm đang chạy. |
| Ban giám khảo tự truy cập, không phụ thuộc máy local của đội | Chưa hỗ trợ | Không có URL online hoặc tài khoản demo đã deploy. Guide còn placeholder link/tài khoản. |
| AI là thành phần cốt lõi tạo giá trị | Đạt ở mức triển khai trong source | Chat dùng LLM để hiểu yêu cầu, định tuyến tool và diễn giải; orchestration ở [`backend/agents/`](../backend/agents/). Chưa có bằng chứng runtime online tại thời điểm kiểm toán. |
| Thuộc ít nhất một chủ đề | Đạt | Trợ lý AI là phạm vi chính; có thêm chống lừa đảo qua kiểm tra dấu hiệu. Xem [`backend/agents/prompts.py`](../backend/agents/prompts.py), [`backend/app/scamcheck.py`](../backend/app/scamcheck.py), [`contracts/README.md`](../contracts/README.md). |

**Cách tính:** `Đạt / 6 = 3/6 = 50%`; `(Đạt + Một phần) / 6 = 4/6 = 66,7%`. “Chưa hỗ trợ” không được tính là đạt.

### Bốn thành phần bài nộp

| Thành phần đề yêu cầu | Trạng thái hiện tại | Bằng chứng |
|---|---|---|
| PDF hướng dẫn tối đa 1 trang A4, có link online và tài khoản dùng thử | Chưa hỗ trợ | [`docs/guide-1page.md`](guide-1page.md) chỉ là bản nháp; link, tài khoản, liên hệ còn placeholder; chưa có PDF. |
| ZIP mã nguồn và README khai báo cách chạy, công nghệ, tài sản, thư viện, công cụ AI | Một phần | README có cách chạy, stack và tài sản/công cụ AI; có script đóng gói [`scripts/make_submission_zip.ps1`](../scripts/make_submission_zip.ps1), nhưng chưa thấy ZIP đã tạo để nộp. |
| Slide PDF tối đa 10 trang | Chưa hỗ trợ | [`docs/slides-outline.md`](slides-outline.md) là dàn ý 10 mục, chưa phải PDF đã xuất. |
| Video MP4 tối đa 3 phút quay sản phẩm chạy thật | Chưa hỗ trợ | [`docs/video-script.md`](video-script.md) là kịch bản, chưa có video; kịch bản yêu cầu quay từ link đã deploy nhưng link chưa có. |

Tỷ lệ thành phần bài nộp đạt hoàn toàn là `0/4 = 0%`; tính phần đã chuẩn bị một phần là `1/4 = 25%`. Nếu cần một con số gộp cho cả brief, phép cộng không trọng số là `3/10 = 30%` đạt hoàn toàn hoặc `5/10 = 50%` đạt/đạt một phần. Nên ưu tiên xem hai bảng riêng để không che khuất việc chưa có sản phẩm online và deliverables.

## 2. MOMO hỗ trợ người dùng ở những bước nào?

Quy ước: **tự động** = ứng dụng/tool hoàn tất tác vụ được giao sau khi có đầu vào; **được hỗ trợ** = AI/UI giúp người dùng nhưng vẫn cần người dùng chọn, nhập hoặc xác nhận; **người dùng tự làm bên ngoài** = chuyển sang nhà cung cấp/ứng dụng khác; **chưa hỗ trợ** = không có chức năng hoàn tất tác vụ đó. Tỷ lệ “hỗ trợ” tính cả tự động và hỗ trợ một phần, nhưng không tính tác vụ phải tự làm bên ngoài. “Thay thế” dùng tiêu chuẩn chặt hơn: tác vụ được MOMO hoàn tất mà không cần thao tác nghiệp vụ tiếp theo của người dùng, nhập tay cho chính tác vụ đó hoặc bàn giao ngoài. Mỗi dòng là một bước tác vụ, không phải lượt click.

| # | Bước demo/người dùng | Phân loại | Hỗ trợ / thay thế và giới hạn |
|---:|---|---|---|
| 1 | Nêu nhu cầu chuyến đi/giải trí trong chat | Được hỗ trợ | AI tiếp nhận câu tự nhiên; người dùng vẫn phải nêu nhu cầu. |
| 2 | Tìm vé sự kiện, di chuyển, lưu trú hoặc tour | Được hỗ trợ | Tool tìm và lọc; phần lớn catalog/giá/tồn kho là mô phỏng. |
| 3 | So sánh các lựa chọn | Được hỗ trợ | Có bảng so sánh; người dùng quyết định lựa chọn. |
| 4 | Lập lịch trình theo ngày/ngân sách | Được hỗ trợ | Có tool và tổng chi phí do code tính; phụ thuộc dữ liệu demo/tuyển chọn. |
| 5 | Xem thời tiết và địa điểm | Được hỗ trợ | Thời tiết gọi Open-Meteo hoặc trả ước tính có nhãn; địa điểm là danh sách tuyển chọn. |
| 6 | Kiểm tra nội dung/link có dấu hiệu lừa đảo | Tự động | Luật xác định phân tích nội dung đã dán và trích dấu hiệu; không xác minh người bán và có thể bỏ sót. |
| 7 | Xác thực danh tính tài khoản/người bán với nền tảng | Chưa hỗ trợ | API luôn trả `identity_status: unverified`; không có xác minh từ nền tảng ngoài. |
| 8 | Chọn một phương án | Được hỗ trợ | UI cung cấp thẻ/nút chọn; quyết định thuộc người dùng. |
| 9 | Tạo đơn từ lựa chọn | Tự động | Tạo đơn nháp; chỉ dùng ref đã hiển thị/được phép. Không phải đặt chỗ/thu tiền thật. |
| 10 | Rà soát và bấm xác nhận đơn | Được hỗ trợ | Người dùng phải bấm; xác nhận chỉ đổi trạng thái mô phỏng, không thanh toán. |
| 11 | Xem đơn và mục sắp tới | Tự động | Ứng dụng liệt kê dữ liệu đơn của tài khoản demo. |
| 12 | Tạo/đổi ngân sách chuyến đi | Được hỗ trợ | Người dùng cung cấp chuyến/ngân sách; code lưu và tính trạng thái. |
| 13 | Ghi khoản chi tiền mặt/thủ công | Được hỗ trợ | Người dùng phải nhập khoản chi; ứng dụng dùng dữ liệu đó để tính ngân sách. |
| 14 | Tính đã chi/còn lại/cảnh báo ngân sách | Tự động | SQL/code tính từ đơn đã xác nhận mô phỏng và khoản ghi tay; đơn nháp không tính. |
| 15 | Tính chia tiền nhóm | Tự động | Code chia và bảo toàn tổng; người dùng nhập tổng/người/tỷ trọng. |
| 16 | Gửi yêu cầu thu tiền cho bạn bè | Được hỗ trợ | App soạn nội dung nhắc; người dùng vẫn phải tự gửi qua kênh khác. |
| 17 | Tra cứu sự kiện Ticketbox hiện có | Tự động | Truy vấn Ticketbox MCP live, chỉ đọc; lỗi nguồn trả lỗi, không bù bằng catalog giả. |
| 18 | Mua vé Ticketbox | Người dùng tự làm bên ngoài | Người dùng mở Ticketbox, kiểm tra lại giá/chỗ và thanh toán tại đó. |
| 19 | Tìm lịch phim hiện tại | Người dùng tự làm bên ngoài | App đưa link website CGV/Galaxy/Lotte; người dùng tự tìm tại website rạp. |
| 20 | Mua vé phim | Người dùng tự làm bên ngoài | Không có API rạp được cấp quyền hoặc luồng đặt vé trong app. |

**Tỷ lệ theo 20 bước đã liệt kê:** MOMO hỗ trợ đầy đủ/một phần `16/20 = 80%` (bước #1–6, #8–17); thay thế tác vụ end-to-end theo định nghĩa chặt `6/20 = 30%` (#6, #9, #11, #14, #15, #17). Đây là coverage của một hành trình demo được chọn, không phải 80% nhu cầu của thị trường. Các bước #7, #18–20 không được tính vào tỷ lệ hỗ trợ.

## 3. Chất lượng và độ chính xác: bằng chứng chạy trong lần kiểm toán

| Kiểm tra | Kết quả mới | Giới hạn |
|---|---:|---|
| Backend pytest | `195 passed`, 1 deprecation warning, khoảng 99 giây | Test dùng fixture/LLM giả; không chứng minh hiệu quả người dùng hoặc dịch vụ live. |
| Frontend Vitest | `25 passed` | Kiểm tra logic UI, không phải nghiên cứu người dùng. |
| Frontend production build | Thành công (`tsc --noEmit` và Vite build) | Chỉ xác nhận build. |
| Scam eval held-out offline | Cảnh báo: precision `14/14 = 100%`, recall `14/18 = 78%`, false positive `0/18`; nguy cơ cao: precision `10/10 = 100%`, recall `10/18 = 56%`, false positive `0/18` | 36 ca do nhóm tự gán nhãn, một lần chạy. Bỏ sót 4 ca ở ngưỡng cảnh báo và 8 ca ở ngưỡng nguy cơ cao. Không xem “không cảnh báo” là chứng cứ an toàn. |
| LLM eval (`cases`, `heldout`, `phase2`) | **Chưa chạy** | Ước tính trước tổng tối đa khoảng `$1.98` (300 + 196 + 150 lần gọi ước tính theo runner); `Settings.from_env()` không tìm thấy `LLM_API_KEY` trong môi trường/.env của workspace. Không có runtime latency/cost mới để báo cáo. |

Lệnh đã chạy từ thư mục ghi kèm:

```powershell
# backend/
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python ..\eval\run_scam_eval.py --heldout
.\.venv\Scripts\python ..\eval\run_eval.py --cases cases --modes fast,deep --estimate-only
.\.venv\Scripts\python ..\eval\run_eval.py --cases heldout --modes fast,deep --estimate-only
.\.venv\Scripts\python ..\eval\run_eval.py --cases phase2 --modes fast,deep --estimate-only

# frontend/
npm test
npm run build
```

Ba lệnh eval cuối chỉ tính ước lượng; không gọi LLM. Các số lịch sử trong [`eval/README.md`](../eval/README.md) và `eval/results/` không được trình bày như kết quả vừa chạy. Bộ dev/phase2 do nhóm phát triển; held-out nhỏ và tự gán nhãn. Không có eval nào ở trên đo người dùng thật.

## 4. Kết luận cho demo và người dùng thật

**Cho buổi demo:** có thể trình bày chat/tool-use, tìm và so sánh dữ liệu mô phỏng, lập lịch trình, kiểm tra dấu hiệu scam, tạo/xác nhận đơn mô phỏng, ngân sách, chia tiền và Ticketbox lookup. Cần nói rõ trước khi demo rằng người dùng vẫn tự xác minh danh tính, tự mua vé tại đối tác/rạp, các đơn xác nhận không thu tiền, và kết quả scam có false negative.

**Cho người dùng thật:** tỷ lệ hỗ trợ/thay thế **Chưa đo**. Source/test/eval hiện có không chứng minh có người dùng sử dụng online. Để đo được cần: deploy có thể truy cập; ghi rõ nhóm người dùng và tác vụ; lấy mẫu đại diện và cỡ mẫu; quan sát hoàn tất/không hoàn tất theo từng bước; đo thời gian, lỗi, bàn giao, chi phí và tác hại false-positive/false-negative; báo khoảng tin cậy và ngày đo. Không suy ra tỷ lệ đó từ số test hoặc bước demo.

## 5. Việc cần hoàn thành trước khi gọi là sản phẩm nộp được

1. Chọn và nêu rõ nhóm người dùng mục tiêu.
2. Deploy lên URL công khai; kiểm tra đăng nhập, khóa API, tài khoản demo, lưu trữ DB và hành vi khi LLM/API ngoài lỗi.
3. Xuất PDF guide một trang với URL/tài khoản hợp lệ; tạo và quét ZIP mã nguồn; xuất slide PDF tối đa 10 trang; quay MP4 dưới 3 phút từ sản phẩm online.
4. Cấp `LLM_API_KEY` qua cơ chế secret an toàn rồi chạy ba LLM eval với estimate trước; lưu riêng timestamped outputs và không đưa key vào git/log.
5. Trước khi dùng cho người thật, đánh giá scam trên tập dữ liệu độc lập lớn hơn và thử nghiệm người dùng có giám sát; không dùng score hiện tại để khẳng định người bán an toàn.

## Nguồn và giới hạn

- Brief: [`momo_techday_2026.md`](../momo_techday_2026.md).
- Hành vi/contract: [`contracts/README.md`](../contracts/README.md), [`backend/agents/tools.py`](../backend/agents/tools.py), [`backend/agents/prompts.py`](../backend/agents/prompts.py), [`backend/app/main.py`](../backend/app/main.py), các trang trong `frontend/src/`.
- Trạng thái triển khai và deliverables: [`PLAN.md`](../PLAN.md), [`README.md`](../README.md), [`render.yaml`](../render.yaml), [`docs/guide-1page.md`](guide-1page.md), [`docs/slides-outline.md`](slides-outline.md), [`docs/video-script.md`](video-script.md).
- Eval: [`eval/README.md`](../eval/README.md), runner và held-out scam set; kết quả runtime LLM của lần này chưa chạy do thiếu khóa.
- Dữ liệu nhạy cảm, khóa API và dữ liệu cá nhân không được ghi vào báo cáo.

## See Also

- [Hướng dẫn dùng thử](guide-1page.md)
- [Tra cứu Ticketbox live](live-ticketbox.md)
- [Kiểm tra dấu hiệu giả mạo tài khoản](account-impersonation-demo.md)
