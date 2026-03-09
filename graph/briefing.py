"""
Tasty — Briefing generation and parsing.

Wraps Cortex briefings with additional structure for the agent loop.
The briefing is the primary mechanism for carrying context between
iterations — replacing Ralph's progress.txt with a dynamic, graph-aware
context document.

References:
  - Ralph's progress.txt: https://github.com/snarktank/ralph
  - Cortex briefings: https://github.com/MikeSquared-Agency/cortex
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from graph.client import CortexClient

logger = logging.getLogger("tasty.briefing")


@dataclass
class BriefingContext:
    """Structured context for the agent derived from a Cortex briefing."""

    raw_briefing: str = ""
    graph_stats: dict = field(default_factory=dict)
    iteration: int = 0
    seed_directive: str = ""

    def render(self) -> str:
        """Render the full context prompt for the agent."""
        parts = []

        parts.append("=" * 60)
        parts.append(f"TASTY AGENT — ITERATION {self.iteration}")
        parts.append("=" * 60)
        parts.append("")

        # Seed directive
        parts.append("## Directive")
        parts.append(self.seed_directive)
        parts.append("")

        # Graph state
        node_count = self.graph_stats.get("nodes", "?")
        edge_count = self.graph_stats.get("edges", "?")
        parts.append("## Graph State")
        parts.append(f"Nodes: {node_count} | Edges: {edge_count}")
        parts.append("")

        # Cortex briefing
        if self.raw_briefing:
            parts.append("## Current Knowledge (Cortex Briefing)")
            parts.append(self.raw_briefing)
        else:
            parts.append("## Current Knowledge")
            parts.append("(No prior knowledge — this is a fresh graph)")
        parts.append("")

        # Instructions
        parts.append("## Your Task This Iteration")
        parts.append(
            "Based on the directive and current knowledge above, discover NEW "
            "information that expands the graph. Focus on gaps — topics mentioned "
            "but not explored, questions asked but not answered, contradictions "
            "to resolve. Return structured discoveries."
        )

        return "\n".join(parts)


def build_briefing_context(
    client: CortexClient,
    iteration: int,
    seed_directive: str,
) -> BriefingContext:
    """Build a complete briefing context for an iteration.

    This is the bridge between Cortex's graph memory and the agent's
    fresh context window — like Ralph's progress.txt, but dynamic.
    """
    raw_briefing = client.get_briefing()
    graph_stats = client.get_graph_stats()

    ctx = BriefingContext(
        raw_briefing=raw_briefing,
        graph_stats=graph_stats,
        iteration=iteration,
        seed_directive=seed_directive,
    )

    logger.info(
        f"Built briefing for iteration {iteration}: "
        f"{len(raw_briefing)} chars, "
        f"graph has {graph_stats.get('nodes', '?')} nodes"
    )

    return ctx
