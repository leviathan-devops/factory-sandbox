"""Deterministic sliding-window aggregation for latency/error metric samples."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import Any, Sequence


@dataclass(frozen=True)
class MetricSample:
    """One observed metric sample.

    ``timestamp_s`` is a non-negative epoch time in seconds, ``value_ms`` a
    non-negative latency in milliseconds, ``ok`` marks a successful
    observation, and ``label`` identifies the stream the sample belongs to.
    """

    timestamp_s: float
    value_ms: float
    ok: bool = True
    label: str = "default"

    def __post_init__(self) -> None:
        if not self.timestamp_s >= 0:
            raise ValueError(f"timestamp_s must be >= 0, got {self.timestamp_s}")
        if not self.value_ms >= 0:
            raise ValueError(f"value_ms must be >= 0, got {self.value_ms}")


@dataclass(frozen=True)
class WindowSummary:
    """Aggregate statistics over the samples visible in the current window."""

    count: int
    error_count: int
    error_rate: float
    min_ms: float
    max_ms: float
    mean_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    rate_per_sec: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "count": self.count,
            "error_count": self.error_count,
            "error_rate": self.error_rate,
            "min_ms": self.min_ms,
            "max_ms": self.max_ms,
            "mean_ms": self.mean_ms,
            "p50_ms": self.p50_ms,
            "p95_ms": self.p95_ms,
            "p99_ms": self.p99_ms,
            "rate_per_sec": self.rate_per_sec,
        }


def _percentile_sorted(values: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile over an ascending, non-empty sequence.

    ``q`` is expected in ``[0.0, 100.0]``; callers validate before calling.
    """
    if len(values) == 1:
        return float(values[0])
    position = (q / 100.0) * (len(values) - 1)
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(values[lower])
    weight = position - lower
    low_value = float(values[lower])
    high_value = float(values[upper])
    return low_value + (high_value - low_value) * weight


class SlidingWindowAggregator:
    """Bounded, eviction-driven window over timestamped metric samples.

    Samples are appended in non-decreasing timestamp order; the oldest sample
    is always the leftmost one, which keeps time eviction and the ring-buffer
    cap deterministic.
    """

    def __init__(self, window_seconds: float = 60.0, max_samples: int = 10000) -> None:
        if not window_seconds > 0:
            raise ValueError(f"window_seconds must be > 0, got {window_seconds}")
        if not max_samples > 0:
            raise ValueError(f"max_samples must be > 0, got {max_samples}")
        self.window_seconds = float(window_seconds)
        self.max_samples = int(max_samples)
        self._samples: deque[MetricSample] = deque()

    def record(self, sample: MetricSample) -> None:
        """Append ``sample`` and evict anything outside the window or over cap."""
        self._samples.append(sample)
        cutoff = sample.timestamp_s - self.window_seconds
        while self._samples and self._samples[0].timestamp_s < cutoff:
            self._samples.popleft()
        while len(self._samples) > self.max_samples:
            self._samples.popleft()

    def prune(self, now_s: float) -> int:
        """Drop samples strictly older than ``now_s - window_seconds``.

        Returns the number of evicted samples.
        """
        cutoff = now_s - self.window_seconds
        evicted = 0
        while self._samples and self._samples[0].timestamp_s < cutoff:
            self._samples.popleft()
            evicted += 1
        return evicted

    def percentile(self, q: float, label: str | None = None) -> float:
        """Linear-interpolated ``q``-th percentile (0.0 <= q <= 100.0)."""
        if not 0.0 <= q <= 100.0:
            raise ValueError(f"q must be within [0.0, 100.0], got {q}")
        values = sorted(sample.value_ms for sample in self._select(label))
        if not values:
            raise ValueError("cannot compute a percentile of an empty window")
        return _percentile_sorted(values, q)

    def summarize(
        self, now_s: float | None = None, label: str | None = None
    ) -> WindowSummary:
        """Summarize the window, optionally pruning first and filtering by label.

        An empty window summarizes to all-zero fields.
        """
        if now_s is not None:
            self.prune(now_s)
        samples = self._select(label)
        count = len(samples)
        if count == 0:
            return WindowSummary(
                count=0,
                error_count=0,
                error_rate=0.0,
                min_ms=0.0,
                max_ms=0.0,
                mean_ms=0.0,
                p50_ms=0.0,
                p95_ms=0.0,
                p99_ms=0.0,
                rate_per_sec=0.0,
            )
        values = sorted(sample.value_ms for sample in samples)
        error_count = sum(1 for sample in samples if not sample.ok)
        return WindowSummary(
            count=count,
            error_count=error_count,
            error_rate=error_count / count,
            min_ms=values[0],
            max_ms=values[-1],
            mean_ms=math.fsum(values) / count,
            p50_ms=_percentile_sorted(values, 50.0),
            p95_ms=_percentile_sorted(values, 95.0),
            p99_ms=_percentile_sorted(values, 99.0),
            rate_per_sec=count / self.window_seconds,
        )

    def _select(self, label: str | None) -> list[MetricSample]:
        if label is None:
            return list(self._samples)
        return [sample for sample in self._samples if sample.label == label]
