#!/usr/bin/env bash
# Run from CloudShell using the release archive for the existing EC2 demo.
set -euo pipefail

if [[ $# != 5 ]]; then
  echo "Usage: $0 BUCKET RUNTIME_ARN RUNTIME_ROLE_ARN SSH_KEY EC2_IP" >&2
  exit 2
fi

bucket=$1
runtime_arn=$2
role_arn=$3
ssh_key=$4
ec2_ip=$5
runtime_id=${runtime_arn##*/}
release_dir=$(cd -- "$(dirname -- "$0")" && pwd)
runtime_zip="$release_dir/runtime.zip"
app_archive="$release_dir/app.tar.gz"
aws_region=us-east-1

test -s "$runtime_zip"
test -s "$app_archive"
test -s "$ssh_key"
target="ec2-user@$ec2_ip"
ssh_cmd=(ssh -o BatchMode=yes -o IdentitiesOnly=yes -i "$ssh_key" "$target")

aws_env_ready=$("${ssh_cmd[@]}" 'umask 077
  if [ ! -s "$HOME/momo-aws.env" ] && [ -f "$HOME/momo-app.env" ]; then
    grep -E "^(DEMO_USERS|ADMIN_TOKEN)=" "$HOME/momo-app.env" > "$HOME/momo-aws.env" || true
  fi
  if grep -qs "^DEMO_USERS=." "$HOME/momo-aws.env"; then echo ready; fi')
if [[ "$aws_env_ready" != ready ]]; then
  read -rsp 'Mật khẩu mới của tài khoản giamkhao: ' demo_password
  printf '\n'
  if [[ ${#demo_password} -lt 8 || "$demo_password" == *,* ]]; then
    echo "Mật khẩu cần ít nhất 8 ký tự và không có dấu phẩy." >&2
    exit 1
  fi
  printf 'DEMO_USERS=giamkhao:%s\n' "$demo_password" \
    | "${ssh_cmd[@]}" 'umask 077; cat > "$HOME/momo-aws.env"'
  unset demo_password
fi

echo "Updating AgentCore Runtime"
checksum=$(sha256sum "$runtime_zip" | cut -c 1-16)
key="momo-nova/runtime-$checksum.zip"
aws s3 cp "$runtime_zip" "s3://$bucket/$key" --region "$aws_region"
artifact=$(jq -cn --arg bucket "$bucket" --arg key "$key" \
  '{codeConfiguration:{code:{s3:{bucket:$bucket,prefix:$key}},runtime:"PYTHON_3_12",entryPoint:["main.py"]}}')
aws bedrock-agentcore-control update-agent-runtime --region "$aws_region" \
  --agent-runtime-id "$runtime_id" --role-arn "$role_arn" \
  --agent-runtime-artifact "$artifact" \
  --network-configuration networkMode=PUBLIC \
  --protocol-configuration serverProtocol=HTTP \
  --lifecycle-configuration idleRuntimeSessionTimeout=60,maxLifetime=600 \
  --query status --output text

status=""
for attempt in {1..48}; do
  status=$(aws bedrock-agentcore-control get-agent-runtime --region "$aws_region" \
    --agent-runtime-id "$runtime_id" --query status --output text)
  case "$status" in
    READY) break ;;
    CREATING|UPDATING) sleep 5 ;;
    *) aws bedrock-agentcore-control get-agent-runtime --region "$aws_region" \
         --agent-runtime-id "$runtime_id" --query '{status:status,reason:failureReason}' --output json
       exit 1 ;;
  esac
done
if [[ "$status" != READY ]]; then
  echo "Runtime readiness timed out: $status" >&2
  exit 1
fi

echo "Building and testing the Nova app on EC2"
scp -o BatchMode=yes -o IdentitiesOnly=yes -i "$ssh_key" "$app_archive" "$target:momo-nova-app.tar.gz"
"${ssh_cmd[@]}" bash -s -- "$runtime_arn" <<'REMOTE'
set -euo pipefail
runtime_arn=$1
build_dir=$(mktemp -d)
tar -xzf "$HOME/momo-nova-app.tar.gz" -C "$build_dir"
sudo docker build -t momo-app:nova "$build_dir"

nova_env=(--env-file "$HOME/momo-aws.env" -e LLM_PROVIDER=nova -e LLM_API_KEY=
  -e DAILY_COST_CAP_USD=0.50 -e USER_DAILY_COST_CAP_USD=0.25
  -e AGENTCORE_REGION=us-east-1 -e "AGENTCORE_RUNTIME_ARN=$runtime_arn")

canary=$(sudo docker run -d --rm "${nova_env[@]}" -p 127.0.0.1:8001:8000 momo-app:nova)
stop_canary() {
  local status=$?
  if (( status != 0 )); then
    sudo docker logs --tail 40 "$canary" >&2 || true
  fi
  sudo docker stop "$canary" >/dev/null 2>&1 || true
}
trap stop_canary EXIT
curl -fsS --retry 5 --retry-all-errors --retry-delay 2 --max-time 5 http://127.0.0.1:8001/health
python3 - <<'PY'
import json
import urllib.request
import uuid
from pathlib import Path

base = "http://127.0.0.1:8001"
with urllib.request.urlopen(base + "/samples", timeout=10) as response:
    if json.load(response).get("model_provider") != "nova":
        raise SystemExit("The build did not select Nova")

users_line = next(line for line in (Path.home() / "momo-aws.env").read_text().splitlines()
                  if line.startswith("DEMO_USERS="))
users = dict(user.split(":", 1) for user in users_line.partition("=")[2].split(","))
username, password = next(iter(users.items()))

def post(path, payload, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    return urllib.request.urlopen(
        urllib.request.Request(base + path, json.dumps(payload).encode(), headers), timeout=120
    )

with post("/auth/login", {"username": username, "password": password}) as response:
    token = json.load(response)["token"]
with post("/chat", {
    "message": 'Kiểm tra tin nhắn người bán: "Em là nhân viên MoMo. Chuyển khoản trước vào STK cá nhân để giữ hai vé concert, rồi gửi mã OTP để xác minh."',
    "mode": "fast",
    "session_id": uuid.uuid4().hex,
}, token) as response:
    events = [json.loads(line[5:]) for line in response if line.startswith(b"data:")]

if not any(e["type"] == "done" and e.get("usage", {}).get("prompt_tokens", 0) > 0 for e in events):
    raise SystemExit("Nova chat did not complete")
if any(e["type"] == "error" for e in events) or not any(
    e["type"] == "tool_status" and e["tool"] == "check_scam" and e["status"] == "done" for e in events
):
    print("Canary events:", [(e["type"], e.get("tool"), e.get("status")) for e in events])
    raise SystemExit("Nova did not run the check_scam tool successfully")
references = {source["publisher"] for event in events if event["type"] == "ui_block"
              for source in event["block"].get("references", [])}
if not {"Trung tâm trợ giúp MoMo", "Bộ Công an"}.issubset(references):
    raise SystemExit("Risk report did not include the expected official references")
print("Nova chat, check_scam and official references passed from EC2")
PY
sudo docker stop "$canary" >/dev/null
trap - EXIT

backup=""
if sudo docker inspect momo-app >/dev/null 2>&1; then
  backup="momo-app-before-nova-$(date +%s)"
  sudo docker rename momo-app "$backup"
  if ! sudo docker stop "$backup" >/dev/null; then
    sudo docker rename "$backup" momo-app
    exit 1
  fi
fi
if sudo docker run -d --name momo-app --restart unless-stopped --label momo.contest=aws "${nova_env[@]}" \
    -p 127.0.0.1:8000:8000 -v momo-data:/srv/backend/data momo-app:nova \
    && curl -fsS --retry 5 --retry-all-errors --retry-delay 2 --max-time 5 http://127.0.0.1:8000/health; then
  printf '\nNova is running.\n'
else
  sudo docker logs --tail 25 momo-app >&2 || true
  sudo docker rm -f momo-app >/dev/null 2>&1 || true
  if [[ -n "$backup" ]] && [[ $(sudo docker inspect \
      --format '{{index .Config.Labels "momo.contest"}}' "$backup") == aws ]]; then
    sudo docker rename "$backup" momo-app
    sudo docker start momo-app >/dev/null
    echo "Health check failed. Restored the previous Nova app." >&2
  else
    echo "Health check failed. No previous Nova app to restore." >&2
  fi
  exit 1
fi
REMOTE

curl -fsS --connect-timeout 5 --max-time 15 "https://$ec2_ip/samples" \
  | jq -e '.model_provider == "nova"' >/dev/null
printf 'Public demo uses Nova: https://%s\n' "$ec2_ip"
