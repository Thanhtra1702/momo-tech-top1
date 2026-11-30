"""Static contract checks for the dedicated Lambda image."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_lambda_image_uses_pinned_web_adapter_and_stream_mode():
    dockerfile = (ROOT / "Dockerfile.lambda").read_text(encoding="utf-8")

    assert "public.ecr.aws/awsguru/aws-lambda-adapter:1.1.0" in dockerfile
    assert "/opt/extensions/lambda-adapter" in dockerfile
    assert "AWS_LWA_INVOKE_MODE=response_stream" in dockerfile
    assert "AWS_LWA_READINESS_CHECK_PATH=/health" in dockerfile


def test_lambda_image_runs_existing_fastapi_factory_and_frontend():
    dockerfile = (ROOT / "Dockerfile.lambda").read_text(encoding="utf-8")

    assert "COPY --from=web /web/dist ./frontend_dist" in dockerfile
    assert "FRONTEND_DIR=/srv/frontend_dist" in dockerfile
    assert '"app.main:create_app", "--factory"' in dockerfile
    assert '"--port", "8000"' in dockerfile


def test_regular_dockerfile_remains_a_separate_deployment_path():
    assert (ROOT / "Dockerfile").is_file()
    assert "Lambda Web Adapter" not in (ROOT / "Dockerfile").read_text(encoding="utf-8")
