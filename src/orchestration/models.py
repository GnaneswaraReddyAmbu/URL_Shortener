from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Optional

TaskAction = Callable[[dict[str, Any]], dict[str, Any]]
GateAction = Callable[[dict[str, Any]], tuple[bool, str]]
RollbackAction = Callable[[dict[str, Any]], None]


@dataclass
class TaskNode:
    id: str
    description: str
    action: TaskAction
    depends_on: set[str] = field(default_factory=set)
    requires_approval: bool = False
    max_retries: int = 1
    fallback_task: Optional[str] = None
    rollback: Optional[RollbackAction] = None


@dataclass
class TaskExecutionRecord:
    task_id: str
    status: str
    attempts: int
    started_at: datetime
    ended_at: datetime
    reason: Optional[str] = None


@dataclass
class WorkflowResult:
    status: str
    started_at: datetime
    ended_at: datetime
    outputs: dict[str, dict[str, Any]]
    audit_log: list[dict[str, Any]]
    metrics: dict[str, float]
    lineage: list[dict[str, Any]]
    task_records: list[TaskExecutionRecord]

