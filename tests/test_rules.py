import json
import unittest

from policyguard import check_answer


def single(policy, answer):
    claim, = check_answer(policy, answer).claims
    return claim


class TestEvidence(unittest.TestCase):
    policy = "Refunds are available within 30 days. Exchanges are available within 90 days."

    def test_unrelated_deadline(self):
        result = single(self.policy, "Refunds are available within 90 days.")
        self.assertEqual(result.verdict, "partially_supported")
        self.assertEqual(result.evidence, "Refunds are available within 30 days.")
        self.assertIn("90", result.missing_terms)
        self.assertIn("30 day", result.explanation)
        self.assertIn("90 day", result.explanation)

    def test_matching_second_sentence(self):
        claim = "Exchanges are available within 90 days."
        result = single(self.policy, claim)
        self.assertEqual(result.evidence, claim)
        self.assertEqual(result.verdict, "supported")

    def test_equal_topics_use_quantity(self):
        result = single("Delivery takes 3 days. Delivery takes 5 days.", "Delivery takes 5 days.")
        self.assertEqual(result.verdict, "supported")
        self.assertEqual(result.evidence, "Delivery takes 5 days.")

    def test_generic_overlap_is_insufficient(self):
        for answer in ("Available within 30 days.", "30", "Repairs are available within 30 days.",
                       "Employees receive bonuses.", "The and it."):
            with self.subTest(answer=answer):
                result = single(self.policy, answer)
                self.assertEqual(result.verdict, "not_supported")
                self.assertIsNone(result.evidence)

    def test_action_must_match(self):
        result = single("Customers may request refunds.", "A refund is processed within five days.")
        self.assertEqual(result.verdict, "not_supported")
        self.assertIn("process", result.explanation)

    def test_normalization_and_duplicates(self):
        result = single(self.policy, "REFUND refund available within thirty days!")
        self.assertEqual(result.verdict, "supported")
        self.assertEqual(result.matched_terms.count("refund"), 1)

    def test_omitted_condition(self):
        result = single("Returns are allowed only if unopened.", "Returns are allowed.")
        self.assertEqual(result.verdict, "partially_supported")

    def test_prefer_direct_match_to_restricted_clause(self):
        result = single("Returns are allowed only if unopened. Returns are allowed.",
                        "Returns are allowed.")
        self.assertEqual(result.evidence, "Returns are allowed.")

    def test_json(self):
        data = json.loads(json.dumps(check_answer(self.policy, self.policy).to_dict()))
        self.assertEqual(data["overall_verdict"], "supported")
        self.assertEqual(len(data["claims"]), 2)
        self.assertEqual(data["claims"][0]["evidence"], self.policy.split(". ")[0] + ".")
        self.assertEqual(data["claims"][0]["confidence"], 1.0)


class TestQuantities(unittest.TestCase):
    def test_mismatches(self):
        for policy, answer in (
            ("30 days", "30 months"), ("five business days", "5 days"),
            ("10%", "20%"), ("2.5%", "2.6%"), ("$50", "$500"), ("$50", "€50"),
        ):
            with self.subTest(policy=policy, answer=answer):
                result = single(f"Refund limit is {policy}.", f"Refund limit is {answer}.")
                self.assertEqual(result.verdict, "partially_supported")
                self.assertIn("specifies", result.explanation)

    def test_added_quantity(self):
        result = single("Refunds are available.", "Refunds are available within 10 days.")
        self.assertEqual(result.verdict, "partially_supported")

    def test_decimal_percent(self):
        self.assertEqual(single("Discount is 2.5%.", "Discount is 2.5%.").verdict, "supported")

    def test_written_currency(self):
        result = single("Shipping costs $50.", "Shipping costs 50 dollars.")
        self.assertEqual(result.verdict, "supported")

    def test_multiple_deadlines_same_topic(self):
        policy = "Members request refunds within 30 days. Guests request refunds within 10 days."
        result = single(policy, "Guests request refunds within 30 days.")
        self.assertEqual(result.verdict, "partially_supported")
        self.assertTrue(result.evidence.startswith("Guests"))

    def test_multiple_values_swapped(self):
        result = single("Delivery costs $5 within 10 days.", "Delivery costs $10 within 5 days.")
        self.assertEqual(result.verdict, "partially_supported")


class TestConflicts(unittest.TestCase):
    def test_opposite_terms_in_either_direction(self):
        included = "Delivery is included."
        excluded = "Delivery is excluded."
        for policy, answer in ((included, excluded), (excluded, included)):
            with self.subTest(policy=policy):
                result = single(policy, answer)
                self.assertEqual(result.verdict, "not_supported")
                self.assertIn("opposite terms", result.explanation)

    def test_equivalent_prohibitions(self):
        self.assertEqual(single("Customers cannot cancel.", "Customers may not cancel.").verdict,
                         "supported")
        self.assertEqual(single("Refunds are prohibited.", "Refunds are not allowed.").verdict,
                         "supported")

    def test_omitted_obligation(self):
        self.assertEqual(single("Customers must pay.", "Customers may pay.").verdict,
                         "partially_supported")

    def test_opposite_meanings(self):
        for policy, answer in (
            ("Refunds are allowed.", "Refunds are not allowed."),
            ("Refunds are not allowed.", "Refunds are allowed."),
            ("Shipping isn't free.", "Shipping is free."),
            ("Customers cannot cancel.", "Customers can cancel."),
            ("Customers may cancel.", "Customers must cancel."),
            ("Returns are permitted.", "Returns are forbidden."),
            ("Tickets are refundable.", "Tickets are non-refundable."),
            ("Payment before delivery.", "Payment after delivery."),
        ):
            with self.subTest(policy=policy, answer=answer):
                result = single(policy, answer)
                self.assertEqual(result.verdict, "not_supported")
                self.assertIsNotNone(result.evidence)

    def test_matching_negation(self):
        for policy in ("Refunds are not allowed.", "There is no cancellation fee."):
            with self.subTest(policy=policy):
                self.assertEqual(single(policy, policy).verdict, "supported")

    def test_both_time_markers_in_same_rule(self):
        policy = "Pay after delivery but before registration."
        self.assertEqual(single(policy, policy).verdict, "supported")

    def test_negation_overrides_complete_overlap(self):
        claim = single("Refunds are never allowed.", "Refunds are allowed.")
        self.assertEqual(claim.confidence, 1.0)
        self.assertEqual(claim.verdict, "not_supported")
        self.assertIn("Negation", claim.explanation)


class TestExtraction(unittest.TestCase):
    def test_list_before_an_independent_clause(self):
        sentence = "Customers must provide name and address and shipping is free."
        result = check_answer(sentence, sentence)
        self.assertEqual([c.claim for c in result.claims],
                         ["Customers must provide name and address", "shipping is free."])

    def test_independent_clauses(self):
        policy = "Shipping is free. Returns are allowed."
        for separator in (", and ", " but ", ", however, ", " whereas ", "; ", ".\n"):
            with self.subTest(separator=separator):
                result = check_answer(policy, "Shipping is free" + separator + "returns are allowed.")
                self.assertEqual(len(result.claims), 2)
                self.assertEqual(result.overall_verdict, "supported")

    def test_keep_noun_lists(self):
        for sentence in ("Terms and conditions apply.", "Customers must provide name and address."):
            with self.subTest(sentence=sentence):
                self.assertEqual(single(sentence, sentence).claim, sentence)

    def test_bullets_and_blank_lines(self):
        result = check_answer("Shipping is free.", "- Returns are allowed.\n\n* Exchanges are free.")
        self.assertEqual([c.claim for c in result.claims], ["Returns are allowed.", "Exchanges are free."])
        self.assertEqual(result.overall_verdict, "not_supported")

    def test_blank_answer(self):
        for answer in ("   ", ";;;"):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                check_answer("Shipping is free.", answer)
