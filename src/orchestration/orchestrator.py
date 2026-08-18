from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

from orchestration.models import GateAction, TaskExecutionRecord, TaskNode, WorkflowResult


@dataclass
class WorkflowDefinition:
    workflow_id: str
    tasks: dict[str, TaskNode]
    entry_gate: GateAction
    exit_gate: GateAction


class WorkflowOrchestrator:
    def __init__(self, max_workers: int = 4) -> None:
        self.max_workers = max_workers

    def execute(
        self,
        definition: WorkflowDefinition,
        initial_context: dict[str, Any],
        approvals: Optional[set[str]] = None,
        safe_stop: bool = False,
    ) -> WorkflowResult:
        approvals = approvals or set()
        context = dict(initial_context)
        pending = set(definition.tasks.keys())
        completed: set[str] = set()
        failed = False

        outputs: dict[str, dict[str, Any]] = {}
        records: list[TaskExecutionRecord] = []
        lineage: list[dict[str, Any]] = []
        audit_log: list[dict[str, Any]] = []
        retries = 0
        rollbacks = 0

        start = datetime.utcnow()
        entry_allowed, entry_reason = definition.entry_gate(context)
        audit_log.append({"stage": "entry_gate", "allowed": entry_allowed, "reason": entry_reason, "at": start.isoformat()})
        if not entry_allowed:
            return self._finalize("blocked", start, outputs, audit_log, lineage, records, retries, rollbacks)

        while pending and not failed:
            ready = [task_id for task_id in pending if definition.tasks[task_id].depends_on.issubset(completed)]
            if not ready:
                failed = True
                audit_log.append(
                    {
                        "stage": "scheduler",
                        "event": "deadlock",
                        "reason": "No runnable tasks found. Check dependency graph.",
                        "at": datetime.utcnow().isoformat(),
                    }
                )
                break

            if safe_stop:
                audit_log.append({"stage": "control", "event": "safe_stop_requested", "at": datetime.utcnow().isoformat()})
                break

            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                future_map = {
                    executor.submit(self._run_task, definition.tasks[task_id], context, approvals): task_id for task_id in ready
                }
                for future in as_completed(future_map):
                    task_id = future_map[future]
                    node = definition.tasks[task_id]
                    result = future.result()
                    records.append(result["record"])
                    audit_log.extend(result["audit"])

                    if result["status"] == "success":
                        outputs[task_id] = result["output"]
                        context[task_id] = result["output"]
                        lineage.append(
                            {
                                "task_id": task_id,
                                "parents": sorted(node.depends_on),
                                "output_fingerprint": hash(str(result["output"])),
                                "at": datetime.utcnow().isoformat(),
                            }
                        )
                        completed.add(task_id)
                        pending.remove(task_id)
                    elif result["status"] == "skipped":
                        completed.add(task_id)
                        pending.remove(task_id)
                    else:
                        retries += result["retries"]
                        fallback_succeeded = False
                        if node.fallback_task and node.fallback_task in definition.tasks:
                            fallback_node = definition.tasks[node.fallback_task]
                            audit_log.append(
                                {
                                    "stage": "fallback",
                                    "task": task_id,
                                    "fallback_task": node.fallback_task,
                                    "event": "triggered",
                                    "at": datetime.utcnow().isoformat(),
                                }
                            )
                            fallback_result = self._run_task(fallback_node, context, approvals)
                            records.append(fallback_result["record"])
                            audit_log.extend(fallback_result["audit"])
                            retries += fallback_result["retries"]
                            if node.fallback_task in pending:
                                pending.remove(node.fallback_task)

                            if fallback_result["status"] == "success":
                                fallback_succeeded = True
                                outputs[node.fallback_task] = fallback_result["output"]
                                context[node.fallback_task] = fallback_result["output"]
                                outputs[task_id] = fallback_result["output"]
                                context[task_id] = fallback_result["output"]
                                completed.add(task_id)
                                pending.remove(task_id)
                                lineage.append(
                                    {
                                        "task_id": node.fallback_task,
                                        "parents": [task_id],
                                        "output_fingerprint": hash(str(fallback_result["output"])),
                                        "at": datetime.utcnow().isoformat(),
                                    }
                                )
                                audit_log.append(
                                    {
                                        "stage": "fallback",
                                        "task": task_id,
                                        "fallback_task": node.fallback_task,
                                        "event": "recovered",
                                        "at": datetime.utcnow().isoformat(),
                                    }
                                )

                        if not fallback_succeeded:
                            if node.rollback:
                                node.rollback(context)
                                rollbacks += 1
                                audit_log.append(
                                    {"stage": "rollback", "task": task_id, "status": "executed", "at": datetime.utcnow().isoformat()}
                                )
                            failed = True

        if not failed and not safe_stop:
            exit_allowed, exit_reason = definition.exit_gate(context)
            audit_log.append({"stage": "exit_gate", "allowed": exit_allowed, "reason": exit_reason, "at": datetime.utcnow().isoformat()})
            status = "success" if exit_allowed else "failed_exit_gate"
            failed = not exit_allowed
        elif safe_stop:
            status = "safe_stopped"
        else:
            status = "failed"

        return self._finalize(status, start, outputs, audit_log, lineage, records, retries, rollbacks)

    def replan_on_change(
        self,
        definition: WorkflowDefinition,
        changed_task_id: str,
        pending: set[str],
        completed: set[str],
    ) -> tuple[set[str], set[str], dict[str, Any]]:
        impacted = {task_id for task_id, node in definition.tasks.items() if changed_task_id in node.depends_on}
        lineage_event = {
            "event": "dynamic_replan",
            "changed_task": changed_task_id,
            "impacted_tasks": sorted(impacted),
            "at": datetime.utcnow().isoformat(),
        }
        for task_id in impacted:
            if task_id in completed:
                completed.remove(task_id)
                pending.add(task_id)
        return pending, completed, lineage_event

    def _run_task(self, node: TaskNode, context: dict[str, Any], approvals: set[str]) -> dict[str, Any]:
        attempts = 0
        audit: list[dict[str, Any]] = []
        started = datetime.utcnow()

        if node.requires_approval and node.id not in approvals:
            ended = datetime.utcnow()
            record = TaskExecutionRecord(node.id, "skipped", attempts=0, started_at=started, ended_at=ended, reason="approval_required")
            audit.append({"stage": "approval", "task": node.id, "status": "blocked", "at": ended.isoformat()})
            return {"status": "skipped", "output": {}, "record": record, "audit": audit, "retries": 0}

        while attempts < max(1, node.max_retries):
            attempts += 1
            try:
                output = node.action(context)
                ended = datetime.utcnow()
                record = TaskExecutionRecord(node.id, "success", attempts=attempts, started_at=started, ended_at=ended)
                audit.append({"stage": "task", "task": node.id, "status": "success", "attempt": attempts, "at": ended.isoformat()})
                return {"status": "success", "output": output, "record": record, "audit": audit, "retries": attempts - 1}
            except Exception as exc:
                audit.append(
                    {
                        "stage": "task",
                        "task": node.id,
                        "status": "retrying" if attempts < node.max_retries else "failed",
                        "attempt": attempts,
                        "error": str(exc),
                        "at": datetime.utcnow().isoformat(),
                    }
                )
                time.sleep(0.01)

        ended = datetime.utcnow()
        record = TaskExecutionRecord(node.id, "failed", attempts=attempts, started_at=started, ended_at=ended, reason="retry_exhausted")
        return {"status": "failed", "output": {}, "record": record, "audit": audit, "retries": attempts - 1}

    def _finalize(
        self,
        status: str,
        start: datetime,
        outputs: dict[str, dict[str, Any]],
        audit_log: list[dict[str, Any]],
        lineage: list[dict[str, Any]],
        records: list[TaskExecutionRecord],
        retries: int,
        rollbacks: int,
    ) -> WorkflowResult:
        end = datetime.utcnow()
        durations = [(rec.ended_at - rec.started_at).total_seconds() for rec in records] or [0.0]
        failed_count = len([rec for rec in records if rec.status == "failed"])
        metrics = {
            "success_rate": float(len([r for r in records if r.status == "success"]) / len(records)) if records else 0.0,
            "retry_frequency": float(retries / len(records)) if records else 0.0,
            "rollback_frequency": float(rollbacks / len(records)) if records else 0.0,
            "mttr_seconds": float(sum(durations) / max(1, failed_count)) if failed_count else 0.0,
            "end_to_end_latency_seconds": float((end - start).total_seconds()),
        }
        return WorkflowResult(
            status=status,
            started_at=start,
            ended_at=end,
            outputs=outputs,
            audit_log=audit_log,
            metrics=metrics,
            lineage=lineage,
            task_records=records,
        )

