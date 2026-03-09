"""
Tasty — Planner module.

Decides what to explore next based on the current graph state and gaps.
Uses the Cortex briefing to understand what's known, then identifies
the most valuable direction for the next discovery cycle.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from agent.prompts import PLANNING_PROMPT
from config import LLMConfig

logger = logging.getLogger("tasty.planner")


async def plan_next_exploration(
    briefing: str,
    directive: str,
    llm_config: LLMConfig,
) -> str:
    """Use the LLM to plan what to explore next.

    Takes the current Cortex briefing (what we know) and the seed
    directive (what we're trying to learn) and returns a plan.
    """
    prompt = PLANNING_PROMPT.format(
        briefing=briefing or "(empty graph — no prior knowledge)",
        directive=directive,
    )

    plan = await _call_llm(prompt, llm_config)
    logger.info(f"Plan: {plan[:200]}...")
    return plan


async def _call_llm(prompt: str, config: LLMConfig) -> str:
    """Call the configured LLM provider."""
    if config.provider == "openai":
        return await _call_openai(prompt, config)
    elif config.provider == "anthropic":
        return await _call_anthropic(prompt, config)
    else:
        raise ValueError(f"Unknown LLM provider: {config.provider}")


async def _call_openai(prompt: str, config: LLMConfig) -> str:
    """Call OpenAI API."""
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=config.api_key)
    response = await client.chat.completions.create(
        model=config.model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7,
        max_tokens=1000,
    )
    return response.choices[0].message.content or ""


async def _call_anthropic(prompt: str, config: LLMConfig) -> str:
    """Call Anthropic API."""
    from anthropic import AsyncAnthropic

    client = AsyncAnthropic(api_key=config.api_key)
    response = await client.messages.create(
        model=config.model,
        max_tokens=1000,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text if response.content else ""
