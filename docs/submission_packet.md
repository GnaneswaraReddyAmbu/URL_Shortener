# Submission Packet

## 1) Assignment Acceptance Checklist

- [x] Working prototype runnable end-to-end
- [x] URL shortener core APIs implemented (create, resolve/redirect, details, analytics)
- [x] Reliability features implemented (bounded retries, idempotency, expiry handling)
- [x] Agentic orchestration layer with explicit dependency graph
- [x] Entry and exit gates implemented
- [x] Sequential and parallel execution with synchronization
- [x] Cross-stage context preservation and decision lineage
- [x] Human approval checkpoints for high-impact actions
- [x] Bounded retries, fallback, rollback, safe-stop controls
- [x] Policy guardrails for security/compliance/change control (prototype level)
- [x] Audit-grade observability artifacts (audit events + traceability + metrics)
- [x] Reliability metrics tracked (success rate, retry frequency, rollback frequency, MTTR, E2E latency)
- [x] Dynamic re-plan helper implemented and tested
- [x] Three scenarios covered: greenfield, brownfield, ambiguous
- [x] Test suite present and passing
- [x] Architecture overview and final engineering summary documented

## 2) Artifact Index

- Product code: `src/url_shortener/`
- Orchestration engine: `src/orchestration/`
- Scenario runner: `scripts/run_scenarios.py`
- API + orchestration tests: `tests/`
- Setup and usage: `README.md`
- Architecture: `docs/architecture.md`
- Scenario explanations: `docs/scenarios.md`
- Final rationale and traceability: `docs/final_engineering_summary.md`

## 3) Interview Demo Script (10-15 min)

1. Start with objective and architecture using `docs/architecture.md`.
2. Show requirement-to-task decomposition DAG in `src/orchestration/scenarios.py`.
3. Walk through orchestrator controls in `src/orchestration/orchestrator.py`:
   - approvals, gates, retries, fallback, rollback, safe-stop, metrics, lineage.
4. Run automated tests and call out key cases from `tests/test_orchestrator.py` and `tests/test_url_api.py`.
5. Run all scenarios via `scripts/run_scenarios.py` and explain outcomes:
   - greenfield `success`
   - brownfield `failed` with fallback + rollback events
   - ambiguous `failed_exit_gate` under governance
6. Close with risks/trade-offs/limitations from `docs/final_engineering_summary.md`.

## 4) Repro Commands

```bash
cd /Users/gnaneswarareddyambu/IdeaProjects/URL_Shortener
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -e '.[dev]'
pytest
PYTHONPATH=src python scripts/run_scenarios.py
```

## 5) Defensibility Notes

- Why explicit DAG: supports non-linear, stateful lifecycle execution and governance.
- Why approvals: enforces controlled autonomy with human oversight for high-impact steps.
- Why fallback + rollback: balances resilience with safety in brownfield regressions.
- Why detailed metrics and audit logs: provides traceability and operational confidence.

## 6) Known Non-Enterprise Gaps (Transparent Disclosure)

- Prototype persistence uses SQLite (not HA/distributed).
- No authN/authZ or external secret manager yet.
- Orchestrator state is in-memory and not resumable across process restarts.

## 7) Optional Next Hardening Sprint

- Add API auth, rate limiting, and tenant-level access control.
- Move storage to Postgres with migrations and operational backup strategy.
- Add OpenTelemetry traces, dashboards, and SLO-based alerts.
- Add CI security gates (SAST/dependency scan/license/SBOM).

