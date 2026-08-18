# Agentic URL Shortener Prototype

This repository provides a production-style URL shortener plus an agentic SDLC orchestration engine designed for interview evaluation.

## What is implemented

- URL shortener APIs (create, resolve/redirect, details, analytics)
- Persistence with SQLite (URLs, click events, idempotency keys)
- Reliability behaviors (bounded retries, idempotency conflict checks, expiration handling)
- Agentic workflow orchestration using an explicit dependency graph
- Entry/exit gates, sequential + parallel execution, synchronization points
- Human approval checkpoints for high-impact actions
- Retry/fallback/rollback/safe-stop controls
- Audit log, lineage, and reliability metrics (success rate, retry frequency, rollback frequency, MTTR, E2E latency)
- Scenario coverage for greenfield, brownfield, and ambiguous requirements

## Project layout

- `src/url_shortener/` - API + service + repository
- `src/orchestration/` - agentic workflow engine + scenario graph definitions
- `tests/` - API and orchestration tests
- `scripts/run_scenarios.py` - runner that executes all three scenarios
- `docs/architecture.md` - architecture and control flow
- `docs/scenarios.md` - scenario-specific behavior and validation
- `docs/final_engineering_summary.md` - requirement traceability, risks, assumptions, and limitations
- `docs/submission_packet.md` - acceptance checklist, artifact index, demo script, and reproducible commands

## Quick start

1. Create and activate a Python 3.9+ virtual environment.
2. Install project with dev dependencies.
3. Run tests.
4. Start the API.

```bash
cd /Users/gnaneswarareddyambu/IdeaProjects/URL_Shortener
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -e '.[dev]'
pytest
uvicorn url_shortener.app:app --reload
```

## API examples

```bash
curl -X POST "http://localhost:8000/api/v1/urls" \
  -H "Content-Type: application/json" \
  -d '{"url":"https://example.com/products","expires_in_days":30}'

curl -I "http://localhost:8000/<short_code>"

curl "http://localhost:8000/api/v1/urls/<short_code>"
curl "http://localhost:8000/api/v1/urls/<short_code>/analytics"
```

## Run orchestration scenarios

```bash
cd /Users/gnaneswarareddyambu/IdeaProjects/URL_Shortener
source .venv/bin/activate
PYTHONPATH=src python scripts/run_scenarios.py
```

## Testing approach

- API integration tests validate create -> resolve -> analytics flow.
- Idempotency tests validate replay behavior and conflict safety.
- Orchestrator tests validate successful greenfield execution.
- Orchestrator tests validate fallback recovery and rollback behavior on brownfield regression.
- Orchestrator tests validate ambiguous-path governance/approval blocking.
- Orchestrator tests validate safe-stop control and dynamic re-planning behavior.

## Assumptions

- SQLite is sufficient for prototype persistence.
- Service runs in a single process for this assignment.
- Requirement-to-code stages are represented by deterministic task functions.

## Trade-offs and limitations

- No distributed locks or multi-instance DB contention strategy.
- No authentication/authorization layer (would be required in production).
- In-memory orchestration state is not persisted across process restarts.
- Dynamic re-planning helper is implemented, but demo runner does not mutate upstream outputs mid-run.

