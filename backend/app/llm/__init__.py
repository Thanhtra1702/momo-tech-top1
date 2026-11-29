from ..config import Settings
from .client import (
    AssistantTurn,
    ChatClient,
    ConfigError,
    FakeLLMClient,
    LLMClient,
    LLMError,
    ReasoningDelta,
    TextDelta,
    ToolCall,
    TurnEnd,
    estimate_cost,
    request_options,
)
from .nova import NovaClient


def create_client(settings: Settings) -> ChatClient:
    if problem := settings.llm_problem():
        raise ConfigError(problem)
    return NovaClient(settings) if settings.llm_provider == "nova" else LLMClient(settings)

__all__ = [
    "AssistantTurn", "ChatClient", "ConfigError", "FakeLLMClient", "LLMClient", "LLMError",
    "ReasoningDelta", "TextDelta", "ToolCall", "TurnEnd", "create_client", "estimate_cost", "request_options",
]
