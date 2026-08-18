from __future__ import annotations

from orchestration.scenarios import build_workflow
from orchestration.orchestrator import WorkflowOrchestrator


def test_greenfield_workflow_succeeds_with_approvals() -> None:
    orchestrator = WorkflowOrchestrator(max_workers=3)
    result = orchestrator.execute(
        build_workflow("greenfield"),
        initial_context={"requirement": "Build URL shortener with analytics and resilient delivery", "mode": "greenfield"},
        approvals={"security_check", "release_readiness"},
    )
    assert result.status == "success"
    assert result.metrics["success_rate"] > 0.0
    assert any(event.get("stage") == "entry_gate" for event in result.audit_log)


def test_brownfield_uses_rollback_on_failure() -> None:
    orchestrator = WorkflowOrchestrator(max_workers=3)
    result = orchestrator.execute(
        build_workflow("brownfield"),
        initial_context={
            "requirement": "Build URL shortener with analytics and resilient delivery",
            "mode": "brownfield",
            "simulate_break": True,
            "simulate_fallback_failure": True,
        },
        approvals={"security_check", "release_readiness"},
    )
    assert result.status == "failed"
    assert result.metrics["rollback_frequency"] > 0.0
    assert any(event.get("stage") == "rollback" for event in result.audit_log)


def test_ambiguous_path_fails_exit_gate_when_security_approval_missing() -> None:
    orchestrator = WorkflowOrchestrator(max_workers=3)
    result = orchestrator.execute(
        build_workflow("ambiguous"),
        initial_context={"requirement": "Build URL shortener with analytics and resilient delivery", "mode": "ambiguous"},
        approvals={"release_readiness"},
    )
    assert result.status in {"failed_exit_gate", "failed"}


def test_brownfield_recovers_when_fallback_succeeds() -> None:
    orchestrator = WorkflowOrchestrator(max_workers=3)
    result = orchestrator.execute(
        build_workflow("brownfield"),
        initial_context={
            "requirement": "Build URL shortener with analytics and resilient delivery",
            "mode": "brownfield",
            "simulate_break": True,
            "simulate_fallback_failure": False,
        },
        approvals={"security_check", "release_readiness"},
    )
    assert result.status == "success"
    assert any(event.get("stage") == "fallback" and event.get("event") == "recovered" for event in result.audit_log)


def test_safe_stop_returns_safe_stopped() -> None:
    orchestrator = WorkflowOrchestrator(max_workers=3)
    result = orchestrator.execute(
        build_workflow("greenfield"),
        initial_context={"requirement": "Build URL shortener with analytics and resilient delivery", "mode": "greenfield"},
        approvals={"security_check", "release_readiness"},
        safe_stop=True,
    )
    assert result.status == "safe_stopped"


def test_dynamic_replan_requeues_impacted_tasks() -> None:
    orchestrator = WorkflowOrchestrator(max_workers=3)
    workflow = build_workflow("greenfield")
    pending = {"release_readiness"}
    completed = {"requirements", "design", "implementation", "security_check", "tests", "docs", "release_readiness"}

    next_pending, next_completed, lineage = orchestrator.replan_on_change(
        definition=workflow,
        changed_task_id="implementation",
        pending=pending,
        completed=completed,
    )
    assert "security_check" in next_pending
    assert "tests" in next_pending
    assert "security_check" not in next_completed
    assert "tests" not in next_completed
    assert lineage["event"] == "dynamic_replan"


