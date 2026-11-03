# AI IT Helpdesk Agent

[![CI](https://github.com/chintanchauhan7/it-helpdesk-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/chintanchauhan7/it-helpdesk-agent/actions/workflows/ci.yml)

An AI agent that works like an L1 IT helpdesk engineer: it verifies identity, answers how-to questions from an internal knowledge base, diagnoses account/VPN issues, performs gated actions like password resets, files tickets, and escalates to humans when it should.

Built on the Claude API with a manual agentic tool-use loop, designed around one principle: **safety controls live in code, not in the prompt.**

```
User ──► CLI chat ──► Agent loop (Claude + adaptive thinking)
                          │  tool calls
                          ▼
              ┌───────────────────────────┐
              │ verify_user               │  identity gate (code-enforced)
              │ search_knowledge_base     │  answers come from runbooks
              │ get_account_status        │  read-only diagnostics
              │ get_ticket / create_ticket│  every issue leaves a record
              │ reset_password  ◄─┐       │  SENSITIVE: human approval
              │ unlock_account  ◄─┤       │  required before execution
              │ escalate_to_human │       │
              └───────────────────┼───────┘
                                  │
                       IT-staff approval prompt
                       + append-only audit log
```

## Why this is interesting (not just another chatbot)

- **Human-in-the-loop approval gate.** Sensitive actions (`reset_password`, `unlock_account`) cannot execute without an explicit human decision. The gate is a code path, so a prompt-injected or socially-engineered model request still can't bypass it.
- **Code-enforced identity verification.** Sensitive tools check in code that `verify_user` succeeded this session for the target account. If the model skips verification, the tool refuses.
- **Privileged-account blast-radius limit.** Admin accounts are refused at the tool layer, unconditionally.
- **Audit trail.** Every tool call and every approval decision is written to an append-only JSONL log.
- **Escalation as a first-class feature.** Security red flags, out-of-scope requests, and repeated failures are routed to humans with a ticket and a handoff summary.
- **Tested without spending a cent.** All the safety-critical logic is plain Python covered by unit tests that need no API key.

## Project structure

```
main.py                 CLI chat interface
helpdesk/
  agent.py              Agent loop (Claude, tools, conversation state)
  tools.py              Tool schemas + implementations + code-level guards
  approvals.py          Human approval gate (terminal prompt in Phase 1)
  audit.py              Append-only JSONL audit log
  mock_data.py          Mock directory, ticket store, knowledge base
tests/
  test_tools.py         Unit tests — run free, no API key needed
```

## Getting started

**Run the tests (free, no API key):**

```bash
python -m unittest discover tests -v
```

**Run the live agent (needs an Anthropic API key):**

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...   # https://platform.claude.com
python main.py
```

Things to try in the chat (mock employees are listed in the banner):

- `My VPN keeps timing out` — diagnoses via account status + KB runbook
- `I'm locked out of my account` (as bob@acme.com / E1002) — verifies identity, then asks for human approval before unlocking
- `Reset the password for admin@acme.com` — refused at the tool layer
- `I think someone else signed into my account` — escalates instead of remediating

**Run in Docker:**

```bash
docker build -t it-helpdesk-agent .
docker run -it --rm -e ANTHROPIC_API_KEY=sk-ant-... it-helpdesk-agent
```

The image runs as a non-root user and writes its audit log to `/app/logs/audit.log` (mount a volume there to keep it).

## CI

Every push and pull request runs the unit tests on Python 3.11, 3.12, and 3.13, then builds the Docker image and runs the tests again inside it. No API key is needed, so CI costs nothing.

## Cost

The **only** external cost is Claude API tokens for live chat — there are no other services, servers, or subscriptions. With prompt caching enabled (it is), a typical conversation costs a few cents on the default model; development/testing of the non-chat logic costs nothing. The model is configurable via `HELPDESK_MODEL` (default `claude-opus-4-8`; use `claude-haiku-4-5` for the cheapest live demo).

## Roadmap

This repo is **Phase 1** of a larger design:

| Phase | Scope | Status |
|---|---|---|
| 1 | Core agent loop, mocked tools, approval gate, audit log, tests | ✅ this repo |
| 2 | Real knowledge base (RAG over runbooks with citations) | planned |
| 3 | Real integrations: Jira/ServiceNow, Entra ID/Okta (read-only first, writes last, least-privilege) | planned |
| 4 | Slack/Teams bot; identity from SSO; approval buttons for IT staff | planned |
| 5 | Eval suite from historical tickets, tracing, injection hardening | planned |
| 6 | Shadow mode → pilot → graduated rollout | planned |

## Safety design notes

1. **The prompt is guidance; the code is law.** The system prompt tells the agent to verify identity and prefer self-service — but the tool layer independently enforces verification, privileged-account refusal, and human approval. Assume the model can be manipulated; design so it doesn't matter.
2. **Tool inputs are untrusted.** Every implementation validates its own arguments; errors are returned as data (`is_error`-style JSON) so the model can recover gracefully.
3. **Read-only by default.** Diagnostics are freely callable; state-changing actions are the narrow, gated exception.

## License

MIT
