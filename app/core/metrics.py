"""Prometheus metrics registry."""
from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram, CollectorRegistry


class MetricsRegistry:
    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        self.quote_latency = Histogram(
            "quote_latency_ms",
            "Latency between quote timestamp and processing",
            registry=self.registry,
        )
        self.latency_budget = Histogram(
            "order_latency_ms",
            "Request-to-ack latency for orders",
            registry=self.registry,
        )
        self.edge = Histogram(
            "edge_bps",
            "Calculated arbitrage edge in basis points",
            registry=self.registry,
        )
        self.fills = Counter(
            "fills_total",
            "Number of fills executed",
            registry=self.registry,
        )
        self.rejections = Counter(
            "rejections_total",
            "Number of rejected opportunities",
            registry=self.registry,
        )
        self.exposure_time = Histogram(
            "exposure_seconds",
            "Open exposure duration",
            registry=self.registry,
        )
        self.pnl = Gauge(
            "paper_pnl",
            "Accumulated PnL in paper mode",
            registry=self.registry,
        )


metrics_registry = MetricsRegistry()

