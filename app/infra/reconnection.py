"""Exponential backoff with jitter."""
from __future__ import annotations

import random
from typing import Iterator


class ExponentialBackoff:
    def __init__(self, base_delay: float, max_delay: float, factor: float = 2.0) -> None:
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.factor = factor

    def __iter__(self) -> Iterator[float]:
        delay = self.base_delay
        while delay <= self.max_delay:
            yield delay + random.uniform(0, delay / 4)
            delay *= self.factor
        yield self.max_delay

