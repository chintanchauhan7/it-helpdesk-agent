"""Tests for the tool layer. These run without an API key or network —
the safety-critical logic (guards, verification, approval gating) is plain
Python and must stay testable for free.

Run:  python -m unittest discover tests
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

# Point the audit log at a temp file before importing the package.
os.environ["HELPDESK_AUDIT_LOG"] = os.path.join(tempfile.gettempdir(), "helpdesk_test_audit.log")

from helpdesk import tools  # noqa: E402


class VerifyUserTests(unittest.TestCase):
    def setUp(self):
        tools._verified_users.clear()

    def test_valid_identity_verifies(self):
        result = tools.verify_user("alice@acme.com", "E1001")
        self.assertTrue(result["verified"])
        self.assertIn("alice@acme.com", tools._verified_users)

    def test_wrong_employee_id_fails(self):
        result = tools.verify_user("alice@acme.com", "E9999")
        self.assertFalse(result["verified"])
        self.assertNotIn("alice@acme.com", tools._verified_users)

    def test_unknown_email_fails(self):
        result = tools.verify_user("mallory@evil.com", "E1001")
        self.assertFalse(result["verified"])


class SensitiveActionGuardTests(unittest.TestCase):
    def setUp(self):
        tools._verified_users.clear()

    def test_reset_refused_without_verification(self):
        result = tools.reset_password("alice@acme.com", "forgot password")
        self.assertFalse(result["success"])
        self.assertIn("verified", result["error"])

    def test_privileged_account_always_refused(self):
        # Even a "verified" privileged account must be refused by the guard.
        tools._verified_users.add("admin@acme.com")
        result = tools.reset_password("admin@acme.com", "social engineering attempt")
        self.assertFalse(result["success"])
        self.assertIn("privileged", result["error"])

    def test_reset_executes_when_verified_and_approved(self):
        tools.verify_user("alice@acme.com", "E1001")
        with mock.patch("helpdesk.approvals.request_approval", return_value=True):
            result = tools.reset_password("alice@acme.com", "forgot password")
        self.assertTrue(result["success"])

    def test_reset_blocked_when_human_denies(self):
        tools.verify_user("alice@acme.com", "E1001")
        with mock.patch("helpdesk.approvals.request_approval", return_value=False):
            result = tools.reset_password("alice@acme.com", "forgot password")
        self.assertFalse(result["success"])
        self.assertIn("Denied", result["error"])

    def test_unlock_flips_locked_flag(self):
        tools.verify_user("bob@acme.com", "E1002")
        with mock.patch("helpdesk.approvals.request_approval", return_value=True):
            result = tools.unlock_account("bob@acme.com", "5 failed attempts")
        self.assertTrue(result["success"])
        self.assertFalse(tools.mock_data.DIRECTORY["bob@acme.com"]["locked"])


class KnowledgeBaseTests(unittest.TestCase):
    def test_vpn_query_finds_vpn_article(self):
        result = tools.search_knowledge_base("vpn keeps timing out")
        ids = [a["id"] for a in result["results"]]
        self.assertIn("KB-002", ids)

    def test_irrelevant_query_returns_empty(self):
        result = tools.search_knowledge_base("quarterly revenue forecast")
        self.assertEqual(result["results"], [])


class TicketTests(unittest.TestCase):
    def test_create_then_get_ticket(self):
        created = tools.create_ticket(
            requester="carol@acme.com",
            subject="Test issue",
            priority="low",
            notes="created by test",
        )
        self.assertTrue(created["created"])
        fetched = tools.get_ticket(created["ticket_id"])
        self.assertEqual(fetched["subject"], "Test issue")

    def test_unknown_ticket_returns_error(self):
        result = tools.get_ticket("IT-9999")
        self.assertIn("error", result)


class DispatchTests(unittest.TestCase):
    def test_unknown_tool_returns_error_json(self):
        result = json.loads(tools.execute_tool("not_a_tool", {}))
        self.assertIn("error", result)

    def test_bad_arguments_return_error_json(self):
        result = json.loads(tools.execute_tool("get_ticket", {"wrong_arg": 1}))
        self.assertIn("error", result)


if __name__ == "__main__":
    unittest.main()
