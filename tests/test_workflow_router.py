"""Deterministic pytest coverage for the workflow_router DAG scheduler."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from workflow_router import (
    CycleError,
    DagGraph,
    DagScheduler,
    ExecutionPlan,
    ExecutionTrace,
    MissingDependencyError,
    RetryPolicy,
    TaskNode,
    TaskOutcome,
)


def _graph(*nodes: TaskNode) -> DagGraph:
    graph = DagGraph()
    for node in nodes:
        graph.add_node(node)
    return graph


def _ok_runner(calls: list | None = None):
    def runner(node: TaskNode, attempt: int) -> None:
        if calls is not None:
            calls.append((node.task_id, attempt))

    return runner


def test_empty_dag_plan_and_execution():
    graph = DagGraph()
    plan = graph.plan()
    assert plan.ordered_ids == ()
    assert plan.waves == ()
    trace = DagScheduler().execute(graph, _ok_runner())
    assert trace.succeeded is True
    assert trace.outcomes == {}


def test_single_node_plan_and_execution():
    graph = _graph(TaskNode("a"))
    plan = graph.plan()
    assert plan.ordered_ids == ("a",)
    assert plan.waves == (("a",),)
    trace = DagScheduler().execute(graph, _ok_runner())
    assert trace.succeeded is True
    assert trace.outcomes["a"].status == "succeeded"
    assert trace.outcomes["a"].attempts == 1


def test_linear_chain_ordering_and_waves():
    graph = _graph(
        TaskNode("c", depends_on=("b",)),
        TaskNode("b", depends_on=("a",)),
        TaskNode("a"),
    )
    plan = graph.plan()
    assert plan.ordered_ids == ("a", "b", "c")
    assert plan.waves == (("a",), ("b",), ("c",))


def test_diamond_graph_lexicographical_waves():
    graph = _graph(
        TaskNode("root"),
        TaskNode("zebra", depends_on=("root",)),
        TaskNode("apple", depends_on=("root",)),
        TaskNode("sink", depends_on=("zebra", "apple")),
    )
    plan = graph.plan()
    assert plan.ordered_ids == ("root", "apple", "zebra", "sink")
    assert plan.waves == (("root",), ("apple", "zebra"), ("sink",))


def test_self_dependency_rejected():
    with pytest.raises(ValueError, match="itself"):
        TaskNode("a", depends_on=("a",))


def test_duplicate_task_id_rejected():
    graph = _graph(TaskNode("a"))
    with pytest.raises(ValueError, match="duplicate task_id"):
        graph.add_node(TaskNode("a"))


def test_missing_dependency_fields():
    graph = _graph(TaskNode("a", depends_on=("ghost",)))
    with pytest.raises(MissingDependencyError) as excinfo:
        graph.validate()
    assert excinfo.value.task_id == "a"
    assert excinfo.value.missing_dependency == "ghost"


def test_multinode_cycle_path_verified():
    graph = _graph(
        TaskNode("a", depends_on=("c",)),
        TaskNode("b", depends_on=("a",)),
        TaskNode("c", depends_on=("b",)),
    )
    with pytest.raises(CycleError) as excinfo:
        graph.validate()
    cycle = excinfo.value.cycle
    assert cycle[0] == cycle[-1]
    assert set(cycle) == {"a", "b", "c"}
    with pytest.raises(CycleError):
        graph.plan()


def test_retry_policy_validation_and_delay_math():
    with pytest.raises(ValueError):
        RetryPolicy(max_attempts=0)
    with pytest.raises(ValueError):
        RetryPolicy(base_delay_s=-1.0)
    with pytest.raises(ValueError):
        RetryPolicy(backoff_factor=0.5)
    with pytest.raises(ValueError):
        RetryPolicy().delay_for_attempt(0)
    policy = RetryPolicy(max_attempts=3, base_delay_s=1.0, backoff_factor=2.0)
    assert policy.delay_for_attempt(1) == pytest.approx(1.0)
    assert policy.delay_for_attempt(2) == pytest.approx(2.0)
    assert policy.delay_for_attempt(3) == pytest.approx(4.0)


def test_retry_until_success_attempts_and_backoff():
    policy = RetryPolicy(max_attempts=3, base_delay_s=1.5, backoff_factor=2.0)
    graph = _graph(TaskNode("flaky", retry_policy=policy))
    calls: list[tuple[str, int]] = []

    def runner(node: TaskNode, attempt: int) -> None:
        calls.append((node.task_id, attempt))
        if attempt < 3:
            raise RuntimeError("boom")

    trace = DagScheduler().execute(graph, runner)
    outcome = trace.outcomes["flaky"]
    assert outcome.status == "succeeded"
    assert outcome.attempts == 3
    assert outcome.total_backoff_s == pytest.approx(1.5 + 3.0)
    assert calls == [("flaky", 1), ("flaky", 2), ("flaky", 3)]
    assert trace.succeeded is True


def test_retry_exhaustion_skips_downstream_branch_succeeds():
    failing = TaskNode("fail", retry_policy=RetryPolicy(max_attempts=2))
    graph = _graph(
        failing,
        TaskNode("child", depends_on=("fail",)),
        TaskNode("grandchild", depends_on=("child",)),
        TaskNode("independent"),
    )
    calls: list[tuple[str, int]] = []

    def runner(node: TaskNode, attempt: int) -> None:
        calls.append((node.task_id, attempt))
        if node.task_id == "fail":
            raise RuntimeError("always fails")

    trace = DagScheduler().execute(graph, runner)
    assert trace.outcomes["fail"].status == "failed"
    assert trace.outcomes["fail"].attempts == 2
    assert trace.outcomes["child"].status == "skipped"
    assert trace.outcomes["child"].attempts == 0
    assert trace.outcomes["child"].error == "upstream dependency failed"
    assert trace.outcomes["grandchild"].status == "skipped"
    assert trace.outcomes["independent"].status == "succeeded"
    assert trace.succeeded is False
    assert [c for c in calls if c[0] in ("child", "grandchild")] == []


def test_plan_and_trace_dict_json_serializable():
    graph = _graph(TaskNode("b", depends_on=("a",)), TaskNode("a"))
    plan = graph.plan()
    plan_dict = plan.to_dict()
    assert plan_dict == {
        "ordered_ids": ["a", "b"],
        "waves": [["a"], ["b"]],
    }
    trace = DagScheduler().execute(graph, _ok_runner())
    trace_dict = trace.to_dict()
    assert trace_dict["succeeded"] is True
    assert trace_dict["outcomes"]["a"]["status"] == "succeeded"
    json.dumps(plan_dict)
    json.dumps(trace_dict)
    assert isinstance(ExecutionPlan(ordered_ids=("a",), waves=(("a",),)).to_dict(), dict)
    assert isinstance(
        ExecutionTrace(
            plan=plan, outcomes={"a": TaskOutcome("a", "succeeded", 1, 0.0)}
        ).to_dict(),
        dict,
    )


def test_public_reexports():
    import workflow_router

    for name in (
        "CycleError",
        "MissingDependencyError",
        "RetryPolicy",
        "TaskNode",
        "TaskOutcome",
        "ExecutionPlan",
        "ExecutionTrace",
        "DagGraph",
        "DagScheduler",
    ):
        assert hasattr(workflow_router, name)
