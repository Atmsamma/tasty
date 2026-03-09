"""
Tasty — Configuration management.

Loads config from config.toml with environment variable overrides.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    import tomli
except ImportError:
    import tomllib as tomli  # Python 3.11+


CONFIG_FILE = "config.toml"


@dataclass
class CortexConfig:
    host: str = "localhost"
    port: int = 9090
    agent_name: str = "tasty"

    @property
    def address(self) -> str:
        return f"{self.host}:{self.port}"


@dataclass
class LLMConfig:
    provider: str = "openai"
    model: str = "gpt-4o"
    api_key_env: str = "OPENAI_API_KEY"

    @property
    def api_key(self) -> str:
        key = os.environ.get(self.api_key_env, "")
        if not key:
            raise EnvironmentError(
                f"Set {self.api_key_env} environment variable with your API key"
            )
        return key


@dataclass
class LoopConfig:
    max_iterations: int = 50
    min_new_nodes_per_iteration: int = 1
    stop_on_no_discoveries: bool = True
    briefing_token_budget: int = 2000


@dataclass
class GraphConfig:
    default_importance: float = 0.5
    discovery_importance: float = 0.7
    decision_importance: float = 0.8
    question_importance: float = 0.6
    decay_enabled: bool = True
    auto_link_threshold: float = 0.75


@dataclass
class TastyConfig:
    cortex: CortexConfig = field(default_factory=CortexConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    loop: LoopConfig = field(default_factory=LoopConfig)
    graph: GraphConfig = field(default_factory=GraphConfig)


def load_config(path: str | Path | None = None) -> TastyConfig:
    """Load configuration from TOML file, falling back to defaults."""
    config_path = Path(path) if path else Path(CONFIG_FILE)

    if not config_path.exists():
        return TastyConfig()

    with open(config_path, "rb") as f:
        raw = tomli.load(f)

    cfg = TastyConfig()

    if "cortex" in raw:
        for k, v in raw["cortex"].items():
            if hasattr(cfg.cortex, k):
                setattr(cfg.cortex, k, v)

    if "llm" in raw:
        for k, v in raw["llm"].items():
            if hasattr(cfg.llm, k):
                setattr(cfg.llm, k, v)

    if "loop" in raw:
        for k, v in raw["loop"].items():
            if hasattr(cfg.loop, k):
                setattr(cfg.loop, k, v)

    if "graph" in raw:
        for k, v in raw["graph"].items():
            if hasattr(cfg.graph, k):
                setattr(cfg.graph, k, v)

    return cfg
