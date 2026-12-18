"""Small English text rules shared by claims and reference sentences."""

from __future__ import annotations

from dataclasses import dataclass
import re


def _sentences(text: str) -> list[str]:
    text = re.sub(r"(?m)^[ \t]*(?:[-*•]|\d+[.)])[ \t]+", "", text)
    parts = re.split(r"(?<=[.!?])\s+|[;\n]+", text)
    return [part.strip() for part in parts if part.strip()]


_VERB = re.compile(
    r"\b(?:is|are|was|were|can|cannot|must|may|should|will|has|have|"
    r"takes?|costs?|requires?|receives?|requests?|applies|apply|pays?)\b", re.I
)
_JOIN = re.compile(r",?\s+(?:and|but|however|whereas),?\s+", re.I)


def split_claims(text: str) -> list[str]:
    """Split only when both sides look like clauses with their own subjects."""
    claims = []
    for sentence in _sentences(text):
        start = 0
        for join in _JOIN.finditer(sentence):
            left = sentence[start:join.start()]
            # A later clause must not turn "name and address" into two claims.
            right = _JOIN.split(sentence[join.end():], maxsplit=1)[0]
            first = _VERB.search(left)
            second = _VERB.search(right)
            if first and first.start() and second and second.start():
                claims.append(left)
                start = join.end()
        claims.append(sentence[start:])
    return claims


_STOP = set("""
a an and are as at be been being by can could did do does for from had has
have he her hers him his i in into is it its may might must of on or our
ours she should that the their theirs them then there these they this those
to was we were what when where which who will with would within you your yours
""".split())

_FORMS = {
    "refunds": "refund", "customers": "customer", "purchases": "purchase",
    "requests": "request", "exchanges": "exchange", "returns": "return",
    "days": "day", "months": "month", "weeks": "week", "hours": "hour",
    "years": "year", "fees": "fee", "dollars": "dollar", "costs": "cost",
    "processed": "process", "processing": "process", "takes": "take",
    "permitted": "allowed", "prohibited": "forbidden", "nonrefundable": "non-refundable",
    "cancelling": "cancel", "canceling": "cancel",
}
_NUMBERS = dict(enumerate("zero one two three four five six seven eight nine ten eleven twelve".split()))
_NUMBERS.update({20: "twenty", 30: "thirty", 60: "sixty", 90: "ninety"})
_FORMS.update({word: str(number) for number, word in _NUMBERS.items()})

_QUANTITY = re.compile(
    r"([$£€]?)\s*\b(\d+(?:\.\d+)?)\b"
    r"(?:\s*(%|(?:business day|day|week|month|hour|year|percent|dollar)\b))?"
)
_UNITS = {"$": "dollar", "%": "percent", "£": "pound", "€": "euro"}
_ACTIONS = {"process", "request", "cancel", "receive", "pay", "ship", "deliver", "guaranteed"}
RESTRICTIONS = {"only", "if", "unless", "before", "after"}
_OPPOSITES = (
    ("eligible", "ineligible"),
    ("refundable", "non-refundable"),
    ("included", "excluded"),
    ("before", "after"),
)
_GENERIC = set("""
customer available business day week month hour year percent dollar pound euro cost take
allowed forbidden required mandatory not no never cannot without only if unless
within before after free eligible ineligible included excluded refundable non-refundable
""".split())


@dataclass
class Sentence:
    text: str
    terms: list[str]
    topics: set[str]
    actions: set[str]
    quantities: list[str]
    negative: bool
    obligation: bool


def opposite_terms(claim: Sentence, evidence: Sentence) -> tuple[str, str] | None:
    """Find a pair where each clause uses only the opposite of the other's term."""
    for left, right in _OPPOSITES:
        pair = {left, right}
        claimed = pair.intersection(claim.terms)
        found = pair.intersection(evidence.terms)
        if claimed and found and claimed.isdisjoint(found):
            return left, right
    return None


def _normalize(text: str) -> str:
    normalized = text.lower().replace("’", "'").replace("can't", "cannot")
    normalized = re.sub(r"n't\b", " not", normalized)
    normalized = re.sub(r"\b[a-z]+\b", lambda m: _FORMS.get(m[0], m[0]), normalized)
    normalized = re.sub(r"\bcannot\b", "can not", normalized)
    return re.sub(r"\bforbidden\b", "not allowed", normalized)


def analyze(text: str) -> Sentence:
    normalized = _normalize(text)
    quantities = []
    symbols = []
    for symbol, value, unit in _QUANTITY.findall(normalized):
        label = _UNITS.get(symbol or unit, unit)
        if symbol or unit == "%":
            symbols.append(label)
        if label and label != "percent" and value != "1":
            label += "s"
        quantities.append(f"{value} {label}".strip())

    words = re.findall(r"\d+(?:\.\d+)?|[a-z]+(?:-[a-z]+)*", normalized) + symbols
    terms = list(dict.fromkeys(w for w in words if w not in _STOP and (len(w) > 1 or w.isdigit())))
    content = {w for w in terms if w[0].isalpha()} - _GENERIC
    return Sentence(
        text, terms, content - _ACTIONS, content & _ACTIONS, quantities,
        bool(set(words) & {"no", "not", "never", "cannot", "without"}),
        bool(set(words) & {"must", "required", "mandatory"}),
    )
