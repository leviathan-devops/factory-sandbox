"""Deterministic retry-aware DAG executor (simulated backoff, no sleeping)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from workflow_router.graph import DagGraph, ExecutionPlan, TaskNode


@dataclass(frozen=True)
class TaskOutcome:
    """Per-task execution result."""

    task_id: str
    status: str  # "succeeded" | "failed" | "skipped"
    attempts: int
    total_backoff_s: float
    error: str | None = None

    def __post_init__(self) -> None:
        if self.status not in ("succeeded", "failed", "skipped"):
            raise ValueError(f"unknown status: {self.status!r}")

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "status": self.status,
            "attempts": self.attempts,
            "total_backoff_s": self.total_backoff_s,
            "error": self.error,
        }


@dataclass(frozen=True)
class ExecutionTrace:
    """Full execution result: plan plus per-task outcomes."""

    plan: ExecutionPlan
    outcomes: dict[str, TaskOutcome] = field(default_factory=dict)
    succeeded: bool = True

    def to_dict(self) -> dict:
        return {
            "plan": self.plan.to_dict(),
            "outcomes": {
                task_id: outcome.to_dict()
                for task_id, outcome in self.outcomes.items()
            },
            "succeeded": self.succeeded,
        }


class DagScheduler:
    """Executes a :class:`DagGraph` in deterministic topological order."""

    def execute(
        self, graph: DagGraph, runner: Callable[[TaskNode, int], None]
    ) -> ExecutionTrace:
        plan = graph.plan()
        nodes: dict[str, TaskNode] = dict(graph._nodes)  # same package, read-only use
        outcomes: dict[str, TaskOutcome] = {}
        for task_id in plan.ordered_ids:
            node = nodes[task_id]
            if any(
                outcomes[dep].status != "succeeded" for dep in node.depends_on
            ):
                outcomes[task_id] = TaskOutcome(
                    task_id=task_id,
                    status="skipped",
                    attempts=0,
                    total_backoff_s=0.0,
                    error="upstream dependency failed",
                )
                continue
            attempts = 0
            total_backoff = 0.0
            last_error: str | None = None
            policy = node.retry_policy
            for attempt in range(1, policy.max_attempts + 1):
                attempts = attempt
                try:
                    runner(node, attempt)
                except Exception as exc:  # noqa: BLE001 - record any runner failure
                    last_error = f"{type(exc).__name__}: {exc}"
                    if attempt < policy.max_attempts:
                        total_backoff += policy.delay_for_attempt(attempt)
                    continue
                last_error = None
                break
            if last_error is None:
                outcomes[task_id] = TaskOutcome(
                    task_id=task_id,
                    status="succeeded",
                    attempts=attempts,
                    total_backoff_s=total_backoff,
                    error=None,
                )
            else:
                if policy.max_attempts == 1:
                    total_backoff = 0.0
                outcomes[task_id] = TaskOutcome(
                    task_id=task_id,
                    status="failed",
                    attempts=attempts,
                    total_backoff_s=total_backoff,
                    error=last_error,
                )
        succeeded = all(o.status == "succeeded" for o in outcomes.values())
        return ExecutionTrace(plan=plan, outcomes=outcomes, succeeded=succeeded)
