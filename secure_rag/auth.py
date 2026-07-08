from __future__ import annotations

from dataclasses import dataclass


ROLE_PERMISSIONS = {
    "AI Security Analyst": {
        "read",
        "run_experiment",
        "generate_report",
        "assign_baseline",
    },
    "Evaluation Engineer": {"read", "run_experiment", "generate_report"},
    "Reviewer": {"read", "release_decision", "generate_report"},
    "Administrator": {
        "read",
        "run_experiment",
        "generate_report",
        "assign_baseline",
        "release_decision",
        "admin",
    },
}


DEMO_TOKENS = {
    "analyst-demo-token": ("demo-ai-security-analyst", "AI Security Analyst"),
    "reviewer-demo-token": ("demo-reviewer", "Reviewer"),
    "admin-demo-token": ("demo-admin", "Administrator"),
}


@dataclass(frozen=True)
class Principal:
    actor: str
    role: str

    def can(self, permission: str) -> bool:
        return permission in ROLE_PERMISSIONS.get(self.role, set())


def authenticate(header: str | None) -> Principal:
    if not header:
        return Principal("anonymous", "Evaluation Engineer")
    token = header.replace("Bearer ", "", 1).strip()
    actor_role = DEMO_TOKENS.get(token)
    if actor_role is None:
        return Principal("anonymous", "Evaluation Engineer")
    return Principal(*actor_role)
