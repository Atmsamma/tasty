"""
Tasty — Discoverer module.

Explores source material and extracts structured knowledge using an LLM.
The discoveries are returned as typed objects ready for Cortex storage.

This is the "discovery phase" of the Ralph-inspired loop:
  Brief → Plan → **Discover** → Store → Link → Repeat
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from agent.prompts import DISCOVERY_PROMPT, SYSTEM_PROMPT
from config import LLMConfig, GraphConfig
from graph.schema import Discovery, EdgeKind, ExplicitEdge, NodeKind

logger = logging.getLogger("tasty.discoverer")


async def discover(
    context: str,
    source_material: str,
    llm_config: LLMConfig,
    graph_config: GraphConfig,
) -> tuple[list[Discovery], list[ExplicitEdge], str]:
    """Run the discovery phase.

    Args:
        context: The rendered briefing context (graph state + directive).
        source_material: Raw content to analyze (files, search results, etc.).
        llm_config: LLM configuration.
        graph_config: Graph configuration for importance defaults.

    Returns:
        Tuple of (discoveries, explicit_edges, plan_text).
    """
    prompt = DISCOVERY_PROMPT.format(
        context=context,
        source_material=source_material[:8000],  # Cap to avoid token overflow
    )

    raw_response = await _call_llm_with_system(
        system=SYSTEM_PROMPT,
        prompt=prompt,
        llm_config=llm_config,
    )

    return _parse_discoveries(raw_response, graph_config)


def _parse_discoveries(
    raw: str,
    graph_config: GraphConfig,
) -> tuple[list[Discovery], list[ExplicitEdge], str]:
    """Parse the LLM response into structured discoveries and edges."""
    discoveries: list[Discovery] = []
    edges: list[ExplicitEdge] = []
    plan = ""

    try:
        # Extract JSON from the response (handle markdown code blocks)
        json_str = raw
        if "```json" in raw:
            json_str = raw.split("```json")[1].split("```")[0]
        elif "```" in raw:
            json_str = raw.split("```")[1].split("```")[0]

        data = json.loads(json_str.strip())
        plan = data.get("plan", "")

        # Parse discoveries
        for d in data.get("discoveries", []):
            kind = _parse_node_kind(d.get("kind", "fact"))
            importance = d.get("importance", _default_importance(kind, graph_config))

            discoveries.append(
                Discovery(
                    title=d["title"],
                    body=d.get("body", ""),
                    kind=kind,
                    importance=importance,
                    source=d.get("source"),
                    related_titles=d.get("related_titles", []),
                    metadata={"iteration_plan": plan},
                )
            )

        # Parse explicit edges
        for e in data.get("edges", []):
            edge_kind = _parse_edge_kind(e.get("kind", "relates_to"))
            edges.append(
                ExplicitEdge(
                    from_title=e["from_title"],
                    to_title=e["to_title"],
                    kind=edge_kind,
                    weight=e.get("weight", 1.0),
                )
            )

    except (json.JSONDecodeError, KeyError, IndexError) as exc:
        logger.error(f"Failed to parse LLM discovery response: {exc}")
        logger.debug(f"Raw response: {raw[:500]}")

    logger.info(
        f"Parsed {len(discoveries)} discoveries and {len(edges)} edges"
    )
    return discoveries, edges, plan


def _parse_node_kind(kind_str: str) -> NodeKind:
    """Parse a node kind string, defaulting to FACT."""
    try:
        return NodeKind(kind_str.lower())
    except ValueError:
        return NodeKind.FACT


def _parse_edge_kind(kind_str: str) -> EdgeKind:
    """Parse an edge kind string, defaulting to RELATES_TO."""
    try:
        return EdgeKind(kind_str.lower())
    except ValueError:
        return EdgeKind.RELATES_TO


def _default_importance(kind: NodeKind, config: GraphConfig) -> float:
    """Get default importance for a node kind from config."""
    return {
        NodeKind.FACT: config.discovery_importance,
        NodeKind.DECISION: config.decision_importance,
        NodeKind.QUESTION: config.question_importance,
        NodeKind.TASK: config.default_importance,
        NodeKind.INSIGHT: config.discovery_importance,
        NodeKind.SOURCE: config.default_importance,
        NodeKind.ENTITY: config.default_importance,
    }.get(kind, config.default_importance)


async def _call_llm_with_system(
    system: str,
    prompt: str,
    llm_config: LLMConfig,
) -> str:
    """Call the LLM with a system prompt."""
    if llm_config.provider == "openai":
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=llm_config.api_key)
        response = await client.chat.completions.create(
            model=llm_config.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            temperature=0.4,
            max_tokens=4000,
        )
        return response.choices[0].message.content or ""

    elif llm_config.provider == "anthropic":
        from anthropic import AsyncAnthropic

        client = AsyncAnthropic(api_key=llm_config.api_key)
        response = await client.messages.create(
            model=llm_config.model,
            max_tokens=4000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text if response.content else ""

    else:
        raise ValueError(f"Unknown LLM provider: {llm_config.provider}")


def gather_source_material(paths: list[str | Path], max_chars: int = 10000) -> str:
    """Read files and concatenate them as source material for discovery.

    This is what the agent analyzes to find new knowledge to add to the graph.
    """
    parts = []
    total = 0

    for p in paths:
        path = Path(p)
        if not path.exists():
            continue

        if path.is_file():
            try:
                content = path.read_text(encoding="utf-8", errors="replace")
                header = f"\n--- FILE: {path} ---\n"
                if total + len(header) + len(content) > max_chars:
                    remaining = max_chars - total - len(header)
                    if remaining > 100:
                        parts.append(header + content[:remaining] + "\n[truncated]")
                    break
                parts.append(header + content)
                total += len(header) + len(content)
            except Exception as e:
                logger.warning(f"Could not read {path}: {e}")

        elif path.is_dir():
            # List directory contents as a discovery source
            try:
                entries = sorted(path.iterdir())
                listing = "\n".join(
                    f"  {'[dir] ' if e.is_dir() else ''}{e.name}" for e in entries[:50]
                )
                header = f"\n--- DIR: {path} ---\n"
                parts.append(header + listing)
                total += len(header) + len(listing)
            except Exception as e:
                logger.warning(f"Could not list {path}: {e}")

    return "\n".join(parts) if parts else "(no source material available)"
