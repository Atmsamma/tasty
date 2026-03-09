"""
Tasty — Cortex client wrapper.

Provides a clean interface to the Cortex graph memory engine.
Reference: https://github.com/MikeSquared-Agency/cortex

Handles node creation, search, briefings, and edge management.
Falls back to HTTP API if the Python SDK is unavailable.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from config import CortexConfig, GraphConfig
from graph.schema import Discovery, EdgeKind, ExplicitEdge, NodeKind

logger = logging.getLogger("tasty.graph")


class CortexClient:
    """Client for interacting with a running Cortex instance.

    Uses the HTTP API on port 9091 (Cortex's default HTTP port).
    See: https://github.com/MikeSquared-Agency/cortex/blob/main/docs/reference/http-api.md
    """

    def __init__(self, cortex_cfg: CortexConfig, graph_cfg: GraphConfig):
        self.cortex_cfg = cortex_cfg
        self.graph_cfg = graph_cfg
        self.http_base = f"http://{cortex_cfg.host}:9091"
        self.agent_name = cortex_cfg.agent_name
        self._http = httpx.Client(base_url=self.http_base, timeout=30.0)
        self._sdk_client = None

        # Try to use the Python SDK if available
        try:
            from cortex_memory import Cortex

            self._sdk_client = Cortex(cortex_cfg.address)
            logger.info("Using Cortex Python SDK")
        except ImportError:
            logger.info("Cortex Python SDK not found, using HTTP API")

    def store_discovery(self, discovery: Discovery) -> str | None:
        """Store a discovery as a Cortex node. Returns node ID if successful."""
        try:
            if self._sdk_client:
                self._sdk_client.store(
                    discovery.kind.value,
                    discovery.title,
                    body=discovery.body,
                    importance=discovery.importance,
                )
                logger.info(f"Stored node: [{discovery.kind.value}] {discovery.title}")
                return discovery.title  # SDK doesn't return ID directly
            else:
                return self._store_via_http(discovery)
        except Exception as e:
            logger.error(f"Failed to store node '{discovery.title}': {e}")
            return None

    def _store_via_http(self, discovery: Discovery) -> str | None:
        """Store a node via the Cortex HTTP API."""
        payload = {
            "kind": discovery.kind.value,
            "title": discovery.title,
            "body": discovery.body,
            "importance": discovery.importance,
        }
        if discovery.metadata:
            payload["metadata"] = discovery.metadata

        try:
            resp = self._http.post("/api/v1/nodes", json=payload)
            resp.raise_for_status()
            data = resp.json()
            node_id = data.get("id", discovery.title)
            logger.info(f"Stored node via HTTP: [{discovery.kind.value}] {discovery.title}")
            return node_id
        except httpx.HTTPError as e:
            logger.error(f"HTTP error storing node: {e}")
            return None

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        """Search the graph for nodes matching a query."""
        try:
            if self._sdk_client:
                results = self._sdk_client.search(query, limit)
                return results if isinstance(results, list) else []
            else:
                resp = self._http.get(
                    "/api/v1/search",
                    params={"q": query, "limit": limit},
                )
                resp.raise_for_status()
                return resp.json().get("results", [])
        except Exception as e:
            logger.error(f"Search failed for '{query}': {e}")
            return []

    def get_briefing(self) -> str:
        """Get a Cortex briefing for this agent.

        Briefings are tailored context documents that tell the agent
        what it needs to know right now. This is the key mechanism
        that replaces Ralph's progress.txt with dynamic graph-aware context.

        See: https://github.com/MikeSquared-Agency/cortex#why-cortex
        """
        try:
            if self._sdk_client:
                briefing = self._sdk_client.briefing(self.agent_name)
                return briefing if isinstance(briefing, str) else str(briefing)
            else:
                resp = self._http.get(f"/api/v1/agents/{self.agent_name}/briefing")
                resp.raise_for_status()
                data = resp.json()
                return data.get("briefing", data.get("text", ""))
        except Exception as e:
            logger.warning(f"Could not get briefing: {e}")
            return ""

    def create_edge(self, edge: ExplicitEdge) -> bool:
        """Create an explicit edge between two nodes."""
        try:
            payload = {
                "from": edge.from_title,
                "to": edge.to_title,
                "kind": edge.kind.value,
                "weight": edge.weight,
            }
            if edge.metadata:
                payload["metadata"] = edge.metadata

            resp = self._http.post("/api/v1/edges", json=payload)
            resp.raise_for_status()
            logger.info(
                f"Created edge: {edge.from_title} --[{edge.kind.value}]--> {edge.to_title}"
            )
            return True
        except Exception as e:
            logger.error(f"Failed to create edge: {e}")
            return False

    def get_graph_stats(self) -> dict[str, Any]:
        """Get current graph statistics."""
        try:
            resp = self._http.get("/api/v1/stats")
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.warning(f"Could not get graph stats: {e}")
            return {"nodes": "?", "edges": "?"}

    def node_exists(self, title: str) -> bool:
        """Check if a node with this title already exists."""
        results = self.search(title, limit=3)
        for r in results:
            r_title = r.get("title", "") if isinstance(r, dict) else ""
            if r_title.lower() == title.lower():
                return True
        return False

    def close(self):
        """Clean up resources."""
        self._http.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
