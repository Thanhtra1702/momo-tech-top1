# Triển khai AWS của Trợ lý Mua An Toàn

Tài liệu bàn giao cho đội GPT - Sponor. Cấu hình bên dưới mô tả bản giám khảo đã triển khai thành công ngày 29/11/2026. Có thể đưa file này cùng các file ở mục **Mã nguồn cần đọc** cho AI để phân tích kiến trúc hoặc giúp xử lý sự cố.

## Đường đi của một yêu cầu

```mermaid
flowchart LR
    User[Trình duyệt] -->|HTTPS| Caddy[Caddy trên EC2]
    Caddy -->|127.0.0.1:8000| Web[React và FastAPI trong Docker]
    Web -->|IAM SigV4 từ instance profile| Runtime[AgentCore Runtime]
    Runtime -->|Bedrock ConverseStream| Nova[Amazon Nova Lite]
    Web --> DB[(SQLite trên volume momo-data)]
    S3[(S3 lưu ZIP mã Runtime)] --> Runtime
```

| Thành phần | Cấu hình đã dùng |
| --- | --- |
| Region | `us-east-1` cho EC2, S3, AgentCore và Bedrock |
| Máy chủ | EC2 `t3a.small`, Amazon Linux 2023 x86_64, IMDSv2 với hop limit `2`, instance profile `hackathon-bedrock-ec2` |
| HTTPS | Container `momo-https` chạy Caddy với host networking. Cổng 80/443 nhận kết nối công khai. Caddy dùng chứng chỉ Let’s Encrypt cho IP, profile `shortlived`, rồi proxy tới `127.0.0.1:8000`. Cổng 22 chỉ mở cho IP quản trị được cấp quyền. |
| App | Container `momo-app`, image `momo-app:nova`. Docker build React rồi đóng gói cùng FastAPI. Docker volume `momo-data` lưu SQLite ở `/srv/backend/data`. |
| Runtime | Runtime `momo_smoke` được tạo để thử hạ tầng và sau đó cập nhật thành Runtime gọi Nova của app. Endpoint `DEFAULT`, HTTP, network mode `PUBLIC`, xác thực IAM, Python 3.12, entry point `main.py`. Timeout phiên rảnh 60 giây, tuổi thọ tối đa 600 giây. |
| Mô hình | `amazon.nova-lite-v1:0`. Runtime ưu tiên `ConverseStream`, rơi về `Converse` nếu role thiếu quyền streaming. |
| Công cụ và dữ liệu | FastAPI chạy công cụ nghiệp vụ, tính giá, kiểm tra rủi ro và thực thi điều kiện xác nhận. Nova xử lý hội thoại, ảnh và nhận định bổ sung. Danh mục và thanh toán mô phỏng. Nguồn cảnh báo công khai được chọn theo tín hiệu, còn AgentCore Web Search chỉ được thử riêng. |

Bản giám khảo dùng `LLM_PROVIDER=nova`, `AGENTCORE_REGION=us-east-1` và `AGENTCORE_RUNTIME_ARN`. Tệp `~/momo-aws.env` trên EC2 chứa cấu hình tài khoản demo và có thể chứa `ADMIN_TOKEN`. Không chép nội dung tệp này, khóa SSH, token hay mật khẩu vào repo hoặc vào prompt gửi AI.

## IAM và tài nguyên đã tạo sẵn

- `hackathon-bedrock-ec2` là role phía gọi. Lần thử từ EC2 ban đầu bị `AccessDeniedException`. Nhóm đã cấp `bedrock-agentcore:InvokeAgentRuntime` cho role này bằng resource policy trên ARN của Runtime và ARN của endpoint `DEFAULT`. Sau đó gọi Runtime từ EC2 thành công.
- `hackathon-bedrock-agentcore` là execution role của Runtime. Role này cần đọc gói từ S3 và gọi Bedrock. `bedrock:InvokeModelWithResponseStream` phục vụ streaming. `bedrock:InvokeModel` phục vụ `Converse`.
- Người triển khai dùng phiên AWS đã đăng nhập, quyền gọi AWS CLI và khóa SSH của EC2 đã cấp. Khi đổi phiên CloudShell, kiểm tra IP nguồn và rule cổng 22 trước. Script trong repo cập nhật hạ tầng đã có. Nếu dựng môi trường mới, cần tạo trước bucket S3, EC2, security group, HTTPS proxy, các role và một Runtime tương ứng.

## Cập nhật bản đã triển khai

Lấy tên bucket, ARN Runtime, ARN execution role, đường dẫn khóa SSH và IP EC2 từ môi trường AWS được cấp quyền. ARN Runtime và ARN role là hai giá trị khác nhau. Các lệnh dưới đây chạy trong Bash tại gốc repo với Python 3.12, `pip`, `zip`, `unzip` và Git. `git archive HEAD` lấy mã từ commit hiện tại.

```bash
release=$(mktemp -d)
mkdir "$release/runtime"
python3.12 -m pip install \
  --platform manylinux2014_aarch64 --implementation cp \
  --python-version 3.12 --abi cp312 --only-binary=:all: --no-compile \
  --target "$release/runtime" -r backend/agentcore/requirements.txt
cp backend/agentcore/main.py "$release/runtime/main.py"
(cd "$release/runtime" && zip -qr "$release/runtime.zip" . \
  -x '*/__pycache__/*' '__pycache__/*' '*.pyc' '*.pyo')
unzip -tq "$release/runtime.zip"
unzip -Z1 "$release/runtime.zip" | grep -x 'main.py'
git archive --format=tar.gz -o "$release/app.tar.gz" HEAD \
  Dockerfile .dockerignore backend/app backend/requirements.txt frontend
cp scripts/deploy_nova_demo.sh "$release/deploy.sh"
```

Chuyển `deploy.sh`, `app.tar.gz` và `runtime.zip` vào cùng một thư mục trong CloudShell. Sau khi khai báo năm biến từ tài nguyên đã xác minh, kiểm tra kết nối rồi chạy script:

```bash
ssh -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=10 \
  -i "$SSH_KEY" "ec2-user@$EC2_IP" 'echo SSH_OK'

bash ./deploy.sh "$BUCKET" "$RUNTIME_ARN" "$ROLE_ARN" "$SSH_KEY" "$EC2_IP"
```

Script tải mã lên `momo-nova/runtime-<checksum>.zip`, cập nhật Runtime và đợi `READY`. Sau đó nó build image trên EC2, mở app thử ở `127.0.0.1:8001`, thử đăng nhập và gửi tin nhắn mẫu để xác nhận Nova trả kết quả `check_scam` với nguồn MoMo và Bộ Công an. Chỉ sau khi bài thử qua, script mới chuyển container public sang image mới và gắn lại volume `momo-data`. Dòng cuối cần thấy là `Public demo uses Nova`.

## Kiểm tra và xử lý lỗi

```bash
curl -fsS "https://$EC2_IP/health"
curl -fsS "https://$EC2_IP/samples" | jq -e '.model_provider == "nova"'
aws bedrock-agentcore-control get-agent-runtime --region us-east-1 \
  --agent-runtime-id "${RUNTIME_ARN##*/}" \
  --query '{status:status,reason:failureReason}' --output json
```

| Triệu chứng | Nơi kiểm tra |
| --- | --- |
| Script trở về dấu nhắc ngay và thiếu log | Kiểm tra năm biến và các tệp `runtime.zip`, `app.tar.gz`, khóa SSH. Script có kiểm tra tệp đầu vào trước khi in log. |
| `Connection timed out` ở cổng 22 | So sánh IP nguồn của phiên CloudShell hiện tại với rule SSH trên security group gắn với EC2. Nếu cần, bổ sung đúng IP `/32`. |
| `CREATE_FAILED` hoặc `UPDATE_FAILED` báo cache Python | ZIP cần `main.py` ở gốc, dependencies Linux ARM64/Python 3.12, không có `__pycache__`, `.pyc` hay `.pyo`. Kiến trúc EC2 có thể khác kiến trúc của Runtime. |
| EC2 gọi Runtime bị `AccessDeniedException` | Xác nhận app lấy đúng instance profile. Đọc cả policy của Runtime và endpoint `DEFAULT`. Giữ các statement hiện có khi chỉnh policy. |
| Bài thử đăng nhập hoặc chat thất bại | Đọc log canary và dòng `Canary events`. HTTP 200 của endpoint chat chưa đủ vì lỗi có thể xuất hiện trong luồng SSE. |
| App public trả `/health` nhưng `/samples` thiếu Nova | Có thể container public vẫn chạy bản trước. Xem image và log của `momo-app`. |

Sau khi chuyển bản, thử một tin nhắn yêu cầu OTP trên bản public, kiểm tra thẻ rủi ro và hai nguồn, rồi mở đơn nháp để kiểm tra điều kiện xác nhận. Script chỉ tự khôi phục container cũ khi bản cũ có nhãn triển khai AWS và bước health check sau chuyển bản thất bại. Phiên bản Runtime không tự quay lui cùng container.

## Mã nguồn cần đọc

- [scripts/deploy_nova_demo.sh](../scripts/deploy_nova_demo.sh) cập nhật Runtime và chuyển container trên EC2.
- [Dockerfile](../Dockerfile) build frontend và backend thành một image.
- [backend/app/llm/nova.py](../backend/app/llm/nova.py) chuyển yêu cầu chat và gọi Runtime bằng boto3.
- [backend/agentcore/main.py](../backend/agentcore/main.py) gọi Bedrock Nova Lite và chuyển tiếp sự kiện phản hồi.
- [backend/app/agent.py](../backend/app/agent.py), [backend/app/tools.py](../backend/app/tools.py) và [backend/app/orders.py](../backend/app/orders.py) xử lý công cụ, thẻ cảnh báo và xác nhận đơn.
- [eval/README.md](../eval/README.md) mô tả phép đo trên bản Nova và kết quả 40 ca.

Tài liệu AWS liên quan: [Xử lý lỗi direct code deployment](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-code-deploy-common-issues.html) và [Resource-based policies của AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/resource-based-policies.html).
