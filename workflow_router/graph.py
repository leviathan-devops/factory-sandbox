"""Deterministic DAG graph model: nodes, validation, and execution planning."""

from __future__ import annotations

from dataclasses import dataclass, field


class CycleError(ValueError):
    """Raised when dependency edges form a cycle."""

    def __init__(self, cycle: tuple[str, ...]) -> None:
        self.cycle: tuple[str, ...] = tuple(cycle)
        super().__init__(f"dependency cycle detected: {' -> '.join(self.cycle)}")


class MissingDependencyError(ValueError):
    """Raised when a task depends on an unknown task id."""

    def __init__(self, task_id: str, missing_dependency: str) -> None:
        self.task_id: str = task_id
        self.missing_dependency: str = missing_dependency
        super().__init__(
            f"task {task_id!r} depends on unknown task {missing_dependency!r}"
        )


@dataclass(frozen=True)
class RetryPolicy:
    """Retry configuration for a single task node."""

    max_attempts: int = 1
    base_delay_s: float = 0.0
    backoff_factor: float = 2.0

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if self.base_delay_s < 0:
            raise ValueError("base_delay_s must be >= 0")
        if self.backoff_factor < 1.0:
            raise ValueError("backoff_factor must be >= 1.0")

    def delay_for_attempt(self, attempt: int) -> float:
        """Backoff delay incurred after failed attempt ``attempt`` (1-based)."""
        if attempt < 1:
            raise ValueError("attempt must be >= 1")
        return self.base_delay_s * (self.backoff_factor ** (attempt - 1))


@dataclass(frozen=True)
class TaskNode:
    """A single unit of work plus its dependency edges."""

    task_id: str
    depends_on: tuple[str, ...] = ()
    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.task_id:
            raise ValueError("task_id must be non-empty")
        object.__setattr__(self, "depends_on", tuple(self.depends_on))
        object.__setattr__(self, "tags", tuple(self.tags))
        if self.task_id in self.depends_on:
            raise ValueError(f"task {self.task_id!r} cannot depend on itself")


@dataclass(frozen=True)
class ExecutionPlan:
    """Deterministic topological order plus parallel dependency waves."""

    ordered_ids: tuple[str, ...]
    waves: tuple[tuple[str, ...], ...]

    def to_dict(self) -> dict:
        return {
            "ordered_ids": list(self.ordered_ids),
            "waves": [list(wave) for wave in self.waves],
        }


class DagGraph:
    """Mutable builder over immutable :class:`TaskNode` values."""

    def __init__(self) -> None:
        self._nodes: dict[str, TaskNode] = {}

    def add_node(self, node: TaskNode) -> None:
        if node.task_id in self._nodes:
            raise ValueError(f"duplicate task_id: {node.task_id!r}")
        self._nodes[node.task_id] = node

    @property
    def node_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._nodes))

    def validate(self) -> None:
        # 1. Every dependency must exist.
        for task_id in sorted(self._nodes):
            node = self._nodes[task_id]
            for dep in node.depends_on:
                if dep not in self._nodes:
                    raise MissingDependencyError(task_id, dep)
        # 2. DFS cycle detection with exact cycle path extraction.
        visited: dict[str, int] = {}  # 1 = on stack, 2 = done
        stack: list[str] = []

        def visit(current: str) -> None:
            visited[current] = 1
            stack.append(current)
            for dep in sorted(self._nodes[current].depends_on):
                state = visited.get(dep, 0)
                if state == 1:
                    idx = stack.index(dep)
                    raise CycleError(tuple(stack[idx:] + [dep]))
                if state == 0:
                    visit(dep)
            stack.pop()
            visited[current] = 2

        for task_id in sorted(self._nodes):
            if visited.get(task_id, 0) == 0:
                visit(task_id)

    def plan(self) -> ExecutionPlan:
        self.validate()
        # Kahn's algorithm with lexicographical tie-breaking.
        indegree: dict[str, int] = {
            task_id: len(node.depends_on) for task_id, node in self._nodes.items()
        }
        dependents: dict[str, list[str]] = {task_id: [] for task_id in self._nodes}
        for task_id, node in self._nodes.items():
            for dep in node.depends_on:
                dependents[dep].append(task_id)
        ready: list[str] = sorted(
            [task_id for task_id, deg in indegree.items() if deg == 0]
        )
        ordered: list[str] = []
        # Level of each node = longest chain depth; waves group by level.
        level: dict[str, int] = {task_id: 0 for task_id in self._nodes}
        while ready:
            current = ready.pop(0)
            ordered.append(current)
            for child in sorted(dependents[current]):
                level[child] = max(level[child], level[current] + 1)
                indegree[child] -= 1
                if indegree[child] == 0:
                    ready.append(child)
            ready.sort()
        if len(ordered) != len(self._nodes):  # defensive; validate() catches cycles
            raise CycleError(tuple(ordered))
        max_level = max(level.values(), default=-1)
        waves: list[tuple[str, ...]] = []
        for depth in range(max_level + 1):
            wave = tuple(sorted([t for t, lv in level.items() if lv == depth]))
            if wave:
                waves.append(wave)
        return ExecutionPlan(ordered_ids=tuple(ordered), waves=tuple(waves))
