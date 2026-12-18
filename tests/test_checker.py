import json
from pathlib import Path
import subprocess
import sys
import unittest

from policyguard import check_answer


class TestPolicyGuard(unittest.TestCase):
    def test_example_cli(self):
        run = subprocess.run(
            [sys.executable, "-m", "policyguard.cli",
             "--reference-file", "examples/reference.txt",
             "--answer-file", "examples/answer.txt", "--json"],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True, text=True, check=True,
        )
        report = json.loads(run.stdout)
        self.assertEqual(report["overall_verdict"], "partially_supported")
        self.assertEqual(
            [claim["verdict"] for claim in report["claims"]],
            ["supported", "not_supported", "partially_supported"],
        )
        self.assertIn("7 days", report["claims"][2]["evidence"])

    def setUp(self):
        self.reference = "Customers can request a refund within 30 days of purchase."

    def test_supported_claim(self):
        result = check_answer(
            self.reference,
            "Customers can request a refund within 30 days of purchase.",
        )
        self.assertEqual(result.claims[0].verdict, "supported")

    def test_unsupported_claim(self):
        result = check_answer(
            self.reference,
            "Refunds are processed within five business days.",
        )
        self.assertEqual(result.claims[0].verdict, "not_supported")

    def test_partially_supported_claim(self):
        result = check_answer(self.reference, "Customers can request a refund online within 30 days.")
        self.assertEqual(result.claims[0].verdict, "partially_supported")
        self.assertIn("online", result.claims[0].missing_terms)

    def test_single_partial_claim_sets_overall_verdict(self):
        result = check_answer(self.reference, "Customers can request a refund within 90 days.")
        self.assertEqual(result.overall_verdict, "partially_supported")
        self.assertEqual(result.claims[0].evidence, self.reference)

    def test_compound_answer(self):
        result = check_answer(
            self.reference,
            "Customers can request a refund within 30 days, and refunds are processed within five business days.",
        )
        self.assertEqual([c.verdict for c in result.claims], ["supported", "not_supported"])
        self.assertEqual(result.overall_verdict, "partially_supported")

    def test_numeric_details_are_checked(self):
        result = check_answer(
            self.reference,
            "Customers can request a refund within 5 days.",
        )
        self.assertIn("5", result.claims[0].missing_terms)
        self.assertEqual(result.claims[0].verdict, "partially_supported")

    def test_empty_reference_is_rejected(self):
        with self.assertRaises(ValueError):
            check_answer("  ", "A claim.")


if __name__ == "__main__":
    unittest.main()
