# CLAUDE.md — Instructions for Claude Code
# This file is read automatically by Claude Code.
# Reference: https://github.com/snarktank/ralph (CLAUDE.md pattern)

## Project: Tasty

Tasty is a self-building knowledge graph agent that merges:
- **Ralph** (https://github.com/snarktank/ralph) — autonomous agent loop pattern
- **Cortex** (https://github.com/MikeSquared-Agency/cortex) — embedded graph memory engine

## Architecture

The agent runs in an iterative loop (Ralph-style). Each iteration:
1. Gets a **briefing** from Cortex (what do I know?)
2. **Plans** what to explore next (identify gaps)
3. **Discovers** new knowledge (read files, search, analyze)
4. **Stores** discoveries as typed graph nodes in Cortex
5. **Links** — Cortex auto-links + agent creates explicit edges

Memory persists in the Cortex graph, not in files or context windows.

## Key Files

- `tasty.py` — CLI entry point
- `tasty.sh` — Bash loop runner (Ralph-style fresh-process-per-batch)
- `agent/core.py` — Main agent orchestration (the loop)
- `agent/planner.py` — Plans what to explore next
- `agent/discoverer.py` — Extracts knowledge from sources
- `agent/prompts.py` — LLM system/discovery prompts
- `graph/client.py` — Cortex client (HTTP API + Python SDK)
- `graph/schema.py` — Node/edge type definitions
- `graph/briefing.py` — Briefing context builder
- `config.py` — TOML config loader

## Conventions

- Node types: fact, decision, question, task, insight, source, entity
- Edge types: relates_to, contradicts, supports, depends_on, derived_from, answers, discovered_in
- Async throughout (asyncio) for LLM calls
- Rich for terminal output
- Config via TOML with sensible defaults

## Running

```bash
cortex serve                    # Start Cortex first
python tasty.py --seed "..."    # Run the agent
./tasty.sh --seed "..."         # Or use the bash loop
```
