"""
Tasty — Graph node/edge schema definitions.

Maps discovery types to Cortex node kinds.
Reference: https://github.com/MikeSquared-Agency/cortex
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class NodeKind(str, Enum):
    """Types of knowledge that can be stored in the graph.

    These map to Cortex node kinds. Each kind carries different default
    importance and represents a different class of knowledge.
    """

    FACT = "fact"
    DECISION = "decision"
    QUESTION = "question"
    TASK = "task"
    INSIGHT = "insight"
    SOURCE = "source"
    ENTITY = "entity"


class EdgeKind(str, Enum):
    """Types of relationships between nodes.

    AUTO edges are created by Cortex's auto-linking engine.
    Explicit edges are created by the agent when it detects strong relationships.
    """

    AUTO = "auto"               # Created by Cortex auto-linking
    RELATES_TO = "relates_to"
    CONTRADICTS = "contradicts"
    SUPPORTS = "supports"
    DEPENDS_ON = "depends_on"
    DERIVED_FROM = "derived_from"
    ANSWERS = "answers"          # Links a fact to a question it resolves
    DISCOVERED_IN = "discovered_in"  # Links knowledge to its source


@dataclass
class Discovery:
    """A single piece of knowledge discovered by the agent.

    This is the intermediate representation before it becomes a Cortex node.
    """

    title: str
    body: str
    kind: NodeKind
    importance: float = 0.5
    metadata: dict[str, Any] = field(default_factory=dict)
    source: str | None = None
    related_titles: list[str] = field(default_factory=list)

    def to_cortex_args(self) -> dict[str, Any]:
        """Convert to arguments for cortex node creation."""
        args = {
            "kind": self.kind.value,
            "title": self.title,
            "body": self.body,
            "importance": self.importance,
        }
        if self.metadata:
            args["metadata"] = self.metadata
        return args


@dataclass
class ExplicitEdge:
    """An explicit edge to create between two nodes."""

    from_title: str
    to_title: str
    kind: EdgeKind
    weight: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class IterationResult:
    """Summary of what one iteration of the agent produced."""

    iteration: int
    discoveries: list[Discovery]
    edges_created: list[ExplicitEdge]
    nodes_stored: int = 0
    briefing_summary: str = ""
    plan: str = ""
    errors: list[str] = field(default_factory=list)

    @property
    def has_discoveries(self) -> bool:
        return len(self.discoveries) > 0
