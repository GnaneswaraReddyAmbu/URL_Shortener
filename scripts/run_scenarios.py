from __future__ import annotations

import json

from orchestration.scenarios import run_scenario


def main() -> None:
    results = [
        run_scenario("greenfield", approvals={"security_check", "release_readiness"}),
        run_scenario(
            "brownfield",
            approvals={"security_check", "release_readiness"},
            simulate_break=True,
            simulate_fallback_failure=True,
        ),
        run_scenario("ambiguous", approvals={"release_readiness"}),
    ]
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

