from __future__ import annotations

from pathlib import Path
import re


TEMPLATE_PATH = Path(__file__).resolve().parents[2] / "deploy" / "aws" / "template.yaml"


def _template() -> str:
    return TEMPLATE_PATH.read_text(encoding="utf-8")


def _parameter_block(name: str, source: str) -> str:
    match = re.search(
        rf"(?ms)^  {re.escape(name)}:\s*\n(?P<body>.*?)(?=^  [A-Za-z][A-Za-z0-9]+:\s*$|^Resources:\s*$)",
        source,
    )
    assert match, f"missing parameter {name}"
    return match.group("body")


def test_template_uses_an_existing_role_without_creating_iam_roles():
    source = _template()

    assert not re.search(r"(?m)^\s*Type:\s*AWS::IAM::Role\s*$", source)
    role = _parameter_block("ExistingExecutionRoleArn", source)
    assert "Type: String" in role
    assert "Default:" not in role
    assert "Role: !Ref ExistingExecutionRoleArn" in source


def test_execution_role_parameter_only_accepts_btc_role_name():
    role = _parameter_block("ExistingExecutionRoleArn", _template())
    match = re.search(r"AllowedPattern:\s*'([^']+)'", role)
    assert match, "existing role parameter must restrict the BTC-provided role name"
    pattern = re.compile(match.group(1))

    assert pattern.fullmatch("arn:aws:iam::123456789012:role/hackathon-bedrock-lambda")
    assert pattern.fullmatch("arn:aws:iam::123456789012:role/service-role/hackathon-bedrock-lambda")
    assert not pattern.fullmatch("arn:aws:iam::123456789012:role/another-lambda-role")


def test_template_requires_private_vpc_configuration_and_regional_rest_api():
    source = _template()

    assert "SubnetIds: !Ref PrivateSubnetIds" in source
    assert "SecurityGroupIds: !Ref LambdaSecurityGroupIds" in source
    assert "EndpointConfiguration:" in source
    assert "Type: REGIONAL" in source
    assert "Type: AWS::Serverless::Api" in source
    egress = _parameter_block("OutboundInternetPath", source)
    assert "Default:" not in egress
    assert "Audit identifier" in egress
    assert "neither creates nor validates routes" in egress


def test_template_enables_api_gateway_response_streaming_for_lambda_proxy_routes():
    source = _template()

    assert source.count("ResponseTransferMode: RESPONSE_STREAM") >= 2
    assert "Type: Api" in source
    assert "Method: ANY" in source
    assert "/{proxy+}" in source
    assert "FunctionUrlConfig:" not in source


def test_sensitive_inputs_are_noecho_and_have_no_secret_defaults():
    source = _template()

    for name in ("DatabaseDsn", "LlmApiKey", "WebSearchApiKey", "DemoUsers"):
        body = _parameter_block(name, source)
        assert "NoEcho: true" in body
        assert "Default:" not in body

    assert "secretsmanager:" not in source.lower()


def test_template_defaults_to_serial_lambda_invocations_and_image_package():
    source = _template()

    concurrency = _parameter_block("LambdaReservedConcurrency", source)
    assert "Default: 1" in concurrency
    assert "ReservedConcurrentExecutions: !Ref LambdaReservedConcurrency" in source
    assert "PackageType: Image" in source
    image = _parameter_block("ContainerImageUri", source)
    assert "Default:" not in image
    assert "ImageUri: !Ref ContainerImageUri" in source
    assert "soft threshold" in source.lower()
    assert "multi-step" in source.lower()
    assert "PORT: '8000'" in source
    assert "AWS_LWA_PORT: '8000'" in source
