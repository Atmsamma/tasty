"""
Tasty — Agent core logic.

Orchestrates the main loop: Brief → Plan → Discover → Store → Link.

This is the heart of Tasty — merging Ralph's autonomous loop pattern
(https://github.com/snarktank/ralph) with Cortex's graph memory
(https://github.com/MikeSquared-Agency/cortex).

Like Ralph, each iteration is conceptually a fresh context. Unlike Ralph,
memory isn't in progress.txt — it's in a living, self-linking graph.
"""

from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from agent.discoverer import discover, gather_source_material
from agent.planner import plan_next_exploration
from config import TastyConfig
from graph.briefing import build_briefing_context
from graph.client import CortexClient
from graph.schema import IterationResult

logger = logging.getLogger("tasty")
console = Console()


class TastyAgent:
    """The main Tasty agent.

    Runs the autonomous loop that builds out a Cortex knowledge graph
    over time. Each iteration:
        1. Gets a briefing from Cortex (what do I know?)
        2. Plans what to explore next (where are the gaps?)
        3. Discovers new information (read, search, analyze)
        4. Stores discoveries as graph nodes
        5. Creates explicit edges for strong relationships

    Cortex handles auto-linking and decay in the background.
    """

    def __init__(self, config: TastyConfig, seed: str, source_paths: list[str] | None = None):
        self.config = config
        self.seed = seed
        self.source_paths = source_paths or ["."]
        self.client = CortexClient(config.cortex, config.graph)
        self.results: list[IterationResult] = []

    async def run(self) -> list[IterationResult]:
        """Run the full agent loop until completion or max iterations.

        Mirrors Ralph's loop structure:
          while stories remain and iterations < max:
              pick_story → implement → check → commit → repeat

        Tasty's version:
          while gaps exist and iterations < max:
              brief → plan → discover → store → link → repeat
        """
        max_iter = self.config.loop.max_iterations
        consecutive_empty = 0

        console.print(
            Panel(
                f"[bold green]Tasty Agent Starting[/bold green]\n"
                f"Seed: {self.seed}\n"
                f"Max iterations: {max_iter}\n"
                f"Source paths: {', '.join(self.source_paths)}",
                title="🍕 Tasty",
            )
        )

        for i in range(1, max_iter + 1):
            console.print(f"\n[bold cyan]━━━ Iteration {i}/{max_iter} ━━━[/bold cyan]")
            start_time = time.time()

            result = await self._run_iteration(i)
            self.results.append(result)

            elapsed = time.time() - start_time
            self._print_iteration_summary(result, elapsed)

            # Stop condition: no new discoveries for N consecutive iterations
            if not result.has_discoveries:
                consecutive_empty += 1
                if (
                    self.config.loop.stop_on_no_discoveries
                    and consecutive_empty >= 3
                ):
                    console.print(
                        "\n[yellow]No new discoveries for 3 iterations. "
                        "Graph appears saturated. Stopping.[/yellow]"
                    )
                    break
            else:
                consecutive_empty = 0

        self._print_final_summary()
        return self.results

    async def _run_iteration(self, iteration: int) -> IterationResult:
        """Execute a single iteration of the discover → store cycle."""
        result = IterationResult(iteration=iteration, discoveries=[], edges_created=[])

        try:
            # 1. BRIEF — Get context from Cortex
            console.print("  [dim]Phase 1: Getting briefing from Cortex...[/dim]")
            briefing_ctx = build_briefing_context(
                self.client, iteration, self.seed
            )
            result.briefing_summary = briefing_ctx.raw_briefing[:200]

            # 2. PLAN — Decide what to explore
            console.print("  [dim]Phase 2: Planning next exploration...[/dim]")
            plan = await plan_next_exploration(
                briefing=briefing_ctx.raw_briefing,
                directive=self.seed,
                llm_config=self.config.llm,
            )
            result.plan = plan

            # 3. DISCOVER — Explore and extract knowledge
            console.print("  [dim]Phase 3: Discovering new knowledge...[/dim]")
            source_material = gather_source_material(
                [Path(p) for p in self.source_paths]
            )

            rendered_context = briefing_ctx.render()
            discoveries, edges, _ = await discover(
                context=rendered_context,
                source_material=source_material,
                llm_config=self.config.llm,
                graph_config=self.config.graph,
            )
            result.discoveries = discoveries
            result.edges_created = edges

            # 4. STORE — Write nodes to Cortex graph
            console.print("  [dim]Phase 4: Storing discoveries in graph...[/dim]")
            stored = 0
            for disc in discoveries:
                # Skip duplicates
                if self.client.node_exists(disc.title):
                    logger.info(f"Skipping duplicate: {disc.title}")
                    continue

                node_id = self.client.store_discovery(disc)
                if node_id:
                    stored += 1
            result.nodes_stored = stored

            # 5. LINK — Create explicit edges
            console.print("  [dim]Phase 5: Creating explicit edges...[/dim]")
            for edge in edges:
                self.client.create_edge(edge)

            # Cortex handles auto-linking in the background — that's the magic.
            # New nodes are automatically connected to related existing nodes
            # based on embedding similarity. See:
            # https://github.com/MikeSquared-Agency/cortex#why-cortex

        except Exception as e:
            logger.error(f"Iteration {iteration} error: {e}", exc_info=True)
            result.errors.append(str(e))
            console.print(f"  [red]Error: {e}[/red]")

        return result

    def _print_iteration_summary(self, result: IterationResult, elapsed: float):
        """Print a summary of one iteration."""
        table = Table(show_header=False, box=None, padding=(0, 2))
        table.add_column("Key", style="bold")
        table.add_column("Value")

        table.add_row("Discoveries", str(len(result.discoveries)))
        table.add_row("Nodes stored", str(result.nodes_stored))
        table.add_row("Edges created", str(len(result.edges_created)))
        table.add_row("Time", f"{elapsed:.1f}s")

        if result.plan:
            table.add_row("Plan", result.plan[:100])

        if result.errors:
            table.add_row("Errors", ", ".join(result.errors))

        for disc in result.discoveries[:5]:
            table.add_row(
                f"  [{disc.kind.value}]",
                disc.title,
            )

        console.print(table)

    def _print_final_summary(self):
        """Print the final summary of all iterations."""
        total_discoveries = sum(len(r.discoveries) for r in self.results)
        total_stored = sum(r.nodes_stored for r in self.results)
        total_edges = sum(len(r.edges_created) for r in self.results)
        total_errors = sum(len(r.errors) for r in self.results)

        stats = self.client.get_graph_stats()

        console.print(
            Panel(
                f"[bold green]Tasty Agent Complete[/bold green]\n\n"
                f"Iterations: {len(self.results)}\n"
                f"Total discoveries: {total_discoveries}\n"
                f"Nodes stored: {total_stored}\n"
                f"Edges created: {total_edges}\n"
                f"Errors: {total_errors}\n\n"
                f"Graph now has: {stats.get('nodes', '?')} nodes, "
                f"{stats.get('edges', '?')} edges\n\n"
                f"View graph: http://localhost:9091/viz",
                title="🍕 Tasty — Summary",
            )
        )

    def close(self):
        """Clean up resources."""
        self.client.close()
