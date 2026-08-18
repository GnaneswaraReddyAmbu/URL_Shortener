from __future__ import annotations

from typing import Any

from orchestration.models import TaskNode
from orchestration.orchestrator import WorkflowDefinition
from orchestration.policies import entry_gate, exit_gate


def _requirement_task(context: dict[str, Any]) -> dict[str, Any]:
    text = context["requirement"]
    ambiguity = ["analytics window", "SLA", "retention"]
    return {"normalized_problem": text.strip(), "ambiguities": ambiguity}


def _design_task(context: dict[str, Any]) -> dict[str, Any]:
    return {
        "components": ["api", "storage", "orchestrator", "tests"],
        "data_flows": ["create->store", "resolve->redirect", "click->analytics"],
    }


def _implementation_task(context: dict[str, Any]) -> dict[str, Any]:
    return {"status": "done", "modules": ["url_shortener.app", "orchestration.orchestrator"]}


def _security_task(context: dict[str, Any]) -> dict[str, Any]:
    ambiguous_mode = context.get("mode") == "ambiguous"
    if ambiguous_mode:
        return {"status": "warn", "issues": ["PII retention period not approved"]}
    return {"status": "pass", "issues": []}


def _tests_task(context: dict[str, Any]) -> dict[str, Any]:
    if context.get("mode") == "brownfield" and context.get("simulate_break"):
        raise RuntimeError("Regression introduced in redirect flow")
    return {"status": "pass", "coverage": 0.87}


def _fallback_tests_task(context: dict[str, Any]) -> dict[str, Any]:
    if context.get("simulate_fallback_failure"):
        raise RuntimeError("Fallback smoke suite unavailable")
    return {"status": "pass", "coverage": 0.81, "mode": "fallback_suite"}


def _docs_task(context: dict[str, Any]) -> dict[str, Any]:
    return {"status": "updated", "artifacts": ["README.md", "docs/architecture.md"]}


def _release_task(context: dict[str, Any]) -> dict[str, Any]:
    return {"status": "approved", "risks": context.get("requirements", {}).get("ambiguities", [])}


def _rollback(context: dict[str, Any]) -> None:
    context["rollback_marker"] = "release_candidate_reverted"


def build_workflow(mode: str) -> WorkflowDefinition:
    tasks = {
        "requirements": TaskNode(id="requirements", description="Normalize requirement", action=_requirement_task),
        "design": TaskNode(id="design", description="System design", action=_design_task, depends_on={"requirements"}),
        "implementation": TaskNode(
            id="implementation",
            description="Implement feature",
            action=_implementation_task,
            depends_on={"design"},
            max_retries=2,
        ),
        "security_check": TaskNode(
            id="security_check",
            description="Security and compliance policy gate",
            action=_security_task,
            depends_on={"implementation"},
            requires_approval=True,
        ),
        "tests": TaskNode(
            id="tests",
            description="Run integration and regression tests",
            action=_tests_task,
            depends_on={"implementation"},
            max_retries=2,
            fallback_task="tests_fallback",
            rollback=_rollback,
        ),
        "tests_fallback": TaskNode(
            id="tests_fallback",
            description="Fallback smoke test suite",
            action=_fallback_tests_task,
            depends_on={"tests"},
        ),
        "docs": TaskNode(id="docs", description="Update docs", action=_docs_task, depends_on={"tests", "security_check"}),
        "release_readiness": TaskNode(
            id="release_readiness",
            description="Final go/no-go",
            action=_release_task,
            depends_on={"docs"},
            requires_approval=True,
        ),
    }
    return WorkflowDefinition(workflow_id=f"url-shortener-{mode}", tasks=tasks, entry_gate=entry_gate, exit_gate=exit_gate)


def run_scenario(
    mode: str,
    approvals: set[str],
    simulate_break: bool = False,
    simulate_fallback_failure: bool = False,
) -> dict[str, Any]:
    from orchestration.orchestrator import WorkflowOrchestrator

    orchestrator = WorkflowOrchestrator(max_workers=3)
    definition = build_workflow(mode)
    result = orchestrator.execute(
        definition,
        initial_context={
            "mode": mode,
            "simulate_break": simulate_break,
            "simulate_fallback_failure": simulate_fallback_failure,
            "requirement": "Build URL shortener with analytics and resilient delivery",
        },
        approvals=approvals,
    )
    return {
        "scenario": mode,
        "status": result.status,
        "metrics": result.metrics,
        "audit_events": len(result.audit_log),
        "lineage_events": len(result.lineage),
    }

