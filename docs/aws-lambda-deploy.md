# Deploy MOMO lên AWS để BTC dùng thử

Tài liệu này hướng dẫn triển khai bản demo bằng Lambda, API Gateway REST API và PostgreSQL riêng trong VPC. Template ở [`deploy/aws/template.yaml`](../deploy/aws/template.yaml) chỉ tạo Lambda và API Gateway; template không tạo IAM role, VPC, NAT Gateway, RDS hay ECR repository.

## Kiến trúc và giới hạn

- Lambda chạy FastAPI và frontend trong image riêng được build từ `Dockerfile.lambda`.
- Lambda kết nối tới PostgreSQL private trong cùng VPC. Dữ liệu không nằm ở `/tmp` của Lambda.
- API Gateway là Regional REST API với Lambda proxy response streaming để giữ luồng SSE của `/chat`. Template không tạo Function URL. Lambda Function URL không hỗ trợ response streaming khi function gắn VPC; API Gateway REST hỗ trợ stream cho proxy integration và SSE. Xem [AWS Lambda response streaming](https://docs.aws.amazon.com/lambda/latest/dg/configuration-response-streaming.html) và [API Gateway response transfer mode](https://docs.aws.amazon.com/apigateway/latest/developerguide/response-transfer-mode.html).
- Lambda Web Adapter đóng gói ứng dụng HTTP hiện tại và response stream; cấu hình template/image phải cùng dùng `response_stream`. Xem [AWS Lambda Web Adapter](https://aws.github.io/aws-lambda-web-adapter/).
- API Gateway dùng stage `/prod/`. Image Lambda build frontend với base path `/prod/`, và Lambda Web Adapter bỏ prefix `/prod` trước khi chuyển request cho FastAPI. Mở nguyên `ApiUrl` có hậu tố `/prod/`; không bỏ stage khỏi URL.
- Giá/tồn kho trong catalog và đơn hàng vẫn là dữ liệu mô phỏng. Ở `CATALOG_MODE=live`, MOMO dùng Tavily để khám phá nguồn web và chặn luồng catalog/đơn mô phỏng; kết quả tìm kiếm không xác nhận giá hay chỗ còn trống. MOMO không đặt, giữ chỗ hoặc thanh toán thật. Người dùng tự mở website đối tác để tiếp tục.
- Role BTC cấp có quyền Bedrock nhưng bản code hiện tại vẫn gọi DeepSeek qua API tương thích OpenAI; quyền Bedrock không tự chuyển ứng dụng sang Nova/Titan. Tìm kiếm web dùng Tavily, thời tiết dùng Open-Meteo.

## Điều kiện cần có trước khi triển khai

### 1. Database PostgreSQL

Tạo hoặc dùng một database PostgreSQL có sẵn trong AWS, cùng Region và VPC với Lambda. Giữ database private, không bật public access. Dùng subnet group riêng ở ít nhất hai Availability Zone nếu tạo RDS mới.

Tạo database/schema và tài khoản ứng dụng riêng. Tài khoản trong DSN cần quyền tạo và cập nhật các bảng MOMO trong schema mặc định, vì ứng dụng khởi tạo schema và áp dụng migration tương thích khi khởi động. Không dùng tài khoản master của RDS cho ứng dụng nếu có thể tránh.

Security group của database chỉ nên cho inbound TCP `5432` từ security group của Lambda. Không mở `5432` ra `0.0.0.0/0`.

### 2. VPC và kết nối ra ngoài

Chọn các private subnet cùng VPC với database và security group riêng cho Lambda. Lambda cần:

- Outbound TCP `5432` tới security group của database.
- Outbound HTTPS `443` qua NAT hoặc một đường ra Internet có sẵn để gọi DeepSeek, Tavily và Open-Meteo.

Gắn Lambda vào VPC không tự cấp đường Internet. Tham số `OutboundInternetPath` trong template chỉ lưu mã nhận diện/ghi nhận đường ra hiện có; nó không tạo NAT, không sửa route table và không xác thực kết nối. Nếu subnet không có đường ra, các tích hợp API bên ngoài sẽ lỗi; khi đó không được xem chat/tìm kiếm live là hoạt động đầy đủ.

### 3. Role Lambda do BTC cấp

Khi triển khai, dùng ARN của role có sẵn `hackathon-bedrock-lambda` trong tham số `ExistingExecutionRoleArn` (role có thể nằm dưới IAM path). Không chọn “Create a new role” và không tạo role khác.

BTC đã xác nhận role này có quyền CloudWatch Logs và Bedrock, nhưng chưa xác nhận quyền VPC. Lambda gắn vào VPC cần các quyền EC2 ENI `ec2:CreateNetworkInterface`, `ec2:DescribeNetworkInterfaces`, `ec2:DescribeSubnets`, `ec2:DeleteNetworkInterface`, `ec2:AssignPrivateIpAddresses` và `ec2:UnassignPrivateIpAddresses`; AWS mô tả các quyền này trong [hướng dẫn Lambda truy cập VPC](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html). Nếu chưa có, nhờ BTC bổ sung quyền cần thiết vào **role đã có** trước khi deploy. Không tự chỉnh role.

Quyền của IAM user `Hackathon-068` để triển khai stack chưa được xác minh. SAM/CloudFormation có thể cần quyền quản lý stack, Lambda create/update/configuration và `lambda:AddPermission`, API Gateway REST API, ECR image push, đọc thông tin VPC/subnet/security group, cùng `iam:PassRole` giới hạn tới role BTC cấp. Nếu muốn tự tạo database thì cần thêm quyền RDS. Lỗi quyền cần gửi BTC kiểm tra; `iam:ListPolicies` không cần cho luồng này.

### 4. Secrets và cấu hình

Template nhận DSN database, khóa LLM, khóa Tavily và danh sách tài khoản demo qua tham số `NoEcho`; không có giá trị secret mặc định. Role hiện được mô tả chưa có quyền đọc Secrets Manager nên template không gọi Secrets Manager khi chạy.

`NoEcho` che giá trị trong phần lớn thông tin stack của CloudFormation, nhưng không biến biến môi trường Lambda thành kho bí mật: người có quyền đọc cấu hình function có thể thấy chúng. AWS cũng lưu ý `NoEcho` không che giá trị khỏi mọi vị trí hoặc mọi dịch vụ; xem [CloudFormation NoEcho](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/parameters-section-structure.html). Giới hạn quyền xem cấu hình Lambda, không ghi secret vào log/metadata/output, không lưu tham số guided vào `samconfig.toml`, và tuyệt đối không đưa `.env` vào Git.

`DEMO_USERS` phải có dạng `user:mật-khẩu,user2:mật-khẩu2`, dùng mật khẩu riêng đủ mạnh (từ 8 ký tự trở lên, không dùng mật khẩu mặc định). `WEB_SEARCH_DOMAINS` là danh sách domain được phép, phân cách bằng dấu phẩy. App production yêu cầu `LLM_API_KEY`, `WEB_SEARCH_API_KEY`, domain allowlist và tài khoản demo mạnh.

## Triển khai

Ví dụ dưới đây dùng PowerShell và Region `us-east-1`; hãy dùng cùng Region cho ECR, Lambda, API Gateway và RDS. Không chạy các lệnh này trước khi xác nhận quyền và chi phí với BTC.

### Bước 1: Chuẩn bị ECR và đẩy image

Cài Docker Desktop, AWS CLI và AWS SAM CLI trên máy triển khai. Đăng nhập AWS CLI bằng tài khoản BTC cấp. Tạo repository ECR `momo-live` nếu chưa có; bước này cần quyền ECR. Sau đó tại thư mục gốc repository:

```powershell
$Region = "us-east-1"
$AccountId = aws sts get-caller-identity --query Account --output text
$Repository = "momo-live"
$Registry = "${AccountId}.dkr.ecr.${Region}.amazonaws.com"
$ImageUri = "${Registry}/${Repository}:live"

aws ecr create-repository --repository-name $Repository --region $Region
aws ecr get-login-password --region $Region | docker login --username AWS --password-stdin $Registry
docker build --platform linux/amd64 -f Dockerfile.lambda -t $ImageUri .
docker push $ImageUri
```

Nếu repository đã có, bỏ qua lệnh `create-repository`. Nếu thiếu quyền ECR, nhờ BTC tạo repository/cấp quyền rồi dùng URI image được cấp. Image này chứa frontend đã build, FastAPI, PostgreSQL driver và Lambda Web Adapter; Dockerfile Render hiện tại vẫn riêng.

### Bước 2: Kiểm tra template

```powershell
sam validate --lint --template-file deploy/aws/template.yaml
```

SAM CLI chưa được xác minh trong tài khoản BTC. Nếu validate báo lỗi, dừng lại và xử lý template trước khi tạo stack.

### Bước 3: Tạo Lambda và API Gateway

```powershell
sam deploy --guided --template-file deploy/aws/template.yaml
```

Nhập các giá trị theo prompt:

| Tham số | Giá trị cần chuẩn bị |
| --- | --- |
| `ExistingExecutionRoleArn` | ARN role `hackathon-bedrock-lambda` do BTC cung cấp |
| `ContainerImageUri` | ECR image URI đã push |
| `PrivateSubnetIds` | Ít nhất hai private subnet của VPC có database và đường NAT/outbound |
| `LambdaSecurityGroupIds` | Security group của Lambda |
| `OutboundInternetPath` | Mã nhận diện NAT/đường ra đã có; chỉ ghi nhận, không cấu hình route |
| `DatabaseDsn` | `postgresql://user:password@host:5432/database?sslmode=require`; URL-encode user/password nếu có ký tự đặc biệt |
| `LlmApiKey`, `WebSearchApiKey` | Nhập tại prompt tương ứng; không đặt trong lệnh shell |
| `DemoUsers` | Tài khoản/mật khẩu demo riêng, đủ mạnh |
| `WebSearchDomains` | Allowlist domain HTTPS phù hợp với demo |

Giữ `LambdaReservedConcurrency=1` lúc live test đầu tiên. Giá trị này giới hạn số request chạy đồng thời, giúp giảm khả năng vượt ngưỡng chi phí do nhiều request cạnh tranh, đổi lại sẽ giới hạn throughput và các request đồng thời có thể phải chờ/bị throttle. Ngưỡng chi phí là ngưỡng mềm: một request agent nhiều bước vẫn có thể vượt ngưỡng trước khi usage được ghi nhận.

Khi SAM hỏi có lưu tham số vào file cấu hình, chọn **No** để tránh lưu thông tin nhạy cảm trong `samconfig.toml`. Không truyền mật khẩu hoặc API key trực tiếp qua `--parameter-overrides`, vì chúng có thể nằm trong shell history hoặc log terminal. Tham số `NoEcho` chỉ che hiển thị CloudFormation ở những vị trí AWS hỗ trợ.

Template không tạo IAM role. Không chấp nhận yêu cầu tạo role mới; nếu deploy cần `iam:PassRole` hoặc quyền API Gateway/Lambda/ECR/VPC khác, gửi lỗi quyền cho BTC.

## Kiểm tra sau deploy

Lấy `ApiUrl` trong Outputs của CloudFormation. Template cũng trả `LambdaFunctionName`. Thực hiện theo thứ tự:

1. Mở nguyên `ApiUrl` trong trình duyệt (đầu ra đã có `/prod/`); trang MOMO và các asset/API phải cùng nằm dưới stage đó. Kiểm tra `GET <ApiUrl-without-final-slash>/health` trả HTTP 200 và JSON `{"status":"ok"}`. Với PowerShell có thể dùng:

   ```powershell
   $ApiUrl = "<ApiUrl output, including /prod/>"
   $HealthUrl = "$($ApiUrl.TrimEnd('/'))/health"
   Invoke-RestMethod -Uri $HealthUrl
   ```

   Vite base path và `AWS_LWA_REMOVE_BASE_PATH=/prod` hiện được cố định cho stage `prod`. Nếu đổi tên stage, phải build lại frontend với base path mới và cập nhật cấu hình LWA tương ứng.
2. Đăng nhập bằng tài khoản trong `DemoUsers`, gửi một câu hỏi chat ngắn. Trong trình duyệt, câu trả lời phải hiển thị dần theo sự kiện SSE, không đợi toàn bộ câu trả lời mới hiện.
3. Thử một tìm kiếm web thuộc domain allowlist. Kiểm tra giao diện giữ nguồn/link và ghi rõ giá quan sát chưa xác minh, tồn kho chưa xác nhận. Đây là khám phá web; không phải báo giá hay đặt vé live.
4. Dùng tính năng bộ nhớ/hội thoại nếu có dữ liệu cần lưu, reload trang và kiểm tra dữ liệu còn. Có thể deploy lại một image mới để kiểm tra dữ liệu còn qua vòng đời Lambda; database ở RDS ngoài stack Lambda/API.
5. Xác nhận lại ranh giới demo: live mode không tạo đơn mô phỏng; không có luồng đặt/giữ chỗ/thanh toán thật. Không dùng seeded cinema để tạo đơn; phim được dẫn tới `#/cinema` và website rạp chính thức.

Không kiểm tra SSE chỉ bằng nút Test của Lambda Console: AWS hiển thị response streaming như response đã buffer trong giao diện này. Hãy kiểm tra qua URL API Gateway/trình duyệt hoặc `curl --no-buffer`.

## Chi phí và dọn dẹp

AWS sẽ tính phí theo tài nguyên/Region: RDS và storage/backup, NAT Gateway và traffic, Lambda duration/concurrency, API Gateway request/response streaming, ECR storage và lưu lượng Internet. Lambda concurrency mặc định 1 có tradeoff throughput đã nêu ở trên. Không có con số giá cố định trong tài liệu này; kiểm tra AWS Pricing Calculator/Cost Explorer và đặt budget/alert trước khi live test. Nếu tài khoản BTC chặn phần Billing, nhờ BTC theo dõi chi phí.

Khi kết thúc test, trước hết sao lưu dữ liệu cần giữ. Xóa stack Lambda/API bằng SAM:

```powershell
sam delete --stack-name <stack-name> --region $Region
```

Sau đó, xóa image repository nếu repository đó chỉ dùng cho demo này:

```powershell
aws ecr delete-repository --repository-name momo-live --force --region $Region
```

Template không tạo hoặc quản lý database, NAT hay VPC. Nếu đội tự tạo PostgreSQL riêng cho demo và muốn xóa, sao lưu trước rồi xóa database theo quy trình AWS; chỉ dọn các tài nguyên mà đội tự tạo và chắc chắn không dùng chung. Không xóa tài nguyên VPC/NAT do BTC hoặc đội khác quản lý.

## Tài liệu AWS

- [Lambda response streaming và giới hạn VPC/Function URL](https://docs.aws.amazon.com/lambda/latest/dg/configuration-response-streaming.html)
- [API Gateway REST API response streaming](https://docs.aws.amazon.com/apigateway/latest/developerguide/response-transfer-mode.html)
- [SAM `ResponseTransferMode` cho API event](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-property-function-api.html)
- [Quyền execution role khi Lambda gắn VPC](https://docs.aws.amazon.com/lambda/latest/dg/configuration-vpc.html)
- [CloudFormation `NoEcho`](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/parameters-section-structure.html)
- [AWS Lambda Web Adapter](https://aws.github.io/aws-lambda-web-adapter/)
