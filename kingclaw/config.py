"""Configuration for KingClaw sessions and components."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RetryConfig:
    """Retry behavior for failed tasks."""

    max_retries: int = 3
    base_delay_seconds: float = 1.0
    max_delay_seconds: float = 30.0
    exponential_base: float = 2.0


@dataclass(frozen=True)
class ToolConfig:
    """Per-tool configuration."""

    concurrent_safe: bool = True
    timeout_seconds: float = 30.0


@dataclass(frozen=True)
class GatewayConfig:
    """Top-level gateway configuration."""

    retry: RetryConfig = field(default_factory=RetryConfig)
    max_concurrent_tools: int = 5
    session_timeout_seconds: float = 120.0
    enable_hooks: bool = True


@dataclass(frozen=True)
class SessionConfig:
    """Per-session overrides."""

    user_goal: str = ""
    search_num_results: int = 5
    max_crawl_urls: int = 10
