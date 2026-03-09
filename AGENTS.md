# AGENTS.md — Instructions for Amp and other AI coding tools
# This file is read automatically by Amp.
# Pattern from: https://github.com/snarktank/ralph

## Project: Tasty

A self-building knowledge graph agent. Merges the Ralph loop pattern
(github.com/snarktank/ralph) with Cortex graph memory
(github.com/MikeSquared-Agency/cortex).

## How it works

1. Agent loops (Ralph-style), each iteration = fresh context
2. Gets Cortex briefing → plans → discovers → stores → links
3. Graph grows over time with auto-linking and decay
4. Memory is in the graph, not in files or context windows

## Stack

- Python 3.10+ with asyncio
- Cortex for graph memory (gRPC :9090, HTTP :9091)
- OpenAI or Anthropic for LLM calls
- Rich for terminal UI
- Click for CLI
- TOML for config

## File Map

- Entry: tasty.py (CLI) / tasty.sh (bash loop)
- Agent: agent/core.py, agent/planner.py, agent/discoverer.py
- Graph: graph/client.py, graph/schema.py, graph/briefing.py
- Tools: tools/file_reader.py, tools/code_search.py, tools/web_fetch.py
- Config: config.py + config.example.toml

## Patterns

- All LLM calls are async
- Cortex client supports both Python SDK and HTTP API fallback
- Node kinds: fact, decision, question, task, insight, source, entity
- The bash loop (tasty.sh) spawns fresh Python processes like ralph.sh
