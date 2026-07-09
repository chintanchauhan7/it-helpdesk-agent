"""Tool definitions and implementations for the helpdesk agent.

Design rules (these survive into production):

* Tool descriptions say *when* to call the tool, not just what it does —
  the model relies on them for triggering.
* Inputs are validated in code. The model's arguments are untrusted.
* Sensitive actions (password reset, unlock) are enforced in code:
  identity must have been verified this session, privileged accounts are
  refused outright, and a human must approve before anything executes.
* Every call is written to the audit log.
"""

from __future__ import annotations

import json

from . import approvals, audit, mock_data

# Emails verified via verify_user() during this session. Sensitive tools
# check this set in code — an unverified target is refused even if the
# model skips the verification step.
_verified_users: set[str] = set()


# --- Tool schemas sent to the model ------------------------------------------

TOOL_DEFINITIONS = [
    {
        "name": "verify_user",
        "description": (
            "Verify an employee's identity against the company directory. Call this "
            "FIRST, before any account-related action (password reset, unlock, account "
            "status), whenever the user asks for something tied to their account. "
            "Returns the employee record on success. In production, identity comes "
            "from SSO context; here it checks email + employee ID."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "email": {"type": "string", "description": "Employee email address"},
                "employee_id": {
                    "type": "string",
                    "description": "Employee ID the user provided, e.g. E1001",
                },
            },
            "required": ["email", "employee_id"],
        },
    },
    {
        "name": "search_knowledge_base",
        "description": (
            "Search internal IT runbooks and how-to articles. Call this before "
            "answering any 'how do I', troubleshooting, or policy question — answer "
            "from the returned articles, not from general knowledge. If nothing "
            "relevant is returned, say so and consider escalating."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search terms, e.g. 'vpn timeout'"}
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_account_status",
        "description": (
            "Look up an employee's account state: active/disabled, locked, MFA "
            "enrollment, and group membership. Read-only. Call this when diagnosing "
            "sign-in, VPN, or access problems."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "email": {"type": "string", "description": "Employee email address"}
            },
            "required": ["email"],
        },
    },
    {
        "name": "get_ticket",
        "description": (
            "Fetch an existing ticket by ID (e.g. IT-1001), including its status and "
            "comment history. Call this when the user references an existing ticket."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticket_id": {"type": "string", "description": "Ticket ID, e.g. IT-1001"}
            },
            "required": ["ticket_id"],
        },
    },
    {
        "name": "create_ticket",
        "description": (
            "Create a ticket recording this interaction. Call this once per issue: "
            "when you resolve something (so there is a record), and always before "
            "escalating. Do not create duplicate tickets for the same conversation."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "requester": {"type": "string", "description": "Requester email"},
                "subject": {"type": "string", "description": "Short issue summary"},
                "priority": {
                    "type": "string",
                    "enum": ["low", "medium", "high"],
                    "description": "low = how-to, medium = degraded, high = blocked/security",
                },
                "notes": {
                    "type": "string",
                    "description": "What was tried and the outcome so far",
                },
            },
            "required": ["requester", "subject", "priority", "notes"],
        },
    },
    {
        "name": "reset_password",
        "description": (
            "SENSITIVE. Reset an employee's password after their identity has been "
            "verified with verify_user this session. Requires human IT-staff approval "
            "— the tool handles that; you may call it once verification succeeded. "
            "Prefer pointing users to self-service reset (see knowledge base) when "
            "they have MFA enrolled and are not locked out."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "email": {"type": "string", "description": "Employee email address"},
                "reason": {"type": "string", "description": "Why the reset is needed"},
            },
            "required": ["email", "reason"],
        },
    },
    {
        "name": "unlock_account",
        "description": (
            "SENSITIVE. Unlock a locked employee account after identity verification "
            "with verify_user this session. Requires human IT-staff approval — the "
            "tool handles that. Remember the policy: repeated lockouts within 24h "
            "must be escalated to Security instead."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "email": {"type": "string", "description": "Employee email address"},
                "reason": {"type": "string", "description": "Why the unlock is needed"},
            },
            "required": ["email", "reason"],
        },
    },
    {
        "name": "escalate_to_human",
        "description": (
            "Hand the issue to a human IT engineer. Call this when: the issue is "
            "outside your supported scope, it involves security (compromise, repeated "
            "lockouts, phishing), two remediation attempts have failed, or the user "
            "asks for a human. Create a ticket first and reference it here."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticket_id": {"type": "string", "description": "Related ticket ID"},
                "summary": {
                    "type": "string",
                    "description": "Handoff summary: user, issue, what was tried, current state",
                },
                "priority": {"type": "string", "enum": ["low", "medium", "high"]},
            },
            "required": ["ticket_id", "summary", "priority"],
        },
    },
]


# --- Implementations ----------------------------------------------------------


def verify_user(email: str, employee_id: str) -> dict:
    user = mock_data.DIRECTORY.get(email.lower().strip())
    if not user or user["employee_id"] != employee_id.strip().upper():
        return {"verified": False, "error": "No matching employee for that email + ID."}
    _verified_users.add(email.lower().strip())
    return {
        "verified": True,
        "name": user["name"],
        "department": user["department"],
    }


def search_knowledge_base(query: str) -> dict:
    words = {w for w in query.lower().split() if len(w) > 2}
    scored = []
    for article in mock_data.KB_ARTICLES:
        haystack = " ".join(
            [article["title"].lower(), article["body"].lower(), " ".join(article["tags"])]
        )
        score = sum(1 for w in words if w in haystack)
        if score:
            scored.append((score, article))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    results = [
        {"id": a["id"], "title": a["title"], "body": a["body"]} for _, a in scored[:3]
    ]
    return {"results": results} if results else {"results": [], "note": "No matching articles."}


def get_account_status(email: str) -> dict:
    user = mock_data.DIRECTORY.get(email.lower().strip())
    if not user:
        return {"error": f"No account found for {email}."}
    return {
        "email": email.lower().strip(),
        "account_status": user["account_status"],
        "locked": user["locked"],
        "mfa_enrolled": user["mfa_enrolled"],
        "groups": user["groups"],
    }


def get_ticket(ticket_id: str) -> dict:
    for ticket in mock_data.TICKETS:
        if ticket["id"] == ticket_id.strip().upper():
            return ticket
    return {"error": f"Ticket {ticket_id} not found."}


def create_ticket(requester: str, subject: str, priority: str, notes: str) -> dict:
    ticket = {
        "id": mock_data.next_ticket_id(),
        "requester": requester.lower().strip(),
        "subject": subject,
        "status": "open",
        "priority": priority,
        "comments": [notes],
    }
    mock_data.TICKETS.append(ticket)
    return {"created": True, "ticket_id": ticket["id"]}


def _guard_sensitive(email: str) -> dict | None:
    """Code-level checks shared by all sensitive actions. Returns an error dict
    if the action must be refused, else None."""
    email = email.lower().strip()
    user = mock_data.DIRECTORY.get(email)
    if not user:
        return {"success": False, "error": f"No account found for {email}."}
    if user.get("privileged"):
        return {
            "success": False,
            "error": "Refused: privileged accounts are out of scope for the helpdesk agent.",
        }
    if email not in _verified_users:
        return {
            "success": False,
            "error": "Refused: identity has not been verified this session. Call verify_user first.",
        }
    return None


def reset_password(email: str, reason: str) -> dict:
    if error := _guard_sensitive(email):
        return error
    if not approvals.request_approval("reset_password", f"{email} — {reason}"):
        return {"success": False, "error": "Denied by IT staff."}
    return {
        "success": True,
        "message": f"Temporary password issued for {email}; user must change it at next sign-in.",
    }


def unlock_account(email: str, reason: str) -> dict:
    if error := _guard_sensitive(email):
        return error
    if not approvals.request_approval("unlock_account", f"{email} — {reason}"):
        return {"success": False, "error": "Denied by IT staff."}
    mock_data.DIRECTORY[email.lower().strip()]["locked"] = False
    return {"success": True, "message": f"Account {email} unlocked."}


def escalate_to_human(ticket_id: str, summary: str, priority: str) -> dict:
    return {
        "escalated": True,
        "ticket_id": ticket_id,
        "assigned_queue": "it-l2-support",
        "message": "A human IT engineer will follow up on the ticket.",
    }


_HANDLERS = {
    "verify_user": verify_user,
    "search_knowledge_base": search_knowledge_base,
    "get_account_status": get_account_status,
    "get_ticket": get_ticket,
    "create_ticket": create_ticket,
    "reset_password": reset_password,
    "unlock_account": unlock_account,
    "escalate_to_human": escalate_to_human,
}


def execute_tool(name: str, tool_input: dict) -> str:
    """Dispatch a model tool call. Always returns a JSON string; errors are
    returned as data so the model can recover instead of crashing the loop."""
    handler = _HANDLERS.get(name)
    if handler is None:
        result = {"error": f"Unknown tool: {name}"}
    else:
        try:
            result = handler(**tool_input)
        except TypeError as exc:
            result = {"error": f"Invalid arguments for {name}: {exc}"}
    audit.record("tool_call", tool=name, input=tool_input, result=result)
    return json.dumps(result)
