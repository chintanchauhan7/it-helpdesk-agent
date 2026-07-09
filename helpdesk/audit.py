"""Append-only audit log.

Every tool execution — especially sensitive actions and approval decisions —
is recorded as one JSON line. In production this would ship to a SIEM or a
central log store; a local JSONL file keeps Phase 1 dependency-free.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

AUDIT_LOG_PATH = os.environ.get("HELPDESK_AUDIT_LOG", "audit.log")


def record(event: str, **details) -> None:
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        **details,
    }
    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
