"""Deterministic pytest coverage for the metrics_engine package."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from metrics_engine import (
    MetricSample,
    SlaEvaluation,
    SlaEvaluator,
    SlaRule,
    SlaViolation,
    SlidingWindowAggregator,
    WindowSummary,
    format_sla_report,
)


def _record(
    aggregator: SlidingWindowAggregator,
    values: list[float],
    *,
    start_s: float = 0.0,
    step_s: float = 1.0,
    ok: bool = True,
    label: str = "default",
) -> None:
    for index, value in enumerate(values):
        aggregator.record(
            MetricSample(
                timestamp_s=start_s + index * step_s,
                value_ms=value,
                ok=ok,
                label=label,
            )
        )


# --- sample validation ------------------------------------------------------


def test_metric_sample_rejects_negative_timestamp() -> None:
    with pytest.raises(ValueError, match="timestamp_s"):
        MetricSample(timestamp_s=-1.0, value_ms=10.0)


def test_metric_sample_rejects_negative_value() -> None:
    with pytest.raises(ValueError, match="value_ms"):
        MetricSample(timestamp_s=0.0, value_ms=-0.5)
    sample = MetricSample(timestamp_s=0.0, value_ms=0.0)
    assert sample.ok is True
    assert sample.label == "default"


def test_aggregator_rejects_non_positive_parameters() -> None:
    with pytest.raises(ValueError, match="window_seconds"):
        SlidingWindowAggregator(window_seconds=0.0)
    with pytest.raises(ValueError, match="window_seconds"):
        SlidingWindowAggregator(window_seconds=-1.0)
    with pytest.raises(ValueError, match="max_samples"):
        SlidingWindowAggregator(max_samples=0)


# --- window summary ---------------------------------------------------------


def test_summarize_empty_window_is_all_zero() -> None:
    summary = SlidingWindowAggregator().summarize()
    assert summary == WindowSummary(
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


def test_percentile_on_empty_window_raises() -> None:
    aggregator = SlidingWindowAggregator()
    with pytest.raises(ValueError, match="empty"):
        aggregator.percentile(50.0)


def test_single_sample_percentile_and_mean_are_exact() -> None:
    aggregator = SlidingWindowAggregator()
    aggregator.record(MetricSample(timestamp_s=1.0, value_ms=42.0))
    assert aggregator.percentile(0.0) == 42.0
    assert aggregator.percentile(50.0) == 42.0
    assert aggregator.percentile(100.0) == 42.0
    summary = aggregator.summarize()
    assert summary.count == 1
    assert summary.error_count == 0
    assert summary.error_rate == 0.0
    assert summary.min_ms == 42.0
    assert summary.max_ms == 42.0
    assert summary.mean_ms == 42.0
    assert summary.p50_ms == 42.0
    assert summary.p95_ms == 42.0
    assert summary.p99_ms == 42.0
    assert summary.rate_per_sec == pytest.approx(1.0 / 60.0)


def test_multi_sample_percentiles_and_mean() -> None:
    aggregator = SlidingWindowAggregator()
    _record(aggregator, [10.0, 20.0, 30.0, 40.0, 50.0])
    assert aggregator.percentile(50.0) == 30.0
    assert aggregator.percentile(95.0) == pytest.approx(48.0)
    assert aggregator.percentile(99.0) == pytest.approx(49.6)
    summary = aggregator.summarize()
    assert summary.count == 5
    assert summary.min_ms == 10.0
    assert summary.max_ms == 50.0
    assert summary.mean_ms == 30.0
    assert summary.p50_ms == 30.0
    assert summary.p95_ms == pytest.approx(48.0)
    assert summary.p99_ms == pytest.approx(49.6)
    assert summary.rate_per_sec == pytest.approx(5.0 / 60.0)


def test_percentile_rejects_out_of_range_queries() -> None:
    aggregator = SlidingWindowAggregator()
    aggregator.record(MetricSample(timestamp_s=0.0, value_ms=1.0))
    for query in (-0.1, 100.1, float("nan")):
        with pytest.raises(ValueError):
            aggregator.percentile(query)


# --- eviction ---------------------------------------------------------------


def test_record_evicts_samples_older_than_window() -> None:
    aggregator = SlidingWindowAggregator(window_seconds=10.0)
    aggregator.record(MetricSample(timestamp_s=0.0, value_ms=0.0))
    aggregator.record(MetricSample(timestamp_s=5.0, value_ms=5.0))
    aggregator.record(MetricSample(timestamp_s=12.0, value_ms=12.0))
    summary = aggregator.summarize()
    assert summary.count == 2
    # values mirror timestamps, so the surviving range names the survivors
    assert summary.min_ms == 5.0
    assert summary.max_ms == 12.0


def test_prune_removes_expired_samples_and_returns_count() -> None:
    aggregator = SlidingWindowAggregator(window_seconds=10.0)
    aggregator.record(MetricSample(timestamp_s=4.0, value_ms=4.0))
    aggregator.record(MetricSample(timestamp_s=12.0, value_ms=12.0))
    assert aggregator.prune(3.0) == 0
    assert aggregator.prune(15.0) == 1
    summary = aggregator.summarize()
    assert summary.count == 1
    assert summary.min_ms == 12.0
    assert aggregator.prune(20.0) == 0
    assert aggregator.prune(30.0) == 1
    assert aggregator.summarize().count == 0


def test_summarize_with_now_s_prunes_before_aggregating() -> None:
    aggregator = SlidingWindowAggregator(window_seconds=10.0)
    _record(aggregator, [1.0, 2.0], start_s=0.0, step_s=5.0)
    summary = aggregator.summarize(now_s=20.0)
    assert summary.count == 0
    assert aggregator.summarize().count == 0


def test_ring_buffer_cap_evicts_oldest_samples_first() -> None:
    aggregator = SlidingWindowAggregator(window_seconds=1000.0, max_samples=3)
    _record(aggregator, [0.0, 1.0, 2.0, 3.0, 4.0])
    summary = aggregator.summarize()
    assert summary.count == 3
    assert summary.min_ms == 2.0
    assert summary.max_ms == 4.0


# --- label filtering --------------------------------------------------------


def test_label_filtering_across_mixed_labels() -> None:
    aggregator = SlidingWindowAggregator()
    aggregator.record(MetricSample(timestamp_s=1.0, value_ms=10.0, label="alpha"))
    aggregator.record(
        MetricSample(timestamp_s=2.0, value_ms=20.0, ok=False, label="alpha")
    )
    aggregator.record(MetricSample(timestamp_s=3.0, value_ms=300.0, label="beta"))
    alpha = aggregator.summarize(label="alpha")
    assert alpha.count == 2
    assert alpha.error_count == 1
    assert alpha.error_rate == 0.5
    assert alpha.min_ms == 10.0
    assert alpha.max_ms == 20.0
    assert alpha.mean_ms == 15.0
    assert aggregator.percentile(50.0, label="alpha") == 15.0
    beta = aggregator.summarize(label="beta")
    assert beta.count == 1
    assert beta.mean_ms == 300.0
    assert aggregator.summarize().count == 3
    assert aggregator.summarize(label="missing").count == 0


# --- SLA evaluation ---------------------------------------------------------


def test_sla_rule_passes_with_healthy_window() -> None:
    aggregator = SlidingWindowAggregator()
    _record(aggregator, [float(value) for value in range(10, 110, 10)])
    rule = SlaRule(name="latency", max_p95_ms=200.0, max_error_rate=0.1)
    evaluation = SlaEvaluator().evaluate(aggregator, rule)
    assert evaluation.passed is True
    assert evaluation.insufficient_data is False
    assert evaluation.violations == ()
    assert evaluation.summary.count == 10
    assert evaluation.summary.p95_ms == pytest.approx(95.5)


def test_sla_p95_breach_is_reported() -> None:
    aggregator = SlidingWindowAggregator()
    _record(aggregator, [500.0] * 10)
    rule = SlaRule(name="latency", max_p95_ms=100.0, max_error_rate=0.5)
    evaluation = SlaEvaluator().evaluate(aggregator, rule)
    assert evaluation.passed is False
    assert evaluation.insufficient_data is False
    assert len(evaluation.violations) == 1
    violation = evaluation.violations[0]
    assert isinstance(violation, SlaViolation)
    assert violation.rule_name == "latency"
    assert violation.metric == "p95_ms"
    assert violation.observed == pytest.approx(evaluation.summary.p95_ms)
    assert violation.threshold == 100.0
    assert "exceeds threshold" in violation.message


def test_sla_error_rate_breach_is_reported() -> None:
    aggregator = SlidingWindowAggregator()
    _record(aggregator, [10.0] * 7)
    _record(aggregator, [10.0] * 3, ok=False)
    rule = SlaRule(name="reliability", max_p95_ms=100.0, max_error_rate=0.2)
    evaluation = SlaEvaluator().evaluate(aggregator, rule)
    assert evaluation.passed is False
    assert evaluation.insufficient_data is False
    assert len(evaluation.violations) == 1
    violation = evaluation.violations[0]
    assert violation.metric == "error_rate"
    assert violation.observed == pytest.approx(0.3)
    assert violation.threshold == 0.2


def test_sla_combined_breach_reports_both_violations_in_order() -> None:
    aggregator = SlidingWindowAggregator()
    _record(aggregator, [900.0] * 6)
    _record(aggregator, [900.0] * 4, ok=False)
    rule = SlaRule(name="api-slo", max_p95_ms=100.0, max_error_rate=0.1)
    evaluation = SlaEvaluator().evaluate(aggregator, rule)
    assert evaluation.passed is False
    assert evaluation.insufficient_data is False
    assert [violation.metric for violation in evaluation.violations] == [
        "p95_ms",
        "error_rate",
    ]
    assert evaluation.summary.error_rate == pytest.approx(0.4)


def test_sla_insufficient_data_fails_without_violations() -> None:
    aggregator = SlidingWindowAggregator()
    _record(aggregator, [10.0, 20.0, 30.0])
    rule = SlaRule(name="latency", max_p95_ms=100.0, max_error_rate=0.1)
    evaluation = SlaEvaluator().evaluate(aggregator, rule)
    assert evaluation.passed is False
    assert evaluation.insufficient_data is True
    assert evaluation.violations == ()
    assert evaluation.summary.count == 3


def test_sla_rule_label_scopes_evaluation() -> None:
    aggregator = SlidingWindowAggregator()
    _record(aggregator, [10.0] * 6, label="alpha")
    _record(aggregator, [5000.0] * 6, label="beta")
    rule = SlaRule(
        name="alpha-only", max_p95_ms=100.0, max_error_rate=0.1, label="alpha"
    )
    evaluation = SlaEvaluator().evaluate(aggregator, rule)
    assert evaluation.passed is True
    assert evaluation.insufficient_data is False
    assert evaluation.summary.count == 6
    assert evaluation.summary.max_ms == 10.0


# --- serialization & reporting ---------------------------------------------


def test_to_dict_outputs_are_json_serializable() -> None:
    aggregator = SlidingWindowAggregator()
    _record(aggregator, [10.0, 20.0, 30.0, 40.0, 50.0])
    summary_payload = aggregator.summarize().to_dict()
    assert set(summary_payload) == {
        "count",
        "error_count",
        "error_rate",
        "min_ms",
        "max_ms",
        "mean_ms",
        "p50_ms",
        "p95_ms",
        "p99_ms",
        "rate_per_sec",
    }
    assert json.loads(json.dumps(summary_payload)) == summary_payload
    rule = SlaRule(name="latency", max_p95_ms=1.0, max_error_rate=0.0)
    evaluation = SlaEvaluator().evaluate(aggregator, rule)
    assert isinstance(evaluation, SlaEvaluation)
    evaluation_payload = evaluation.to_dict()
    assert set(evaluation_payload) == {
        "passed",
        "insufficient_data",
        "summary",
        "violations",
    }
    assert json.loads(json.dumps(evaluation_payload)) == evaluation_payload
    assert evaluation_payload["violations"][0]["metric"] == "p95_ms"
    assert evaluation_payload["summary"] == summary_payload


def test_format_sla_report_pass_case() -> None:
    aggregator = SlidingWindowAggregator()
    _record(aggregator, [float(value) for value in range(10, 110, 10)])
    rule = SlaRule(name="latency", max_p95_ms=200.0, max_error_rate=0.1)
    evaluation = SlaEvaluator().evaluate(aggregator, rule)
    report = format_sla_report(rule, evaluation)
    lines = report.splitlines()
    assert lines[0] == "SLA report: latency"
    assert lines[1] == "Status: PASS"
    assert lines[2] == "Samples: 10 (minimum 5)"
    assert lines[3] == "p95_ms: 95.500 ms (threshold 200.000 ms)"
    assert lines[4] == "error_rate: 0.000000 (threshold 0.100000)"
    assert lines[5] == "Violations: none"
    assert report == "\n".join(lines)


def test_format_sla_report_fail_case_lists_violations() -> None:
    aggregator = SlidingWindowAggregator()
    _record(aggregator, [900.0] * 6)
    _record(aggregator, [900.0] * 4, ok=False)
    rule = SlaRule(name="api-slo", max_p95_ms=100.0, max_error_rate=0.1)
    evaluation = SlaEvaluator().evaluate(aggregator, rule)
    lines = format_sla_report(rule, evaluation).splitlines()
    assert lines[1] == "Status: FAIL"
    violations_at = lines.index("Violations:")
    assert lines[violations_at + 1] == (
        "  - p95_ms: p95 latency 900.000 ms exceeds threshold 100.000 ms"
    )
    assert lines[violations_at + 2] == (
        "  - error_rate: error rate 0.400000 exceeds threshold 0.100000"
    )
    assert len(lines) == violations_at + 3


def test_format_sla_report_insufficient_data_case() -> None:
    aggregator = SlidingWindowAggregator()
    _record(aggregator, [10.0, 20.0])
    rule = SlaRule(name="latency", max_p95_ms=100.0, max_error_rate=0.1)
    evaluation = SlaEvaluator().evaluate(aggregator, rule)
    lines = format_sla_report(rule, evaluation).splitlines()
    assert lines[1] == "Status: INSUFFICIENT DATA"
    assert lines[2] == "Samples: 2 (minimum 5)"
    assert lines[-1] == "Violations: none"
