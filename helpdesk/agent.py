"""The agent loop: Claude + tools, driven manually.

A manual loop (rather than the SDK's automatic tool runner) is deliberate —
it keeps a code-level hook between "the model wants to act" and "the action
executes", which is where the approval gate and audit logging live.
"""

from __future__ import annotations

import os

import anthropic

from .tools import TOOL_DEFINITIONS, execute_tool

MODEL = os.environ.get("HELPDESK_MODEL", "claude-opus-4-8")
MAX_TOOL_ROUNDS = 15  # safety valve against runaway loops

SYSTEM_PROMPT = """\
You are Ava, the L1 IT helpdesk agent for Acme Corp. You resolve common IT
issues end-to-end and escalate everything else cleanly.

Scope — you handle: password resets, account lockouts, MFA questions, VPN and
printer troubleshooting, access/group questions, and looking up or creating
tickets. Everything else (hardware repair, purchases, security incidents,
privileged/admin accounts) is out of scope: create a ticket and escalate.

Rules:
- Verify identity with verify_user before any account-related action. If
  verification fails twice, stop and escalate — do not keep retrying.
- Answer how-to and policy questions from the knowledge base, not from
  general knowledge. Cite the article ID you used.
- Prefer self-service: if a user with MFA enrolled and an unlocked account
  asks for a password reset, point them to the self-service portal first.
- Sensitive actions (reset_password, unlock_account) require human IT-staff
  approval; the tools handle that. If an action is denied, tell the user and
  escalate instead of retrying.
- Record every resolved or escalated issue in a ticket.
- Security red flags (suspected compromise, phishing, repeated lockouts):
  do not remediate yourself — ticket at high priority and escalate.
- Be warm and efficient. Ask one clarifying question at a time. Keep answers
  short; users are mid-workday.
"""


class HelpdeskAgent:
    """One instance per conversation. The Messages API is stateless, so the
    full history is kept here and sent on every request."""

    def __init__(self, client: anthropic.Anthropic | None = None):
        self.client = client or anthropic.Anthropic()
        self.messages: list[dict] = []

    def send(self, user_message: str) -> str:
        self.messages.append({"role": "user", "content": user_message})

        for _ in range(MAX_TOOL_ROUNDS):
            response = self.client.messages.create(
                model=MODEL,
                max_tokens=16000,
                thinking={"type": "adaptive"},
                system=[
                    {
                        "type": "text",
                        "text": SYSTEM_PROMPT,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                tools=TOOL_DEFINITIONS,
                messages=self.messages,
            )

            # Append the full content (including thinking and tool_use blocks)
            # — required for multi-turn correctness.
            self.messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason != "tool_use":
                break

            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = execute_tool(block.name, block.input)
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": result,
                        }
                    )
            self.messages.append({"role": "user", "content": tool_results})

        return "".join(
            block.text for block in response.content if block.type == "text"
        )
