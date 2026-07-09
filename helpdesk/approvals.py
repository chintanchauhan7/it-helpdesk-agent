"""Human-in-the-loop approval gate for sensitive actions.

The gate lives in code, not in the prompt: even if the model is tricked into
requesting a sensitive action (prompt injection via a ticket body, social
engineering in chat), the action cannot execute without a human decision.

Phase 1 simulates the IT-staff approver with a terminal prompt. Phase 4
replaces `request_approval` with a Slack message + approve/deny buttons —
the interface stays the same.
"""

from __future__ import annotations

from . import audit


def request_approval(action: str, details: str) -> bool:
    """Ask a human approver to allow or deny a sensitive action."""
    print("\n" + "=" * 60)
    print("  APPROVAL REQUIRED (simulated IT-staff console)")
    print(f"  Action : {action}")
    print(f"  Details: {details}")
    print("=" * 60)
    answer = input("  Approve this action? [y/N] ").strip().lower()
    approved = answer in ("y", "yes")
    audit.record(
        "approval_decision",
        action=action,
        details=details,
        approved=approved,
    )
    return approved
