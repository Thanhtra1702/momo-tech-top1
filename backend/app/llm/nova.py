"""Adapt the application conversation and tools to Nova's ConverseStream protocol."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import closing

from ..config import Settings
from .client import FAST_MAX_TOKENS, AssistantTurn, ConfigError, LLMError, LLMEvent, TextDelta, ToolCall, TurnEnd


def _content_blocks(content: str | list | None) -> list[dict]:
    if isinstance(content, str):
        return [{"text": content}] if content.strip() else []
    blocks = []
    for item in content or []:
        if item["type"] == "text" and item["text"].strip():
            blocks.append({"text": item["text"]})
        elif item["type"] == "image_url":
            media, encoded = item["image_url"]["url"].split(",", 1)
            image_format = media.removeprefix("data:image/").removesuffix(";base64")
            blocks.append({"image": {"format": image_format, "source": {"bytes": encoded}}})
    return blocks


def _converse_request(messages: list[dict], tools: list[dict] | None, mode: str) -> dict:
    request: dict = {
        "messages": [],
        "inferenceConfig": {"maxTokens": 4096 if mode == "deep" else FAST_MAX_TOKENS},
    }
    conversation = request["messages"]
    for message in messages:
        role = message["role"]
        if role == "system":
            request.setdefault("system", []).extend(_content_blocks(message["content"]))
            continue
        if role == "tool":
            result = json.loads(message["content"])
            role = "user"
            blocks = [{"toolResult": {
                "toolUseId": message["tool_call_id"],
                "content": [{"json": result}],
            }}]
        else:
            blocks = _content_blocks(message.get("content"))
            for call in message.get("tool_calls", []):
                blocks.append({"toolUse": {
                    "toolUseId": call["id"],
                    "name": call["function"]["name"],
                    "input": json.loads(call["function"]["arguments"] or "{}"),
                }})
        if blocks:
            if conversation and conversation[-1]["role"] == role:
                conversation[-1]["content"].extend(blocks)
            else:
                conversation.append({"role": role, "content": blocks})

    if tools:
        request["toolConfig"] = {"tools": [
            {"toolSpec": {"name": tool["name"], "description": tool["description"],
                          "inputSchema": {"json": tool["parameters"]}}}
            for tool in (entry["function"] for entry in tools)
        ]}
    return request


def _read_events(response) -> Iterator[LLMEvent]:
    turn = AssistantTurn()
    calls: dict[int, ToolCall] = {}
    parts: list[str] = []
    stopped = None
    usage = None
    for line in response.iter_lines():
        if not line.startswith(b"data:"):
            continue
        event = json.loads(line[5:])
        if "error" in event or any(key.endswith("Exception") for key in event):
            raise LLMError("AgentCore không hoàn tất yêu cầu Nova.")
        if start := event.get("contentBlockStart"):
            tool = start["start"].get("toolUse")
            if tool:
                calls[start["contentBlockIndex"]] = ToolCall(tool["toolUseId"], tool["name"], "")
        if update := event.get("contentBlockDelta"):
            delta = update["delta"]
            if text := delta.get("text"):
                parts.append(text)
                yield TextDelta(text)
            if tool_delta := delta.get("toolUse"):
                calls[update["contentBlockIndex"]].arguments += tool_delta["input"]
        if stop := event.get("messageStop"):
            stopped = stop["stopReason"]
        if metadata := event.get("metadata"):
            usage = metadata.get("usage")

    if stopped is None or usage is None:
        raise LLMError("Luồng phản hồi Nova kết thúc sớm.")
    if calls and stopped != "tool_use":
        raise LLMError("Nova chưa hoàn tất yêu cầu gọi công cụ.")
    turn.text = "".join(parts)
    turn.prompt_tokens = usage["inputTokens"]
    turn.completion_tokens = usage["outputTokens"]
    for index in sorted(calls):
        call = calls[index]
        call.arguments = call.arguments or "{}"
        if not isinstance(json.loads(call.arguments), dict):
            raise LLMError("Nova trả tham số công cụ không hợp lệ.")
        turn.tool_calls.append(call)
    yield TurnEnd(turn)


class NovaClient:
    def __init__(self, settings: Settings):
        if not settings.agentcore_runtime_arn:
            raise ConfigError("Thiếu AGENTCORE_RUNTIME_ARN.")
        import boto3
        from botocore.config import Config

        self._arn = settings.agentcore_runtime_arn
        self._client = boto3.client("bedrock-agentcore", region_name=settings.agentcore_region,
                                    config=Config(connect_timeout=5, read_timeout=settings.llm_timeout_s,
                                                  retries={"total_max_attempts": 1}))

    def stream(self, messages: list[dict], tools: list[dict] | None = None, mode: str = "fast") -> Iterator[LLMEvent]:
        try:
            payload = json.dumps(_converse_request(messages, tools, mode), ensure_ascii=False).encode("utf-8")
            response = self._client.invoke_agent_runtime(
                agentRuntimeArn=self._arn,
                contentType="application/json",
                accept="text/event-stream",
                payload=payload,
            )
            with closing(response["response"]) as body:
                yield from _read_events(body)
        except LLMError:
            raise
        except Exception as exc:
            raise LLMError(f"Gọi Nova qua AgentCore thất bại: {type(exc).__name__}") from exc
