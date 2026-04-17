from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ModelRequest:
    prompt: str
    system_prompt: str | None = None
    temperature: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelResponse:
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class RetrievalRequest:
    query: str
    top_k: int = 5
    filters: dict[str, Any] = field(default_factory=dict)


@dataclass
class LogEvent:
    name: str
    stage: str
    message: str
    payload: dict[str, Any] = field(default_factory=dict)
