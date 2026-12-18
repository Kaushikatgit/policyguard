"""Command-line interface for PolicyGuard."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .checker import check_answer


def _read_text(inline_text: str | None, file_path: str | None, label: str) -> str:
    if inline_text is not None:
        return inline_text
    if file_path is not None:
        try:
            return Path(file_path).read_text(encoding="utf-8")
        except OSError as exc:
            raise ValueError(f"Could not read {label} file: {exc}") from exc
    raise ValueError(f"Provide either --{label} or --{label}-file.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="policyguard",
        description="Check which parts of an AI answer are supported by a policy text.",
    )
    parser.add_argument("--reference", help="Reference policy text")
    parser.add_argument("--reference-file", help="Path to a text file containing the policy")
    parser.add_argument("--answer", help="AI-generated answer text")
    parser.add_argument("--answer-file", help="Path to a text file containing the answer")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        reference = _read_text(args.reference, args.reference_file, "reference")
        answer = _read_text(args.answer, args.answer_file, "answer")
        result = check_answer(reference, answer)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
        return 0

    print(f"Overall verdict: {result.overall_verdict.upper()}")
    for index, claim in enumerate(result.claims, start=1):
        print(f"\n{index}. {claim.claim}")
        print(f"   Verdict: {claim.verdict.upper()} ({claim.confidence:.0%} term overlap)")
        print(f"   Evidence: {claim.evidence or 'None'}")
        print(f"   Matched terms: {', '.join(claim.matched_terms) or 'None'}")
        print(f"   Missing terms: {', '.join(claim.missing_terms) or 'None'}")
        print(f"   Explanation: {claim.explanation}")
    print(f"\nNote: {result.note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
