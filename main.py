"""CLI chat interface for the IT helpdesk agent.

Usage:
    export ANTHROPIC_API_KEY=sk-ant-...
    python main.py

Try these (mock employees — see helpdesk/mock_data.py):
    "My VPN keeps timing out"                      (alice@acme.com / E1001)
    "I'm locked out of my account"                 (bob@acme.com / E1002)
    "How do I set up MFA?"
    "I think someone signed into my account"       (should escalate, not fix)
"""

from __future__ import annotations

import sys

import anthropic

from helpdesk.agent import MODEL, HelpdeskAgent

BANNER = f"""
============================================================
  Acme IT Helpdesk Agent  (model: {MODEL})
  Type your issue. 'quit' to exit.
------------------------------------------------------------
  Mock employees you can role-play as:
    alice@acme.com / E1001   (Marketing, MFA enrolled)
    bob@acme.com   / E1002   (Finance, locked out, no MFA)
    carol@acme.com / E1003   (Engineering)
============================================================
"""


def main() -> int:
    print(BANNER)
    agent = HelpdeskAgent()

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            return 0

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit"):
            print("Bye!")
            return 0

        try:
            reply = agent.send(user_input)
        except anthropic.AuthenticationError:
            print(
                "\n[!] No valid Anthropic API key found.\n"
                "    Get one at https://platform.claude.com, then:\n"
                "      export ANTHROPIC_API_KEY=sk-ant-...\n"
                "    Everything else in this project (tools, mocks, tests)\n"
                "    runs without a key — see README."
            )
            return 1
        except anthropic.RateLimitError:
            print("\n[!] Rate limited — wait a moment and try again.")
            continue
        except anthropic.APIStatusError as exc:
            print(f"\n[!] API error {exc.status_code}: {exc.message}")
            continue
        except anthropic.APIConnectionError:
            print("\n[!] Network error — check your connection and try again.")
            continue

        print(f"\nAva: {reply}")


if __name__ == "__main__":
    sys.exit(main())
