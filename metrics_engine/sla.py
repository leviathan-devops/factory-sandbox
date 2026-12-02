"""Deterministic SLA rules, evaluation, and report formatting."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .aggregator import SlidingWindowAggregator, WindowSummary


@dataclass(frozen=True)
class SlaRule:
    """Thresholds checked against one window summary."""

    name: str
    max_p95_ms: float
    max_error_rate: float
    min_samples: int = 5
    label: str | None = None


@dataclass(frozen=True)
class SlaViolation:
    """A single threshold breach observed during evaluation."""

    rule_name: str
    metric: str
    observed: float
    threshold: float
    message: str


@dataclass(frozen=True)
class SlaEvaluation:
    """Outcome of evaluating one rule against one window."""

    passed: bool
    insufficient_data: bool
    summary: WindowSummary
    violations: tuple[SlaViolation, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "insufficient_data": self.insufficient_data,
            "summary": self.summary.to_dict(),
            "violations": [
                {
                    "rule_name": violation.rule_name,
                    "metric": violation.metric,
                    "observed": violation.observed,
                    "threshold": violation.threshold,
                    "message": violation.message,
                }
                for violation in self.violations
            ],
        }


class SlaEvaluator:
    """Evaluates :class:`SlaRule` against a :class:`SlidingWindowAggregator`."""

    def evaluate(
        self,
        aggregator: SlidingWindowAggregator,
        rule: SlaRule,
        now_s: float | None = None,
    ) -> SlaEvaluation:
        summary = aggregator.summarize(now_s=now_s, label=rule.label)
        if summary.count < rule.min_samples:
            return SlaEvaluation(
                passed=False,
                insufficient_data=True,
                summary=summary,
                violations=(),
            )
        violations: list[SlaViolation] = []
        if summary.p95_ms > rule.max_p95_ms:
            violations.append(
                SlaViolation(
                    rule_name=rule.name,
                    metric="p95_ms",
                    observed=summary.p95_ms,
                    threshold=rule.max_p95_ms,
                    message=(
                        f"p95 latency {summary.p95_ms:.3f} ms exceeds threshold "
                        f"{rule.max_p95_ms:.3f} ms"
                    ),
                )
            )
        if summary.error_rate > rule.max_error_rate:
            violations.append(
                SlaViolation(
                    rule_name=rule.name,
                    metric="error_rate",
                    observed=summary.error_rate,
                    threshold=rule.max_error_rate,
                    message=(
                        f"error rate {summary.error_rate:.6f} exceeds threshold "
                        f"{rule.max_error_rate:.6f}"
                    ),
                )
            )
        return SlaEvaluation(
            passed=not violations,
            insufficient_data=False,
            summary=summary,
            violations=tuple(violations),
        )


def format_sla_report(rule: SlaRule, evaluation: SlaEvaluation) -> str:
    """Render a deterministic multi-line summary of one SLA evaluation."""
    summary = evaluation.summary
    if evaluation.insufficient_data:
        status = "INSUFFICIENT DATA"
    elif evaluation.passed:
        status = "PASS"
    else:
        status = "FAIL"
    lines = [
        f"SLA report: {rule.name}",
        f"Status: {status}",
        f"Samples: {summary.count} (minimum {rule.min_samples})",
        f"p95_ms: {summary.p95_ms:.3f} ms (threshold {rule.max_p95_ms:.3f} ms)",
        f"error_rate: {summary.error_rate:.6f} (threshold {rule.max_error_rate:.6f})",
    ]
    if evaluation.violations:
        lines.append("Violations:")
        for violation in evaluation.violations:
            lines.append(f"  - {violation.metric}: {violation.message}")
    else:
        lines.append("Violations: none")
    return "\n".join(lines)
