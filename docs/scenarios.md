# Scenario Coverage

## Greenfield Scenario

- **Input**: build URL shortener from scratch.
- **Decomposition**: requirements -> design -> implementation -> tests/security/docs -> release.
- **Orchestration behavior**: approvals provided for security/release, all tasks pass.
- **Validation**: exit gate passes with successful tests and security checks.

## Brownfield Scenario

- **Input**: enhancement introduces regression in redirect flow.
- **Decomposition**: same baseline graph with regression simulation in `tests` node.
- **Impacted modules/data flow**: `url_shortener.app` redirect endpoint, `url_shortener.service.resolve`, click tracking in `url_shortener.repository`, and analytics correctness.
- **Orchestration behavior**: bounded retries fail primary tests, fallback tests are attempted, fallback failure triggers rollback and workflow failure.
- **Validation**: reliability metrics capture retry/rollback frequency; audit log includes fallback and rollback events.

## Ambiguous Requirement Scenario

- **Input**: unclear compliance details around retention/privacy.
- **Decomposition**: requirement task records ambiguity set for downstream visibility.
- **Orchestration behavior**: security node requires approval; omission of approval blocks output chain.
- **Validation**: exit gate fails because critical stage outputs are missing/non-compliant.

