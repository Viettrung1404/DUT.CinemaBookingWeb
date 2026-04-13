from dataclasses import dataclass, field
from typing import Any


@dataclass
class ParsedIntent:
    intent: str = 'fallback'
    confidence: float = 0.0
    entities: dict[str, Any] = field(default_factory=dict)


@dataclass
class ChatPayload:
    reply: str
    intent: str
    confidence: float
    entities: dict[str, Any]
    movies: list[dict[str, Any]] = field(default_factory=list)
    showtimes: list[dict[str, Any]] = field(default_factory=list)
    actions: list[dict[str, Any]] = field(default_factory=list)
    llm_debug: dict[str, Any] = field(default_factory=dict)
    needs_clarification: bool = False
    state: dict[str, Any] = field(default_factory=dict)
