# PolicyGuard

An AI answer can quote a real policy deadline but apply it to the wrong item. PolicyGuard checks individual claims against a reference policy and shows which passage it used for each verdict.

## Installation

Install Python 3.10 or newer and open a terminal in the project root, the folder containing this README. PolicyGuard uses only the Python standard library. No package installation or API keys are required.

## Run the examples

One command checks all three claims in the sample answer.

```bash
python -m policyguard.cli --reference-file examples/reference.txt --answer-file examples/answer.txt
```

If your system calls Python 3 `python3` or `py`, substitute that command for `python`.

## Three example cases

The [sample library policy](examples/reference.txt) lets members borrow books for 21 days and magazines for 7 days. Members cannot renew magazines. The [sample AI answer](examples/answer.txt) contains these claims in order.

| Claim | Expected verdict | Why |
| --- | --- | --- |
| Members can borrow books for 21 days. | `supported` | The book loan period matches the policy. |
| Members can renew magazines. | `not_supported` | The policy explicitly prohibits renewals for magazines. |
| Members can borrow magazines for 21 days. | `partially_supported` | Borrowing magazines is allowed, but the limit is 7 days. The 21-day limit applies to books. |

The first line of output should read `Overall verdict: PARTIALLY_SUPPORTED`. Each claim follows with its verdict, selected evidence, matched and missing terms, and explanation.

## Check your own answer

Replace the two example paths with your own UTF-8 text files, or pass text directly. Add `--json` to either command for structured output.

```bash
python -m policyguard.cli --reference "Shipping is free." --answer "Shipping is free, but returns are free." --json
```

## Run tests

```bash
python -m unittest discover -s tests -v
```

The tests cover the example command, claim splitting, evidence selection, conflicting numbers, negation and input validation.

## Design decisions

The checker uses explicit English word lists and rules so a reviewer can trace each verdict. It selects one policy excerpt per claim to avoid borrowing a number from a different rule. A conflict takes priority over keyword overlap because adding or removing a single word such as *not* can reverse a claim.

### How the checker works

1. Split the policy and answer on sentence boundaries, line breaks and semicolons. Strip common bullet markers. Split at *and*, *but*, *however* or *whereas* when both sides have a subject followed by a recognized verb. This keeps simple lists such as "name and address" together.
2. Lowercase text, normalize selected word forms and number words, and remove common filler words. Each distinct term counts once. Keep separate flags for negation and obligation.
3. Select one policy sentence or clause per claim. Rank shared topic words and actions ahead of other matching words and quantities. Generic terms such as "available" and "days" cannot establish relevance on their own. The checker never pools terms from different sentences.
4. Check negation, opposite terms such as *before* and *after*, and obligations. A clear conflict, an unsupported action from the action list, or no relevant evidence gives `not_supported`.
5. Compare quantities in order, including decimals, simple currency amounts, percentages and common time units. A changed or added quantity on a matching topic gives `partially_supported`. **A partial verdict does not validate the stated number.** The explanation reports both values. Omitting an obligation or a detected restriction such as *only* or *unless* also gives partial support.
6. For remaining claims, full term coverage gives `supported`. At least 30% coverage gives `partially_supported`. Lower coverage gives `not_supported`.

The overall verdict is `supported` if all claims are supported and `not_supported` if all are unsupported. Every other combination gives `partially_supported`.

## Reading the output

The CLI accepts inline text or UTF-8 files. Python callers can use `from policyguard import check_answer` and call `check_answer(reference_text, answer_text).to_dict()` for the same structure as `--json`.

- `evidence` contains the selected policy excerpt, or `null` when no relevant clause was found. An excerpt can contradict the claim.
- `matched_terms` and `missing_terms` use normalized forms.
- `confidence` is the fraction of distinct claim terms matched, rounded to two decimal places. It measures overlap only. A claim can score 1.0 and still contradict a negated policy.
- `explanation` describes the rule that determined the verdict.

## Limitations

This English lexical checker cannot establish semantic entailment. Use it for first-pass review and verify important decisions against the original policy.

- The word lists are deliberately small. Paraphrases, unfamiliar verbs, abbreviations and clauses with shared subjects can be missed.
- A single excerpt may leave out an exception or condition elsewhere. Similar rules for different audiences can lead to the wrong evidence choice.
- Negation applies to a whole extracted clause. Double negatives, reversed roles and complex conditions can produce incorrect verdicts.
- Quantity checks do not convert units, evaluate ranges or infer which object each value describes. Reordered values can trigger a mismatch. Only selected number words are normalized.

## What I would improve next

A rule can span two sentences. For example, “Members may renew books. This excludes reserved books.” The checker can miss the exception when it selects only the first sentence. I would add a regression test for “Members may renew reserved books” and check the next sentence for explicit exception phrases such as “This excludes”. I would also test that unrelated sentences cannot supply missing details.

## Project structure

- `policyguard/lexical.py` splits text and extracts normalized terms, quantities and policy markers.
- `policyguard/checker.py` selects evidence, assigns verdicts and builds results.
- `policyguard/cli.py` reads inputs and prints text or JSON.
- `policyguard/__init__.py` exports the public Python interface.
- `tests/test_checker.py` covers basic scenarios and the example CLI command. `tests/test_rules.py` exercises individual rules and edge cases.
- `examples/` contains a synthetic policy and answer.
- `AGENTS.md` contains development instructions.
