"""Deterministic evidence selection and policy claim checks.

This is a transparent lexical checker, not a semantic entailment model. It is
intended as a small, dependency-free assignment implementation.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .lexical import RESTRICTIONS, Sentence, analyze, opposite_terms, split_claims


@dataclass
class ClaimResult:
    claim: str
    verdict: str
    confidence: float
    matched_terms: list[str]
    missing_terms: list[str]
    explanation: str
    evidence: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CheckResult:
    overall_verdict: str
    claims: list[ClaimResult]
    note: str = (
        "Confidence measures term overlap. Policy checks use simple lexical rules. "
        "Review important or ambiguous claims manually."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "overall_verdict": self.overall_verdict,
            "claims": [claim.to_dict() for claim in self.claims],
            "note": self.note,
        }


def _conflict(claim: Sentence, evidence: Sentence) -> str | None:
    if claim.negative != evidence.negative:
        return "Negation differs between the claim and the policy."
    opposites = opposite_terms(claim, evidence)
    if opposites:
        left, right = opposites
        return f"The policy and claim use opposite terms ({left} and {right})."
    if claim.obligation and not evidence.obligation:
        return "The claim states an obligation that the policy does not require."
    return None


def _best_evidence(claim: Sentence, policy: list[Sentence]) -> Sentence | None:
    """Rank topic and action matches ahead of incidental numbers and units."""
    def rank(sentence: Sentence) -> tuple[int, int, int, bool, bool, int]:
        shared = set(claim.terms).intersection(sentence.terms)
        return (
            len(claim.topics & sentence.topics),
            len(claim.actions & sentence.actions),
            sum(word.isalpha() for word in shared),
            claim.quantities == sentence.quantities,
            _conflict(claim, sentence) is None,
            -len(sentence.terms),
        )

    candidates = [
        sentence for sentence in policy
        if claim.topics & sentence.topics
        or (not claim.topics and claim.actions & sentence.actions)
    ]
    return max(candidates, key=rank, default=None)


def _verdict(
    claim: Sentence, evidence: Sentence, missing: list[str], coverage: float
) -> tuple[str, str]:
    conflict = _conflict(claim, evidence)
    if conflict:
        return "not_supported", conflict

    absent = claim.actions - evidence.actions
    if absent:
        return "not_supported", f"Evidence does not establish the action: {', '.join(sorted(absent))}."

    if claim.quantities and claim.quantities != evidence.quantities:
        expected = ", ".join(evidence.quantities) or "no quantity"
        actual = ", ".join(claim.quantities)
        return "partially_supported", f"Policy specifies {expected}. Claim specifies {actual}."

    if evidence.obligation and not claim.obligation:
        return "partially_supported", "The claim omits a policy obligation."
    if RESTRICTIONS.intersection(evidence.terms).difference(claim.terms):
        return "partially_supported", "The claim omits a possible policy restriction."
    if not missing:
        return "supported", "All meaningful claim terms match the selected evidence."
    if coverage >= 0.30:
        return "partially_supported", f"Evidence does not establish: {', '.join(missing)}."
    return "not_supported", "Too few claim terms match the selected evidence."


def _check_claim(text: str, policy: list[Sentence]) -> ClaimResult:
    claim = analyze(text)
    evidence = _best_evidence(claim, policy)
    if evidence is None:
        reason = "No relevant policy sentence found." if claim.terms else "No meaningful claim terms."
        return ClaimResult(text, "not_supported", 0.0, [], claim.terms, reason)

    matched = [term for term in claim.terms if term in evidence.terms]
    missing = [term for term in claim.terms if term not in evidence.terms]
    coverage = len(matched) / len(claim.terms)
    verdict, reason = _verdict(claim, evidence, missing, coverage)
    return ClaimResult(text, verdict, round(coverage, 2), matched, missing, reason, evidence.text)


def check_answer(reference_text: str, answer_text: str) -> CheckResult:
    """Compare each extracted claim with a single relevant policy clause."""
    if not reference_text or not reference_text.strip():
        raise ValueError("Reference text cannot be empty.")
    if not answer_text or not answer_text.strip():
        raise ValueError("Answer text cannot be empty.")

    policy = [analyze(sentence) for sentence in split_claims(reference_text)]
    fragments = split_claims(answer_text)
    if not fragments:
        raise ValueError("Answer text contains no claims.")
    claims = [_check_claim(claim, policy) for claim in fragments]

    verdicts = {claim.verdict for claim in claims}
    if verdicts == {"supported"}:
        overall = "supported"
    elif verdicts == {"not_supported"}:
        overall = "not_supported"
    else:
        overall = "partially_supported"

    return CheckResult(overall_verdict=overall, claims=claims)
