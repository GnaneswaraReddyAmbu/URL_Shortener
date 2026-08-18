from __future__ import annotations

from typing import Any


def entry_gate(context: dict[str, Any]) -> tuple[bool, str]:
    requirement = context.get("requirement")
    if not requirement:
        return False, "Missing requirement payload"
    if "url" not in requirement.lower():
        return False, "Requirement does not match URL domain"
    return True, "Requirement accepted"


def exit_gate(context: dict[str, Any]) -> tuple[bool, str]:
    required_nodes = ["requirements", "design", "implementation", "tests", "docs", "release_readiness"]
    missing = [node for node in required_nodes if node not in context]
    if missing:
        return False, f"Missing required output(s): {', '.join(missing)}"

    test_result = context.get("tests", {}).get("status")
    security_result = context.get("security_check", {}).get("status")
    if test_result != "pass":
        return False, "Tests did not pass"
    if security_result != "pass":
        return False, "Security policy check failed"
    return True, "Release criteria met"

