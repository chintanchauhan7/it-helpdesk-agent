"""In-memory mock data simulating a company directory, ticket system, and knowledge base.

Phase 1 runs entirely against this module. In Phase 3 each store gets replaced
by a real integration (Entra ID / Okta, Jira Service Management, Confluence)
behind the same tool interface.
"""

from __future__ import annotations

import itertools

# --- Company directory (mock Entra ID / Okta) -------------------------------

DIRECTORY: dict[str, dict] = {
    "alice@acme.com": {
        "name": "Alice Nguyen",
        "employee_id": "E1001",
        "department": "Marketing",
        "account_status": "active",
        "mfa_enrolled": True,
        "locked": False,
        "groups": ["marketing-team", "vpn-users"],
    },
    "bob@acme.com": {
        "name": "Bob Patel",
        "employee_id": "E1002",
        "department": "Finance",
        "account_status": "active",
        "mfa_enrolled": False,
        "locked": True,
        "groups": ["finance-team"],
    },
    "carol@acme.com": {
        "name": "Carol Diaz",
        "employee_id": "E1003",
        "department": "Engineering",
        "account_status": "active",
        "mfa_enrolled": True,
        "locked": False,
        "groups": ["eng-team", "vpn-users", "github-users"],
    },
    "admin@acme.com": {
        "name": "IT Admin (privileged)",
        "employee_id": "E0001",
        "department": "IT",
        "account_status": "active",
        "mfa_enrolled": True,
        "locked": False,
        "groups": ["it-admins"],
        "privileged": True,  # the agent must never act on privileged accounts
    },
}

# --- Ticket store (mock Jira Service Management) -----------------------------

_ticket_counter = itertools.count(1004)

TICKETS: list[dict] = [
    {
        "id": "IT-1001",
        "requester": "alice@acme.com",
        "subject": "Cannot connect to VPN",
        "status": "open",
        "priority": "medium",
        "comments": ["User reports VPN client times out since Monday."],
    },
    {
        "id": "IT-1002",
        "requester": "bob@acme.com",
        "subject": "Locked out of account",
        "status": "open",
        "priority": "high",
        "comments": [],
    },
    {
        "id": "IT-1003",
        "requester": "carol@acme.com",
        "subject": "Request access to GitHub org",
        "status": "resolved",
        "priority": "low",
        "comments": ["Added to github-users group.", "Resolved by IT staff."],
    },
]


def next_ticket_id() -> str:
    return f"IT-{next(_ticket_counter)}"


# --- Knowledge base (mock Confluence / IT wiki) ------------------------------

KB_ARTICLES: list[dict] = [
    {
        "id": "KB-001",
        "title": "How to reset your password (self-service)",
        "body": (
            "Employees can reset their own password at https://password.acme.com "
            "using their enrolled MFA method. If MFA is not enrolled or the account "
            "is locked, the helpdesk must perform the reset after verifying identity."
        ),
        "tags": ["password", "reset", "self-service", "mfa"],
    },
    {
        "id": "KB-002",
        "title": "VPN troubleshooting checklist",
        "body": (
            "1) Confirm the user is in the 'vpn-users' group. 2) Ask the user to "
            "restart the GlobalConnect client. 3) Check they are on the corporate "
            "Wi-Fi or a stable network. 4) If the client shows 'certificate error', "
            "reinstall the VPN profile from https://it.acme.com/vpn. Escalate to "
            "Network team if the gateway health check fails."
        ),
        "tags": ["vpn", "network", "globalconnect", "remote"],
    },
    {
        "id": "KB-003",
        "title": "Account lockout policy",
        "body": (
            "Accounts lock after 5 failed sign-in attempts and auto-unlock after "
            "30 minutes. The helpdesk may unlock earlier after verifying the "
            "employee's identity. Repeated lockouts within 24 hours must be "
            "escalated to Security."
        ),
        "tags": ["lockout", "unlock", "account", "security"],
    },
    {
        "id": "KB-004",
        "title": "MFA enrollment guide",
        "body": (
            "Install the Authenticator app, sign in at https://mfa.acme.com, and "
            "scan the QR code. MFA is mandatory for VPN and email access. Users "
            "without MFA cannot use self-service password reset."
        ),
        "tags": ["mfa", "authenticator", "enrollment", "2fa"],
    },
    {
        "id": "KB-005",
        "title": "Requesting access to software and groups",
        "body": (
            "Access requests (GitHub, Figma, finance systems) require manager "
            "approval. Submit a request at https://it.acme.com/access. The helpdesk "
            "can check current group membership but must not grant access to "
            "finance or admin groups without an approved request."
        ),
        "tags": ["access", "groups", "software", "approval", "github"],
    },
    {
        "id": "KB-006",
        "title": "Printer setup on macOS and Windows",
        "body": (
            "Add printers via System Settings > Printers using the 'Follow-Me-Print' "
            "queue at print.acme.com. Badge in at any printer to release jobs. "
            "Driver issues: remove and re-add the queue."
        ),
        "tags": ["printer", "printing", "macos", "windows"],
    },
]
