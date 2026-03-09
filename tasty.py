#!/usr/bin/env python3
"""
Tasty — Self-building knowledge graph agent.

Merges the autonomous loop pattern from Ralph (github.com/snarktank/ralph)
with the graph memory engine from Cortex (github.com/MikeSquared-Agency/cortex).

An agent that loops, discovers knowledge, and builds out its own graph over time.

Usage:
    python tasty.py --seed "Learn about the authentication system"
    python tasty.py --seed "Map the API surface" --source ./src --max-iterations 20
    python tasty.py --seed "Analyze this codebase" --config my-config.toml
"""

from __future__ import annotations

import asyncio
import logging
import sys

import click
from rich.console import Console
from rich.logging import RichHandler

from agent.core import TastyAgent
from config import load_config

console = Console()


def setup_logging(verbose: bool = False):
    """Configure logging with rich output."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(console=console, rich_tracebacks=True)],
    )


@click.command()
@click.option(
    "--seed", "-s",
    required=True,
    help="Seed directive — what the agent should explore and learn about.",
)
@click.option(
    "--source", "-p",
    multiple=True,
    default=["."],
    help="Paths to explore for source material (files, directories). Can be repeated.",
)
@click.option(
    "--config", "-c",
    default=None,
    help="Path to config.toml file.",
)
@click.option(
    "--max-iterations", "-n",
    default=None,
    type=int,
    help="Override max iterations from config.",
)
@click.option(
    "--verbose", "-v",
    is_flag=True,
    help="Enable verbose/debug logging.",
)
def main(
    seed: str,
    source: tuple[str, ...],
    config: str | None,
    max_iterations: int | None,
    verbose: bool,
):
    """
    🍕 Tasty — Self-building knowledge graph agent.

    Loops autonomously, discovering knowledge and building a Cortex graph.

    Inspired by Ralph (github.com/snarktank/ralph) for the loop pattern
    and powered by Cortex (github.com/MikeSquared-Agency/cortex) for graph memory.
    """
    setup_logging(verbose)

    # Load config
    cfg = load_config(config)
    if max_iterations is not None:
        cfg.loop.max_iterations = max_iterations

    # Create and run agent
    agent = TastyAgent(
        config=cfg,
        seed=seed,
        source_paths=list(source),
    )

    try:
        results = asyncio.run(agent.run())

        # Exit code: 0 if any discoveries were made, 1 otherwise
        total = sum(len(r.discoveries) for r in results)
        sys.exit(0 if total > 0 else 1)

    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user.[/yellow]")
        sys.exit(130)
    except Exception as e:
        console.print(f"\n[red]Fatal error: {e}[/red]")
        if verbose:
            console.print_exception()
        sys.exit(2)
    finally:
        agent.close()


if __name__ == "__main__":
    main()
