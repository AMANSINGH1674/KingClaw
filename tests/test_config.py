"""Tests for configuration dataclasses."""

import pytest
from dataclasses import FrozenInstanceError

from kingclaw.config import GatewayConfig, RetryConfig, SessionConfig, ToolConfig


class TestRetryConfig:
    def test_defaults(self):
        cfg = RetryConfig()
        assert cfg.max_retries == 3
        assert cfg.base_delay_seconds == 1.0
        assert cfg.exponential_base == 2.0

    def test_immutable(self):
        cfg = RetryConfig()
        with pytest.raises(FrozenInstanceError):
            cfg.max_retries = 5


class TestToolConfig:
    def test_defaults(self):
        cfg = ToolConfig()
        assert cfg.concurrent_safe is True
        assert cfg.timeout_seconds == 30.0


class TestGatewayConfig:
    def test_defaults(self):
        cfg = GatewayConfig()
        assert cfg.max_concurrent_tools == 5
        assert cfg.enable_hooks is True
        assert isinstance(cfg.retry, RetryConfig)

    def test_custom_retry(self):
        cfg = GatewayConfig(retry=RetryConfig(max_retries=1))
        assert cfg.retry.max_retries == 1


class TestSessionConfig:
    def test_defaults(self):
        cfg = SessionConfig()
        assert cfg.search_num_results == 5
        assert cfg.max_crawl_urls == 10
