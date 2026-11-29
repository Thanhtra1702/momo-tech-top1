"""AgentCore Runtime entry point for Amazon Nova Lite."""

import base64
import json
import logging

import boto3
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from botocore.exceptions import ClientError

app = BedrockAgentCoreApp()
bedrock = boto3.client("bedrock-runtime", region_name="us-east-1")
log = logging.getLogger(__name__)
MODEL_ID = "amazon.nova-lite-v1:0"


def _converse_events(request):
    response = bedrock.converse(modelId=MODEL_ID, **request)
    for index, block in enumerate(response["output"]["message"]["content"]):
        if "text" in block:
            yield {"contentBlockDelta": {"contentBlockIndex": index, "delta": {"text": block["text"]}}}
        elif "toolUse" in block:
            tool = block["toolUse"]
            yield {"contentBlockStart": {
                "contentBlockIndex": index,
                "start": {"toolUse": {"name": tool["name"], "toolUseId": tool["toolUseId"]}},
            }}
            yield {"contentBlockDelta": {
                "contentBlockIndex": index,
                "delta": {"toolUse": {"input": json.dumps(tool["input"])}},
            }}
    yield {"messageStop": {"stopReason": response["stopReason"]}}
    yield {"metadata": {"usage": response["usage"]}}


@app.entrypoint
def stream_nova(payload):
    request = {key: payload[key] for key in ("messages", "system", "toolConfig", "inferenceConfig") if key in payload}
    for message in request["messages"]:
        for block in message["content"]:
            if "image" in block:
                source = block["image"]["source"]
                source["bytes"] = base64.b64decode(source["bytes"], validate=True)

    try:
        try:
            response = bedrock.converse_stream(modelId=MODEL_ID, **request)
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "AccessDeniedException":
                raise
            # Some execution roles only have bedrock:InvokeModel.
            yield from _converse_events(request)
            return
        stream = response["stream"]
        try:
            yield from stream
        finally:
            stream.close()
    except ClientError as exc:
        log.warning("Nova request failed: %s", exc.response["Error"]["Code"])
        yield {"error": "nova_request_failed"}


if __name__ == "__main__":
    app.run()
