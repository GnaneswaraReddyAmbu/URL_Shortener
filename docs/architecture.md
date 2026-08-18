# Architecture Overview

## 1) Runtime Components

- **API Layer (`url_shortener.app`)**: FastAPI endpoints for create, resolve, details, analytics.
- **Domain Service (`url_shortener.service`)**: short-code generation, expiration checks, click registration, idempotency handling.
- **Persistence (`url_shortener.repository`, `url_shortener.database`)**: SQLite-backed URL metadata, click logs, and idempotency keys.
- **Agentic Orchestration (`orchestration.*`)**: dependency-graph based SDLC workflow runner with gates, approvals, retries, fallback/rollback, audit events, and reliability metrics.

## 2) URL Shortener Data Flow

1. `POST /api/v1/urls` validates URL and optional alias.
2. Service checks idempotency key reuse and payload hash consistency.
3. Service retries short-code generation on collision (bounded retries).
4. URL mapping is persisted with optional expiration date.
5. `GET /{short_code}` resolves mapping, validates expiration, records click analytics, redirects.
6. Analytics endpoints aggregate clicks/referrers.

## 3) Agentic Orchestration Model

- **Graph model**: each SDLC stage is a `TaskNode` with explicit dependencies.
- **Entry gate**: checks requirement payload policy (domain + presence).
- **Parallel lanes**: tasks with satisfied dependencies run concurrently via thread pool.
- **Sync points**: downstream tasks wait for all upstream dependencies.
- **Approvals**: `requires_approval=True` blocks high-impact tasks unless human approvals are supplied.
- **Bounded retries**: task-level max retry count with retry telemetry.
- **Fallback**: failed `tests` can trigger fallback suite execution and recover the stage.
- **Rollback**: if primary and fallback paths both fail, rollback callback executes.
- **Safe stop**: execution can halt without forcing hard failure.
- **Exit gate**: blocks release unless required outputs + quality/security conditions pass.

## 4) Governance + Observability

- **Audit log** records gate decisions, task outcomes, retries, rollback/fallback events.
- **Decision lineage** stores parent task relationships and output fingerprints.
- **Reliability metrics** include success rate, retry frequency, rollback frequency, MTTR, end-to-end latency.
- **Dynamic re-plan helper** (`replan_on_change`) computes impacted tasks and re-queues them if upstream outputs change.
- Orchestrator tests cover fallback recovery, rollback execution, safe-stop, and re-plan controls.

## 5) Risk Controls

- Idempotency conflict protection to prevent duplicate mutation with divergent payloads.
- Expired URLs are not resolved.
- Entry/exit policy gates prevent partial or non-compliant release readiness.
- Human checkpoints are required before security gate and release readiness actions.

