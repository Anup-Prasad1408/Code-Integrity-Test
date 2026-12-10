"""Shared parser adapter contract for language-independent analysis."""
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class ParseResult:
    language: str
    parser_name: str
    syntax_valid: bool | None
    node_labels: list[str] = field(default_factory=list)
    edges: list[str] = field(default_factory=list)
    error: str | None = None
    normalized_labels: list[str] = field(default_factory=list)
    role_edges: list[str] = field(default_factory=list)
    semantic_features: list[str] = field(default_factory=list)
    shape_features: list[str] = field(default_factory=list)
    logic_features: list[str] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    fragments: list[dict] = field(default_factory=list)


class LanguageAdapter(Protocol):
    language: str
    extensions: tuple[str, ...]

    def parse(self, source: str) -> ParseResult: ...
