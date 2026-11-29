# Báo cáo kiểm toán tuân thủ thể lệ MoMo Tech Contest

Phạm vi: sản phẩm "Trợ lý AI đặt vé, du lịch và giải trí" trong kho mã này, đối chiếu với `the_le_cuoc_thi.md` (Thể lệ v1.0, gọi tắt là Thể lệ) và `momo_techday_2026.md` (Đề bài). Ngày lập báo cáo: 2026-11-26. Hạn nộp (Deadline): 23:59:59 ngày 03/12/2026 (GMT+7).

Quy ước bảng: các bảng dưới đây có tiêu đề cột cố định để công cụ kiểm tra đọc được. Giá trị mức độ là `Blocker`, `Major` hoặc `Minor`. Giá trị trạng thái là `Compliant`, `Non-compliant` hoặc `Needs-confirmation`.

## 1. Kết luận

**Verdict: Acceptable after fixes**

Không còn Blocker nào. Mọi Blocker phát hiện lúc đầu (tên thương hiệu, hãng bay, rạp chiếu, địa danh thật trong danh mục, bộ luật chống lừa đảo, ảnh đánh giá, ví dụ hợp đồng) đã được sửa trong kho mã và được máy quét `backend/scripts/rule_check.py` chặn lặp lại (thoát mã 0, chạy trong CI). Phần còn lại là việc triển khai và đóng gói bài nộp, xếp theo ưu tiên ở mục 12.

## 2. Danh sách kiểm tra quy tắc (Finding)

Mỗi nghĩa vụ có đúng một Finding. Cột Rule ghi điều khoản của Thể lệ hoặc mục của Đề bài.

| ID | Rule | Area | Evidence | Severity | Status |
|---|---|---|---|---|---|
| F-01 | Điều 12.4 | Khai báo dữ liệu trong README | README mục "Bảng tài sản dữ liệu (Data_Asset)" nêu nguồn, phạm vi và cơ sở pháp lý cho từng tài sản, khớp mục 3 báo cáo này | Major | Compliant |
| F-02 | Điều 12.5, 28.1 | Khai báo tài sản có sẵn | README mục "Tài sản có sẵn (Pre_Existing_Asset)": không có mã, mô hình, dữ liệu nào làm trước cuộc thi. Nền tảng dùng là thư viện mở, DeepSeek API, Open-Meteo | Major | Compliant |
| F-03 | Điều 12.5, 31.1 | Mã đã phát triển trước cuộc thi | `git log`: commit đầu 2026-11-22 (6a51ed5), 0 commit trước 13/11/2026. README ghi mốc này | Major | Compliant |
| F-04 | Điều 12.2 | Giấy phép thư viện, công cụ | Bảng mục 8 liệt kê đủ phụ thuộc trực tiếp, đều là giấy phép mở cho phép dùng lại | Major | Compliant |
| F-05 | Điều 12.3, 28.3 | Tài nguyên xâm phạm sở hữu trí tuệ, tuân thủ giấy phép mã nguồn mở | Không có giấy phép copyleft mạnh (GPL, AGPL). Hypothesis dùng MPL-2.0 nguyên bản, chỉ ở môi trường test, không sửa mã của nó | Minor | Compliant |
| F-06 | Điều 28.4 | Khai báo công cụ AI | README mục "Công cụ AI": DeepSeek lúc chạy, Kiro lúc phát triển | Major | Compliant |
| F-07 | Điều 11, 12.4 | Dữ liệu cá nhân trong CSDL cục bộ | Đã mở `backend/data/*.db` để xem: chỉ có 3 tài khoản demo (mật khẩu băm kèm salt), đơn và hội thoại thử. Không có họ tên, email, số điện thoại hay CCCD thật. Xem mục 4 | Major | Compliant |
| F-08 | Điều 12.3, 11 | Tên thương hiệu, hãng bay, rạp, nền tảng đặt chỗ thật | Ban đầu có trong ví dụ hợp đồng, bộ luật chống lừa đảo, ca đánh giá. Đã thay bằng tên hư cấu. Rule_Check không còn khớp | Blocker | Compliant |
| F-09 | Điều 12.3, 11 | Địa danh, điểm tham quan, tuyến thật bán như nội dung | Đã thay trong `seed.py` (tour) và `external.py` (danh sách địa điểm) bằng tên hư cấu có chữ "Mẫu". Tên thành phố giữ làm khóa vị trí | Major | Compliant |
| F-10 | Điều 12.3 | Ảnh đánh giá `eval/images` | Ảnh áp phích và biển chỉ đường đã sinh lại bằng `eval/make_images.py` với nội dung hư cấu. Ảnh vé, ghi chú tiêm chỉ thị, công thức toán là nội dung tự tạo | Major | Compliant |
| F-11 | Điều 12.3 | Danh sách thương hiệu của chức năng kiểm tra lừa đảo | `OFFICIAL_DOMAINS`, `BRAND_KEYWORDS` dùng thương hiệu hư cấu trên miền `.example`. Chỉ giữ mục của nhà tổ chức. Xem mục 6 | Major | Compliant |
| F-12 | Điều 12.3 | Deep link tới trang thương mại | Mọi deep link dẫn tới trang tìm kiếm công khai chung, không tới trang đặt chỗ của một bên thật. Xem mục 7 | Minor | Compliant |
| F-13 | Điều 11 | Thông báo gửi nội dung tới dịch vụ ngoài | Giao diện hiện thông báo nội dung gửi tới DeepSeek ở lần gửi đầu mỗi phiên (`frontend/src/chatState.ts`, `Chat.tsx`) | Minor | Compliant |
| F-14 | Điều 11 | Kết quả công cụ cá nhân gửi tới DeepSeek | Kết quả `get_my_orders` (tên mục trong đơn, tổng tiền, mã đơn) đi vào ngữ cảnh gửi DeepSeek. Đó là dữ liệu mô phỏng của tài khoản demo, nhưng thông báo chưa nói rõ | Minor | Needs-confirmation |
| F-15 | Điều 12.2, 28.3 | Ghi nguồn Open-Meteo (CC BY 4.0) và điều kiện phi thương mại | README có ghi nguồn. Giao diện chưa hiển thị ghi nguồn. Gói API miễn phí chỉ cho dùng phi thương mại | Minor | Needs-confirmation |
| F-16 | Điều 11 | Dữ liệu gửi tới Open-Meteo | Chỉ gửi tọa độ thành phố và tham số dự báo (`backend/app/external.py`), không gửi dữ liệu người dùng | Minor | Compliant |
| F-17 | Điều 31.7 | Che giấu tài sản có sẵn | README khai báo đầy đủ, không có tài sản bị bỏ sót đã biết | Major | Compliant |
| F-18 | Điều 31.1, 31.2, 31.3 | Người ngoài đội, chia sẻ mã giữa đội | Kho mã không cho thấy dấu hiệu. Cần nhóm xác nhận không ai ngoài đội viết mã và không chia sẻ mã | Major | Needs-confirmation |
| F-19 | Điều 31.4, 10.5 | Không sửa bài sau hạn chót | Quy định phải tuân thủ sau 03/12/2026. Xem mục 11 | Major | Needs-confirmation |
| F-20 | Điều 31.5 | Tấn công hệ thống của BTC hoặc đội khác | Không có mã quét hay khai thác nhắm vào hệ thống ngoài. Thử tải chỉ chạy vào bản deploy của nhóm | Minor | Compliant |
| F-21 | Điều 31.6 | Nội dung vi phạm pháp luật, thuần phong mỹ tục | Danh mục mô phỏng, trợ lý từ chối tư vấn đầu tư, vay, thuế, không có nội dung bị cấm | Minor | Compliant |
| F-22 | Điều 28.5 | Cam đoan sáng tạo và không xâm phạm | Mã do nhóm viết kèm Kiro. Nhóm cần xác nhận không vi phạm nghĩa vụ với trường hoặc nơi làm việc | Minor | Needs-confirmation |
| F-23 | Điều 10.4, Đề bài "Dùng thử được" | Sản phẩm truy cập được trực tuyến, không phụ thuộc máy local | Có `Dockerfile` và `render.yaml`, README ghi `render.yaml` chưa thử trên tài khoản thật. Chưa có URL công khai. Xem mục 10 | Major | Needs-confirmation |
| F-24 | Đề bài "Sản phẩm" (hướng dẫn 1 trang A4, PDF) | Tài liệu hướng dẫn | `docs/guide-1page.md` khoảng 2.000 ký tự, vừa 1 trang, nhưng còn chỗ trống `[điền URL sau khi deploy]`, `[điền tên] / [điền mật khẩu]`, chưa xuất PDF | Major | Non-compliant |
| F-25 | Đề bài "Mã nguồn" | Zip mã nguồn kèm README | `scripts/make_submission_zip.ps1` loại `.env`, `*.db` và tệp phụ, quét khóa API. README có cách chạy, công nghệ, tài sản có sẵn, thư viện, công cụ AI | Major | Compliant |
| F-26 | Đề bài "Tài liệu mô tả" (slide tối đa 10 trang, PDF) | Slide | `docs/slides-outline.md` có 10 mục, nêu vấn đề và giải pháp. Chưa dựng và xuất PDF | Major | Needs-confirmation |
| F-27 | Đề bài "Video giới thiệu" (tối đa 3 phút, MP4) | Video | `docs/video-script.md` nhắm 2 phút 50 giây, quay sản phẩm chạy thật. Chưa quay | Major | Needs-confirmation |
| F-28 | Đề bài "Chủ đề" | Thuộc ít nhất một chủ đề | Thuộc Trợ lý AI và Chống lừa đảo. Xem mục 9 | Major | Compliant |
| F-29 | Đề bài "Tính cốt lõi" | AI là thành phần cốt lõi | Xem mục 9 | Major | Compliant |
| F-30 | Điều 18 | Ba tiêu chí chấm | Đánh giá ở mục 9, chưa có điểm chính thức | Minor | Compliant |
| F-31 | Điều 12.1 | Giới hạn ngôn ngữ và mô hình AI | Đề bài không đặt giới hạn. Dùng Python, TypeScript và DeepSeek | Minor | Compliant |
| F-32 | Điều 12.4 | Bộ luật chống lừa đảo giữ riêng đo recall thấp | Bộ giữ riêng: precision 100%, báo nhầm 0%, recall 78% (cảnh báo) và 56% (nguy cơ cao). Sau khi đổi sang thương hiệu hư cấu, số này phải được nêu đúng trong slide, không làm tròn lên | Minor | Needs-confirmation |
| F-33 | Điều 11, 12.3 | Cơ chế chặn tái phát | `rule_check.py` chạy trong `.github/workflows/ci.yml` trước pytest | Minor | Compliant |

## 3. Kiểm kê tài sản dữ liệu (Data_Asset)

| Asset | Source | Scope | Lawful basis |
|---|---|---|---|
| `backend/app/seed.py` | Mã nhóm viết, sinh vé, chuyến, lưu trú, tour bằng thuật toán, không sao chép hay thu thập | Tìm kiếm, so sánh, đơn nháp, test | synthetic |
| `backend/app/samples.py` | Nhóm tự soạn câu hỏi mẫu | Nút gợi ý cho giám khảo, cache | synthetic |
| `backend/app/scamcheck.py` | Nhóm tự soạn bộ luật, thương hiệu hư cấu trên miền `.example` | Kiểm tra lừa đảo | synthetic |
| `backend/app/deeplinks.py` | Nhóm tự soạn, mẫu URL tìm kiếm công khai, mã sân bay công cộng | Sinh deep link | synthetic |
| `backend/app/catalog.py` | Mã nhóm viết, truy vấn danh mục sinh từ `seed.py` | Truy vấn danh mục | synthetic |
| `backend/app/external.py` (danh sách địa điểm) | Nhóm tự soạn danh sách địa điểm hư cấu, tọa độ gần đúng của thành phố | Công cụ địa điểm | synthetic |
| Mã sân bay trong `deeplinks.py` | Mã IATA công khai | Ghép truy vấn chuyến bay | public |
| `eval/*.jsonl` | Nhóm tự soạn ca đánh giá, giá trị kỳ vọng khớp danh mục hư cấu | Chấm agent, đo luật chống lừa đảo | synthetic |
| `eval/images/*` | Sinh bằng `eval/make_images.py`, nội dung hư cấu | Ca đánh giá đa phương thức | synthetic |
| `eval/results/*.json` | Kết quả chạy đánh giá của nhóm | Số liệu cho slide | synthetic |
| `contracts/examples/*` | Nhóm tự soạn, minh họa schema bằng dữ liệu hư cấu | Tài liệu hợp đồng, test schema | synthetic |
| `docs/*` | Nhóm tự viết | Tài liệu nộp bài | synthetic |
| `backend/data/*.db` | Sinh khi chạy sản phẩm, không nằm trong git và không đưa vào zip | CSDL cục bộ khi phát triển và thử tải | synthetic |
| Dữ liệu thời tiết Open-Meteo (lúc chạy) | Open-Meteo API, giấy phép CC BY 4.0 | Công cụ thời tiết | public |

Không có tài sản nào thiếu nguồn hoặc cơ sở pháp lý, nên không có Finding Blocker theo Requirement 2.3.

## 4. Kiểm tra dữ liệu cá nhân trong `backend/data/*.db`

Đã mở chỉ đọc hai tệp `dev.db` và `smoke.db`.

- Cả hai tệp được `.gitignore` chặn (`*.db`, `*.db-wal`, `*.db-shm`), `git ls-files backend/data` không trả về tệp nào, và `make_submission_zip.ps1` loại `*.db`. Chúng không vào kho git lẫn gói nộp.
- Bảng danh mục: `events` 2064 dòng, `transport` 7200, `lodging` 120, `tours` 32. Đây là dữ liệu sinh bằng mã.
- Bảng `users`: 3 dòng (`demo1`, `demo2`, `demo3`), cột `username`, `pw_hash`, `salt`. Mật khẩu chỉ lưu dạng băm có salt. Không có email, số điện thoại, họ tên, CCCD.
- Bảng `sessions`, `orders`, `order_items`, `cost_log`, `conversations`, `trips`, `expenses`: dữ liệu thử do nhóm tạo bằng tài khoản demo (`smoke.db` có 14 hội thoại và 11 đơn, `dev.db` có 2 đơn). Bảng `memory` rỗng ở cả hai tệp.
- Kết luận: không có dữ liệu cá nhân thật.
- Phát hiện kèm theo: danh mục bên trong hai tệp được sinh trước khi đổi tên nên vẫn chứa tên điểm tham quan thật ở cột `highlights` của bảng `tours` và tên một khách sạn (42 cặp cột và từ khóa trong danh sách cấm khớp). Máy quét không đọc được nhị phân nên không báo. Hai tệp không được nộp, nhưng phải xóa trước khi quay video hoặc chụp màn hình. Xem mục fix ưu tiên 2.

## 5. Dịch vụ bên ngoài (External_Service)

| Dịch vụ | Dữ liệu gửi đi | Điều khoản áp dụng | Ghi chú |
|---|---|---|---|
| DeepSeek API (`https://api.deepseek.com`, mô hình `deepseek-flash`) | Văn bản và ảnh người dùng nhập, lịch sử hội thoại, prompt hệ thống, kết quả công cụ (gồm kết quả `get_my_orders`: mã đơn, tên mục, tổng tiền) | Điều khoản dịch vụ DeepSeek (nhóm dùng khóa API của mình). Khóa chỉ ở biến môi trường | Không gửi mật khẩu, token, tên đăng nhập hay hồ sơ người dùng. Giao diện có thông báo. Kết quả công cụ cá nhân gửi tới DeepSeek: Needs-confirmation, mức Minor (F-14) |
| Open-Meteo (`https://api.open-meteo.com/v1/forecast`) | Vĩ độ, kinh độ của thành phố và tham số dự báo | CC BY 4.0, cần ghi nguồn. Gói miễn phí chỉ cho dùng phi thương mại | Ghi nguồn có trong README, chưa có trong giao diện (F-15). Cuộc thi phi thương mại, nhưng nếu sau này triển khai thương mại thì cần gói trả phí |

Mọi URL ra ngoài khác là deep link tìm kiếm (mục 7), do người dùng tự bấm, không được gọi từ máy chủ.

## 6. Rà soát danh sách chống lừa đảo (`backend/app/scamcheck.py`)

| Danh sách | Mục | Có phải Real_Entity | Ghi chú |
|---|---|---|---|
| `OFFICIAL_DOMAINS` | `momo.vn` -> MoMo | Có, nằm trong danh sách cho phép | Tên nhà tổ chức, xem mục 13 |
| `OFFICIAL_DOMAINS` | 10 mục hư cấu: skyvela, cloudharbor, lotusjet, stayorbit, tripnimbus, ticketmeadow, cinebloom, starreel, busquill, greenrail (miền `.example`) | Không | Tên tự đặt, miền dành riêng theo RFC 2606 |
| `BRAND_KEYWORDS` | `momo` và 10 từ khóa hư cấu tương ứng | Chỉ `momo` | Logic phát hiện không đổi, vẫn báo `brand_impersonation` kèm bằng chứng trích từ đầu vào |

`SHORTENERS` và `SUSPICIOUS_TLDS` là danh sách dịch vụ rút gọn link và đuôi miền chung (kỹ thuật), dùng làm dấu hiệu rủi ro, không dẫn người dùng tới trang nào.

## 7. Đích của deep link

| Hàm | Đích |
|---|---|
| `transport_link` (chuyến bay có mã sân bay) | `https://www.google.com/travel/flights?q=...` |
| `transport_link` (tàu, xe, trường hợp còn lại) | `https://www.google.com/search?q=...` |
| `event_link` | `https://www.google.com/search?q=...` |
| `lodging_link` | `https://www.google.com/search?q=...` |
| `tour_link` | `https://www.google.com/search?q=...` |

Tất cả là trang tìm kiếm công khai, không tới trang đặt chỗ của một bên thương mại thật. Các tên miền thương mại như `momo.vn` chỉ xuất hiện làm đầu vào test hoặc ví dụ cho chức năng chống lừa đảo, không phải đích deep link. Ví dụ trong `contracts/examples` dùng `example.com`. Test thuộc tính `backend/tests/test_deeplinks_safety.py` kiểm tra host không rơi vào danh sách thương mại bị cấm. Điểm cần chú ý: truy vấn tìm kiếm chứa tên hư cấu nên trang tìm kiếm sẽ không ra kết quả đặt chỗ thật, đúng với mục đích mô phỏng.

## 8. Giấy phép phụ thuộc

Nguồn: README mục "Thư viện mã nguồn mở và giấy phép", đối chiếu với `backend/requirements.txt`, `backend/requirements-dev.txt` và `frontend/package.json`. Không có giấy phép nào xung đột với Điều 12.2 hoặc 28.3. Các gói gián tiếp giữ giấy phép riêng của chúng, đều là giấy phép mở.

| Dependency | Source | License | Conflict |
|---|---|---|---|
| FastAPI | `backend/requirements.txt` | MIT | No |
| Uvicorn (`uvicorn[standard]`) | `backend/requirements.txt` | BSD-3-Clause | No |
| openai (SDK Python) | `backend/requirements.txt` | Apache-2.0 | No |
| httpx | `backend/requirements.txt` | BSD-3-Clause | No |
| boto3 | `backend/requirements.txt`, `backend/agentcore/requirements.txt` | Apache-2.0 | No |
| bedrock-agentcore | `backend/agentcore/requirements.txt` | Apache-2.0 | No |
| pytest | `backend/requirements-dev.txt` | MIT | No |
| jsonschema | `backend/requirements-dev.txt` | MIT | No |
| Hypothesis | `backend/requirements-dev.txt` | MPL-2.0 | No |
| Playwright | `backend/requirements-dev.txt` | Apache-2.0 | No |
| Pillow | `backend/requirements-dev.txt` | MIT-CMU (HPND) | No |
| React | `frontend/package.json` | MIT | No |
| React DOM | `frontend/package.json` | MIT | No |
| Vite | `frontend/package.json` | MIT | No |
| @vitejs/plugin-react | `frontend/package.json` | MIT | No |
| TypeScript | `frontend/package.json` | Apache-2.0 | No |
| Vitest | `frontend/package.json` | MIT | No |
| @types/react | `frontend/package.json` | MIT | No |
| @types/react-dom | `frontend/package.json` | MIT | No |

Ghi chú: MPL-2.0 là copyleft theo tệp, chỉ áp dụng khi sửa tệp của chính thư viện. Nhóm không sửa và không phân phối lại Hypothesis, nên không xung đột.

## 9. Chủ đề, AI cốt lõi và tiêu chí Điều 18

- **Chủ đề (Đề bài):** thuộc "Trợ lý AI" (trợ lý mua sắm, cá nhân, thanh toán, tài chính qua đơn nháp, ngân sách, chia tiền) và "Chống lừa đảo" (kiểm tra tin nhắn và link người bán, báo cáo dấu hiệu rủi ro kèm bằng chứng). Thuộc ít nhất một chủ đề, đạt yêu cầu.
- **AI là cốt lõi:** DeepSeek hiểu nhu cầu tiếng Việt, chọn trong 18 công cụ, đọc ảnh người dùng gửi, diễn giải kết quả và lập lịch trình ở chế độ suy luận sâu. Bỏ AI thì sản phẩm chỉ còn bộ lọc cố định, không hiểu hội thoại. Con số (giá, chỗ, tổng, chia tiền) do mã tính nên không phụ thuộc AI bịa. Bằng chứng: `backend/app/agent.py`, `backend/app/tools.py`, `eval/README.md`.
- **Sáng tạo:** một hành trình liền mạch từ tìm vé, kiểm tra người bán, đơn nháp, ngân sách tới chia tiền trong một cuộc hội thoại, thay vì các công cụ rời. Kiểm tra lừa đảo gắn vào luồng mua, có bằng chứng trích từ nội dung. Điểm yếu: hướng "trợ lý đặt vé" khá phổ biến.
- **Chất lượng và mức độ hoàn thiện:** có test backend và frontend, 3 bộ ca đánh giá, thử tải 9 phiên song song, giới hạn tần suất và trần chi phí. Điểm yếu lớn nhất hiện nay là chưa có bản deploy công khai đã thử (F-23), nên giám khảo chưa dùng thử được.
- **Tiềm năng tác động:** lừa đảo khi mua vé và đặt chỗ là vấn đề người dùng ví điện tử gặp thường xuyên, và kiến trúc có thể nối API đối tác thật. Hạn chế: dữ liệu và thanh toán đang mô phỏng, recall của bộ luật còn thấp (F-32).

## 10. Gói nộp (Submission_Package) và triển khai

| Thành phần | Yêu cầu | Hiện trạng |
|---|---|---|
| Hướng dẫn | PDF tối đa 1 trang A4, có link sản phẩm và tài khoản dùng thử | Bản nháp `docs/guide-1page.md` đủ nội dung nhưng còn chỗ trống link và tài khoản, chưa xuất PDF |
| Mã nguồn | Zip kèm README | Sẵn sàng. Tạo bằng `pwsh scripts/make_submission_zip.ps1` |
| Slide | PDF tối đa 10 trang, nêu vấn đề, giải pháp, người dùng mục tiêu | `docs/slides-outline.md` có đúng 10 trang, nêu vấn đề (trang 2) và giải pháp (trang 3). Người dùng mục tiêu chưa nêu thành mục riêng, cần thêm một câu ở trang 2 hoặc 3 khi dựng slide. Chưa xuất PDF |
| Video | MP4 tối đa 3 phút, quay sản phẩm chạy thật | `docs/video-script.md` tổng 2 phút 50 giây, quay trên link đã deploy. Chưa quay |

Tình trạng deploy: `Dockerfile` đã build và chạy thử cục bộ. `render.yaml` có sẵn nhưng README ghi chưa thử trên tài khoản thật. Chưa có URL công khai. Cần gói trả phí hoặc đĩa gắn kèm để SQLite không mất khi deploy lại, và `DEMO_USERS`, `ADMIN_TOKEN`, `LLM_API_KEY` phải được đặt trên nền tảng (máy chủ production từ chối khởi động nếu thiếu hoặc dùng mật khẩu mặc định). Thể lệ Điều 10.4 yêu cầu giữ sản phẩm hoạt động đến hết ngày thi Techday (11/12/2026).

## 11. Đóng băng sau hạn chót

Sau 23:59:59 ngày 03/12/2026 không được sửa mã nguồn, slide hay bất kỳ sản phẩm đã nộp, và không được cập nhật sản phẩm đang chạy tại đường link đã nộp (Điều 31.4 và Điều 10.5). Hệ quả cho kế hoạch: bản deploy phải là bản cuối trước hạn, không bật tự động deploy lại từ nhánh chính sau hạn, và chỉ được xử lý sự cố hạ tầng (khởi động lại, gia hạn hạn mức chi phí DeepSeek) mà không đổi mã.

## 12. Danh sách sửa theo ưu tiên

Số nhỏ làm trước. Mọi mục còn lại đều khả thi trước Deadline, nên không có lý do đổi ý tưởng.

| Priority | Fix | Effort (h) |
|---|---|---|
| 1 | Gửi email hỏi BTC (`techday@mservice.com.vn`, hạn hỏi 27/11/2026) về việc gửi nội dung chat và kết quả công cụ tới DeepSeek và dùng Open-Meteo gói miễn phí. Lưu câu trả lời | 1 |
| 2 | Xóa `backend/data/dev.db` và `backend/data/smoke.db` cũ để danh mục sinh lại bằng tên hư cấu. Chạy lại `rule_check.py` và kiểm tra bản deploy mới dùng CSDL mới | 0.5 |
| 3 | Deploy lên Render trên tài khoản thật: gắn đĩa, đặt `LLM_API_KEY`, `DEMO_USERS`, `ADMIN_TOKEN`, thử đăng nhập, chat, xác nhận đơn, kiểm tra `/health` | 4 |
| 4 | Hiển thị ghi nguồn Open-Meteo (CC BY 4.0) trong giao diện và nêu rõ cả kết quả đơn hàng trong thông báo DeepSeek | 1 |
| 5 | Điền link và tài khoản dùng thử vào hướng dẫn, thêm câu người dùng mục tiêu, xuất PDF đúng 1 trang A4 | 1.5 |
| 6 | Dựng slide 10 trang, ghi đúng số đo bộ giữ riêng (precision 100%, báo nhầm 0%, recall 78% và 56%), xuất PDF | 4 |
| 7 | Quay video tối đa 3 phút trên link đã deploy, xuất MP4, đo thời lượng | 3 |
| 8 | Nhóm xác nhận nội bộ Điều 31.2, 31.3 và 28.5 (không người ngoài viết mã, không chia sẻ mã, không vi phạm nghĩa vụ với trường hay nơi làm việc) | 0.5 |
| 9 | Bản dựng cuối: `rule_check.py`, `pytest`, `npm test`, `npm run build`, `make_submission_zip.ps1` (quét khóa), kiểm tra zip không có `.env` và `*.db`, nộp thử trên nền tảng | 2 |

## 13. Danh sách cho phép (Brand_Allowlist_Item)

| Term | Justification |
|---|---|
| momo | Contest organizer brand; Product is a MoMo TechDay 2026 submission. Tên được nhắc để nêu đơn vị tổ chức, tên chủ đề và làm mục chính thức duy nhất trong bộ luật chống lừa đảo |

## 14. Kết quả quét Real_Entity

- Phạm vi quét: `backend/`, `frontend/src`, `contracts/`, `eval/`, `docs/`, `README.md`. Bỏ qua `.git`, `node_modules`, `.venv`, `dist`, tệp nhị phân và `backend/scripts/denylist.py`.
- Nhóm đã phát hiện và xử lý: tên hãng bay, rạp chiếu và nhà vé thật trong `contracts/examples` và bộ luật `scamcheck.py`; tên điểm tham quan và địa danh thật trong `TOUR_TEMPLATES` của `seed.py` và danh sách địa điểm của `external.py`; nội dung ảnh áp phích và biển chỉ đường; ca đánh giá chống lừa đảo trong `eval/scam_cases*.jsonl`.
- Kết quả hiện tại: `backend/.venv/Scripts/python backend/scripts/rule_check.py` thoát mã 0, không còn khớp ngoài danh sách cho phép.
- Ngoại lệ chưa quét được: tệp nhị phân (ảnh, `*.db`). Ảnh đã sinh lại, CSDL cũ xem mục 4.
- Chi tiết vị trí từng khớp lúc đầu không lưu lại vì đã sửa trước khi lập báo cáo. Máy quét `rule_check.py` in tệp và số dòng nếu khớp tái xuất hiện.

## 15. Tệp đã thay đổi trong đợt kiểm toán

Mã và dữ liệu:

- `backend/scripts/denylist.py` (mới), `backend/scripts/rule_check.py` (mới), `backend/scripts/rename_map.py` (mới)
- `backend/app/scamcheck.py`, `backend/app/seed.py`, `backend/app/external.py`, `backend/app/agent.py`
- `eval/cases_phase2.jsonl`, `eval/scam_cases.jsonl`, `eval/scam_cases_heldout.jsonl`, `eval/make_images.py`, `eval/images/poster_concert.png`, `eval/images/sign_dalat.png`, `eval/README.md`
- `contracts/examples/event.json`, `contracts/examples/tour.json`, `contracts/examples/ui_block.json`
- `frontend/src/chatState.ts`, `frontend/src/Chat.tsx`, `frontend/src/logic.test.ts`, `frontend/src/chatState.notice.test.ts` (mới)

Kiểm thử:

- `backend/tests/test_rule_check.py`, `test_scamcheck_lists.py`, `test_deeplinks_safety.py`, `test_external_payload.py`, `test_rename_propagation.py`, `test_submission_zip.py` (mới)
- `backend/tests/test_agent.py`, `backend/tests/test_phase2.py` (cập nhật theo tên mới)
- `backend/requirements-dev.txt` (thêm `hypothesis`)

Cấu hình và tài liệu:

- `README.md`, `.github/workflows/ci.yml` (bước Rule_Check), `scripts/make_submission_zip.ps1`, `.gitignore`
- `docs/compliance-audit.md` (báo cáo này)

## 16. Thay đổi hành vi nhìn thấy được

- **Tên tour và điểm nổi bật:** tour trong danh mục giờ dùng tên và điểm tham quan hư cấu (ví dụ có chữ "Mẫu") thay cho địa danh thật. Câu hỏi của người dùng nhắc địa danh thật sẽ không còn khớp tên tour.
- **Tên địa điểm trong công cụ tìm địa điểm:** danh sách địa điểm theo thành phố giờ trả về tên hư cấu (ví dụ "Hồ Gương Mẫu"). Tọa độ giữ nguyên.
- **Tên sự kiện và rạp trong ví dụ hợp đồng:** `contracts/examples/event.json` dùng rạp hư cấu (Cinebloom) và deeplink `example.com`.
- **Bộ luật chống lừa đảo:** tên miền chính thức và từ khóa thương hiệu là hư cấu trên `.example`, nên tên miền nhái thương hiệu thật không còn bị báo `brand_impersonation`, trừ `momo`.
- **Script đóng gói zip:** biểu thức quét khóa `sk-` được mở rộng để bắt cả khóa chứa `_` hoặc `-` (không còn bỏ sót khóa dạng `sk-proj-...`), và danh sách loại trừ có thêm tệp phụ SQLite `*.db-wal`, `*.db-shm`. Không đổi nội dung sản phẩm.
- **Thông báo DeepSeek:** giao diện hiện một dòng báo nội dung chat (văn bản và ảnh) được gửi tới DeepSeek ngay lần gửi đầu mỗi phiên.
- **Ảnh đánh giá:** áp phích và biển chỉ đường được vẽ lại bằng nội dung hư cấu.

## 17. Kế hoạch hành động theo ngày

Mọi ngày đều trước hoặc bằng 2026-12-02, để lại ít nhất 1 ngày đệm trước Deadline 2026-12-03.

| Date (YYYY-MM-DD) | Task |
|---|---|
| 2026-11-26 | Gửi email làm rõ tới BTC (hạn hỏi 27/11). Xóa hai CSDL cục bộ cũ và chạy lại Rule_Check |
| 2026-11-27 | Thêm ghi nguồn Open-Meteo và câu thông báo đơn hàng trong giao diện. Nhóm xác nhận nội bộ Điều 31.2, 31.3, 28.5 |
| 2026-11-28 | Deploy lên Render trên tài khoản thật, gắn đĩa, đặt biến môi trường, thử toàn bộ luồng |
| 2026-11-29 | Điền link và tài khoản vào hướng dẫn, xuất PDF 1 trang A4 |
| 2026-11-30 | Dựng và xuất slide PDF tối đa 10 trang với số đo chính xác |
| 2026-12-01 | Quay và xuất video MP4 tối đa 3 phút trên link đã deploy |
| 2026-12-02 | Bản dựng cuối: chạy toàn bộ test và Rule_Check, tạo zip, kiểm tra không lộ khóa, nộp bài. Sau đó đóng băng mã và bản deploy |
