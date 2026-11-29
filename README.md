# Trợ lý mua an toàn

Trợ lý hội thoại giúp người dùng mua an toàn: dán tin nhắn người bán để xem dấu hiệu rủi ro, kiểm tra giá có thấp bất thường không, và xem cảnh báo ngay ở trang xác nhận đơn. Vé giải trí, vé di chuyển, lưu trú và tour là **bối cảnh minh họa** cho luồng mua an toàn. Xây theo kiến trúc hệ thống của Muse Spark (tool-use, suy luận nhanh và sâu, đa phương thức, giao diện tương tác, cá nhân hoá, guardrails). Dự thi MoMo TechDay 2026, chủ đề Trợ lý AI. Kế hoạch chi tiết: [PLAN.md](PLAN.md).

**Lưu ý:** danh mục, thương hiệu và thanh toán là **mô phỏng** (dữ liệu vé, chuyến đi, khách sạn không phải dữ liệu thật). Kết quả kiểm tra chỉ là **dấu hiệu rủi ro**, không phải kết luận ai đó lừa đảo, và không thấy dấu hiệu không có nghĩa là an toàn. Trợ lý chỉ tạo đơn nháp, người dùng tự xác nhận.

## Tính năng

- Chat streaming (SSE), hai chế độ: nhanh (thinking tắt) và suy luận sâu (thinking bật).
- 18 công cụ: tìm vé giải trí, di chuyển (kể cả khứ hồi), lưu trú, tour; thời tiết (Open-Meteo); địa điểm; so sánh; lập lịch trình; bộ nhớ; tạo đơn nháp; xem đơn; kiểm tra lừa đảo; ngân sách chuyến đi (tạo, ghi chi, xem); chia tiền nhóm.
- **Kiểm tra lừa đảo:** dán tin nhắn hoặc link người bán, bộ luật tiếng Việt chỉ ra dấu hiệu (ép chuyển khoản ngoài kênh, đòi OTP, tên miền nhái thương hiệu, link rút gọn, đuôi tên miền đáng ngờ, thủ thuật `@`...) kèm bằng chứng trích từ chính nội dung. Chỉ nêu "dấu hiệu rủi ro", không kết luận ai lừa đảo.
- **Mua an toàn:** tạo đơn nháp có thể kèm tin nhắn người bán; trang xác nhận hiện khung "Kiểm tra an toàn trước khi thanh toán" (dấu hiệu từ luật, AI, giá thấp bất thường). Kết quả chỉ là dấu hiệu rủi ro.
- **Ngân sách chuyến đi:** đơn đã xác nhận gắn với chuyến tự tính vào chi tiêu, thêm khoản chi tay, thanh tiến độ và cảnh báo từ 80%.
- **Chia tiền nhóm:** chia đều hoặc theo tỷ trọng, tổng các phần luôn khớp, soạn tin nhắn nhắc (không gửi thật).
- **Đơn của tôi:** danh sách đơn và mục "Sắp tới". Gợi ý trả lời nhanh sau mỗi kết quả. Nhập bằng giọng nói (Chrome, Edge; cần HTTPS hoặc localhost).
- Thẻ vé, bảng so sánh, dòng thời gian lịch trình, thẻ đơn nháp. Câu trả lời hiển thị markdown (đậm, danh sách).
- Vé khứ hồi (chiều đi và chiều về trong một lần tìm).
- Lưu hội thoại theo người dùng: tải lại trang hoặc khởi động lại máy chủ không mất cuộc trò chuyện. Nút Dừng khi đang trả lời.
- Đơn nháp có đồng hồ đếm ngược 30 phút.
- Gửi ảnh (đa phương thức), ảnh không lưu.
- Bộ nhớ cá nhân hoá, xem và xóa được, từ chối dữ liệu nhạy cảm.
- Trang xác nhận đơn mô phỏng, kiểm tra lại giá và chỗ khi xác nhận, deep link tới trang tìm kiếm công khai.
- Đăng nhập tài khoản dùng thử, giới hạn tần suất, trần chi phí theo ngày.

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `backend/` | FastAPI: agent, công cụ, danh mục mô phỏng, đơn hàng, xác thực, kiểm thử |
| `frontend/` | React, Vite, TypeScript |
| `contracts/` | Schema dữ liệu, chữ ký công cụ, API, file mẫu |
| `eval/` | 55 ca đánh giá và bộ chạy (xem `eval/README.md`) |
| `docs/` | Bản nháp tài liệu nộp: hướng dẫn 1 trang, dàn ý slide, kịch bản video, kết quả thử DeepSeek |
| `scripts/` | `make_submission_zip.ps1`: tạo zip nộp và quét khóa API |

## Chạy local

Cần Python 3.11 trở lên, Node 20 trở lên.

```powershell
# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
$env:LLM_API_KEY = "<khóa DeepSeek>"
.\.venv\Scripts\python -m uvicorn app.main:create_app --factory --reload --port 8000

# Frontend (cửa sổ khác)
cd frontend
npm install
npm run dev        # http://localhost:5173, proxy sang backend 8000
npm run build      # tạo frontend/dist   (backend tự tìm và phục vụ frontend/dist, không cần biến môi trường)
```

Đăng nhập bằng tài khoản dùng thử (mặc định `demo1`, `demo2`, `demo3`, mật khẩu `momo2026`, đổi bằng `DEMO_USERS`).

**Thử giao diện khi chưa có khóa DeepSeek:** `python scripts/dev_server.py 8000` (trong `backend/`, sau khi `npm run build`) chạy với LLM giả theo luật, chỉ hiểu vài mẫu câu. Không dùng cho sản phẩm thật.

Biến môi trường: xem `.env.example`. Cách dễ nhất: sao chép thành `.env` ở thư mục gốc dự án và điền `LLM_API_KEY`. Backend, script thử và bộ đánh giá tự đọc file này (biến đặt sẵn trong shell được ưu tiên). `.env` đã bị `.gitignore` và `.dockerignore` chặn.

## Kiểm thử

```powershell
cd backend;  .\.venv\Scripts\python -m pytest -q     # test backend (LLM giả, không gọi mạng)
cd frontend; npm test; npm run build                  # test logic và build, gồm kiểm tra kiểu TypeScript
```

Test giao diện thật bằng Chromium (LLM giả, không tốn chi phí) nằm trong `backend/tests/test_e2e_ui.py`. Cần `npm run build` trước và `python -m playwright install chromium` một lần, nếu thiếu thì test tự bỏ qua. Đặt `SCREENSHOT_DIR` để lưu ảnh chụp màn hình bản máy tính và điện thoại.

## Thử DeepSeek thật (cần khóa)

```powershell
cd backend
.\.venv\Scripts\python spike\deepseek_spike.py                       # chat, tool-calls kèm thinking, gửi ảnh
.\.venv\Scripts\python ..\eval\run_eval.py --estimate-only           # ước tính chi phí
.\.venv\Scripts\python ..\eval\run_eval.py --modes fast,deep         # đánh giá, ghi eval/results/latest.md
```

Ghi kết quả thử vào `docs/deepseek-spike.md`. Nếu gửi ảnh thất bại, xem mục "Ảnh" trong `docs/deepseek-spike.md`.

## Deploy

Một container: `docker build -t momo-travel .`. Image đã được build và chạy thử cục bộ (đăng nhập, chat thật, phục vụ giao diện, chạy bằng người dùng không phải root).

```powershell
docker run -d -p 8000:8000 `
  -e LLM_API_KEY="<khóa DeepSeek>" `
  -e DEMO_USERS="giamkhao:<mật khẩu từ 8 ký tự trở lên>" `
  -e ADMIN_TOKEN="<chuỗi ngẫu nhiên từ 16 ký tự>" `
  -v momo-data:/srv/backend/data `
  momo-travel
```

- Image đặt `APP_ENV=production`: **máy chủ từ chối khởi động** nếu thiếu `LLM_API_KEY`, còn dùng mật khẩu demo mặc định hoặc mật khẩu dưới 8 ký tự. Chạy local (`APP_ENV=development`) thì không bị chặn.
- Gắn volume vào `/srv/backend/data` để giữ đơn hàng, bộ nhớ và hội thoại khi deploy lại. Không gắn thì dữ liệu mất mỗi lần deploy (danh mục mô phỏng vẫn tự sinh lại).
- Cổng lấy từ `PORT`. Có `render.yaml` cho Render (chưa thử trên tài khoản thật).
- Một tiến trình, SQLite chế độ WAL: phù hợp vài chục người dùng đồng thời. Quy mô lớn hơn cần đổi sang PostgreSQL và chạy nhiều bản sao.

Thử tải với DeepSeek thật (tốn tiền, khoảng 0,003 USD mỗi lượt): `python scripts/load_test.py --sessions 9`. Kết quả đo ngày 24/11/2026: 9 phiên song song, mỗi phiên 3 lượt chat và 1 lần xác nhận đơn, 9/9 chạy hết luồng, lượt chat trung bình 4,2 giây, p95 5,8 giây.
## Đóng gói nộp bài

```powershell
pwsh scripts/make_submission_zip.ps1      # tạo momo-travel-assistant-source.zip, từ chối nếu thấy dấu hiệu lộ khóa
```

## Công nghệ và tài sản (khai báo cho bài nộp)

### Mốc thời gian (Điều 12.5)

- Ngày bắt đầu cuộc thi: **13/11/2026**.
- Commit đầu tiên của kho mã: **22/11/2026** (`git log --reverse`, commit `6a51ed5`).
- Số commit có ngày trước 13/11/2026: **0**, nên không có commit nào phải khai báo là tài sản có sẵn (Pre_Existing_Asset) theo mốc thời gian. Nếu sau này có commit trước 13/11/2026, các commit đó phải được ghi vào mục dưới.

### Tài sản có sẵn (Pre_Existing_Asset)

- Không có mã nguồn, mô hình hay bộ dữ liệu nào được phát triển trước cuộc thi cho cùng bài toán.
- Nền tảng sử dụng: các thư viện mã nguồn mở ở bảng dưới, dịch vụ DeepSeek API và dịch vụ Open-Meteo.

### Thư viện mã nguồn mở và giấy phép

| Thư viện | Khai báo tại | Giấy phép |
|---|---|---|
| FastAPI | `backend/requirements.txt` | MIT |
| Uvicorn (`uvicorn[standard]`) | `backend/requirements.txt` | BSD-3-Clause |
| openai (SDK Python) | `backend/requirements.txt` | Apache-2.0 |
| httpx | `backend/requirements.txt` | BSD-3-Clause |
| pytest | `backend/requirements-dev.txt` | MIT |
| jsonschema | `backend/requirements-dev.txt` | MIT |
| Hypothesis | `backend/requirements-dev.txt` | MPL-2.0 |
| Playwright (tùy chọn, test giao diện) | `backend/requirements-dev.txt` | Apache-2.0 |
| Pillow (tùy chọn, sinh ảnh đánh giá) | `backend/requirements-dev.txt` | MIT-CMU (HPND) |
| React | `frontend/package.json` | MIT |
| React DOM | `frontend/package.json` | MIT |
| Vite | `frontend/package.json` (dev) | MIT |
| @vitejs/plugin-react | `frontend/package.json` (dev) | MIT |
| TypeScript | `frontend/package.json` (dev) | Apache-2.0 |
| Vitest | `frontend/package.json` (dev) | MIT |
| @types/react, @types/react-dom | `frontend/package.json` (dev) | MIT |

Các gói phụ thuộc gián tiếp giữ giấy phép riêng của chúng, đều là giấy phép mã nguồn mở cho phép dùng lại.

### Công cụ AI

- **Khi chạy sản phẩm:** DeepSeek API (`deepseek-flash`) xử lý hội thoại, gọi công cụ và đọc ảnh người dùng gửi. Dịch vụ nhận nội dung chat (văn bản và ảnh) do người dùng nhập, không nhận dữ liệu cá nhân nào khác. Giao diện hiển thị thông báo này cho người dùng.
- **Khi phát triển:** trợ lý lập trình AI Kiro, dùng để viết, rà soát mã, kiểm thử và tài liệu. Nhóm đọc lại và chịu trách nhiệm về mọi đầu ra.

### Dịch vụ bên ngoài và ghi nguồn

- **Open-Meteo** (thời tiết, không cần khóa): dữ liệu thời tiết do [Open-Meteo.com](https://open-meteo.com/) cung cấp theo giấy phép [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Chỉ gửi tọa độ địa điểm và ngày cần xem.
- **DeepSeek API**: dùng theo điều khoản dịch vụ của DeepSeek. Khóa API chỉ nằm trong biến môi trường, không có trong mã nguồn hay gói nộp.
- **Deep link:** liên kết "Mở trang đối tác để tìm kiếm thật" dẫn tới trang tìm kiếm công khai, điền sẵn truy vấn, không tự động hóa thao tác trên trang đó.

### Dữ liệu mô phỏng và thanh toán mô phỏng

**Toàn bộ dữ liệu danh mục (vé giải trí, di chuyển, lưu trú, tour) là dữ liệu mô phỏng (Synthetic_Data), do mã của nhóm sinh ra, không sao chép hay thu thập từ nguồn bên ngoài. Tên thương hiệu, sự kiện, nghệ sĩ, khách sạn và tên điểm tham quan trong dữ liệu là hư cấu. Thanh toán là mô phỏng: không có giao dịch tiền thật, trợ lý chỉ tạo đơn nháp và người dùng tự xác nhận trên trang mô phỏng.** Tên "MoMo" chỉ xuất hiện để nêu đơn vị tổ chức (MoMo TechDay 2026).

### Bảng tài sản dữ liệu (Data_Asset)

Cơ sở pháp lý: Synthetic_Data (dữ liệu mô phỏng do nhóm tạo) hoặc public data (dữ liệu công khai).

| Tài sản dữ liệu | Nguồn | Phạm vi sử dụng | Cơ sở pháp lý |
|---|---|---|---|
| `backend/app/seed.py` | Mã nhóm viết, sinh danh mục vé, chuyến, lưu trú, tour bằng thuật toán | Tìm kiếm, so sánh, đặt đơn nháp trong sản phẩm và test | Synthetic_Data |
| `backend/app/samples.py` | Nhóm tự soạn câu hỏi mẫu | Nút bấm thử cho giám khảo, cache câu trả lời | Synthetic_Data |
| `backend/app/scamcheck.py` | Nhóm tự soạn bộ luật. Thương hiệu và tên miền chính thức là hư cấu (miền `.example`) | Chức năng kiểm tra lừa đảo | Synthetic_Data |
| `backend/app/deeplinks.py` | Nhóm tự soạn. Chỉ chứa mã sân bay công cộng và mẫu URL tìm kiếm công khai | Sinh deep link tìm kiếm | Synthetic_Data (mã sân bay: public data) |
| `backend/app/catalog.py` | Mã nhóm viết, lớp truy vấn trên danh mục sinh từ `seed.py` | Truy vấn danh mục | Synthetic_Data |
| `eval/*.jsonl` | Nhóm tự soạn ca đánh giá. Giá trị kỳ vọng khớp danh mục mô phỏng | Chấm điểm agent, đánh giá luật chống lừa đảo | Synthetic_Data |
| `eval/images/*` | Nhóm sinh bằng `eval/make_images.py`, nội dung hư cấu | Ca đánh giá đa phương thức | Synthetic_Data |
| `contracts/examples/*` | Nhóm tự soạn, minh họa schema bằng dữ liệu hư cấu | Tài liệu hợp đồng dữ liệu và test schema | Synthetic_Data |
| `docs/*` | Nhóm tự viết (hướng dẫn, dàn ý slide, kịch bản video, kết quả thử DeepSeek) | Tài liệu nộp bài | Synthetic_Data (nội dung do nhóm viết) |
| `backend/data/*.db` | Sinh khi chạy sản phẩm: danh mục mô phỏng, tài khoản dùng thử, đơn và hội thoại thử. Không nằm trong git (`.gitignore`) và không đưa vào gói nộp | CSDL cục bộ khi phát triển và thử tải | Synthetic_Data (không chứa dữ liệu cá nhân thật) |
| Dữ liệu thời tiết Open-Meteo (lúc chạy) | Open-Meteo API | Công cụ thời tiết | Public data, CC BY 4.0 |

### Công nghệ

Python, FastAPI, Uvicorn, SDK `openai` (trỏ về DeepSeek), httpx, SQLite; React, Vite, TypeScript, Vitest. Danh sách địa điểm tham quan là danh sách tuyển chọn hư cấu, tọa độ gần đúng.

### Kiểm tra quy tắc

```powershell
backend\.venv\Scripts\python backend\scripts\rule_check.py   # thoát mã 0 nếu không có tên thật ngoài danh sách cho phép
```

## Đo cache hit của DeepSeek

```powershell
cd backend
.\.venv\Scripts\python scripts\cache_probe.py     # vài cent, in prompt_cache_hit_tokens của từng yêu cầu
```
