"""Keyword baseline: a deterministic, explainable ticket classifier (docs/evaluation.md).

It exists to be measured against, so the LLM's value is judged against something real. It's an
`InterpretationProvider`, so it runs through exactly the same pipeline and metrics as an LLM.

How it works, all on lower-cased ticket text (subject + body):
- **Subcategory:** ordered rules, first match wins; specific before general. The category
  follows from the subcategory. No match: `other` / `unclassifiable`.
- **Intent:** the usual intent for the subcategory, with a few keyword overrides.
- **Sentiment:** small word lists; very negative words win over negative, negative over positive.
- **Priority:** the taxonomy's priority definitions applied to the subcategory and a few time
  cues ("now", "tomorrow"...). Sentiment is never used.
- **Entities:** booking references and euro amounts by regular expression; nothing else.

The rules come from the taxonomy's definitions and examples, not from tuning on evaluation
data. The `summary` names the rule that fired, so every prediction is explainable.
"""

import re
from dataclasses import dataclass

from supportpilot.domain.models import RawInterpretation, TicketText
from supportpilot.domain.ports import ProviderResult
from supportpilot.domain.taxonomy import SUBCATEGORIES, Intent, Priority, Sentiment, Subcategory

BASELINE_MODEL = "keyword-baseline"
BASELINE_RULES_VERSION = "keyword-rules-v1"

S = Subcategory


@dataclass(frozen=True)
class Rule:
    subcategory: Subcategory
    pattern: re.Pattern[str]


def _rule(subcategory: Subcategory, *patterns: str) -> Rule:
    return Rule(subcategory, re.compile("|".join(f"(?:{p})" for p in patterns)))


# Ordered: the first rule that matches decides the subcategory.
RULES: tuple[Rule, ...] = (
    _rule(
        S.SPAM,
        r"click here",
        r"you'?ve won",
        r"\bseo\b",
        r"bank details",
        r"free (audit|cruise|gift)",
    ),
    _rule(S.VEHICLE_THEFT, r"\bstolen\b", r"car is (gone|missing)", r"car has been taken"),
    _rule(S.VEHICLE_BREAK_IN, r"broken into", r"break-?in", r"window was smashed"),
    _rule(S.VEHICLE_DAMAGE, r"\bdent\b", r"\bscratch", r"\bdamage"),
    _rule(S.LOST_PROPERTY, r"\bleft my\b", r"\blost my\b", r"went missing", r"\bdropped\b"),
    _rule(S.KEYS_ISSUE, r"\bkeys?\b"),
    _rule(S.VEHICLE_NOT_READY, r"car (still )?(isn'?t|is not) (here|ready)", r"waiting for my car"),
    _rule(S.EXTRA_CHARGE_ON_RETURN, r"\bextra\b.*\b(fee|charge|eur|pay)", r"\blate fee\b"),
    _rule(
        S.SHUTTLE_NOT_ARRIVED,
        r"shuttle.*(hasn'?t|has not|didn'?t|not here|no show|still)",
        r"no shuttle",
    ),
    _rule(S.ENTRY_REFUSED, r"\b(gate|barrier)\b", r"can'?t get in", r"won'?t open"),
    _rule(S.CANNOT_FIND_CAR_PARK, r"can'?t find", r"where is the car park", r"address takes me"),
    _rule(S.DOUBLE_CHARGE, r"charged? twice", r"\b2 times\b", r"double charge", r"charged .*again"),
    _rule(S.PAYMENT_FAILED, r"payment (page )?(said )?failed", r"payment didn'?t go through"),
    _rule(S.WRONG_AMOUNT, r"charged .* but .*(showed|said|price)", r"wrong amount", r"overcharged"),
    _rule(S.INVOICE_REQUEST, r"\binvoice\b", r"\breceipt\b", r"\bvat\b"),
    _rule(
        S.REFUND_AMOUNT_DISPUTE,
        r"only refunded",
        r"partial refund",
        r"rest of (the|my) (money|refund)",
    ),
    _rule(
        S.REFUND_STATUS,
        r"where is my refund",
        r"refund.*(update|still|hasn'?t arrived)",
        r"checking on the refund",
    ),
    _rule(S.REFUND_REQUEST, r"\brefund\b", r"money back"),
    _rule(S.CANCELLATION_TERMS, r"if i cancel", r"cancel.*\?", r"cancellation (policy|terms)"),
    _rule(S.CANCEL_REQUEST, r"\bcancel\b"),
    _rule(S.CONFIRMATION_MISSING, r"confirmation"),
    _rule(S.CHANGE_CAR_PARK, r"(switch|change|move).*car park", r"different car park"),
    _rule(S.CHANGE_DATES, r"\b(change|move)\b.*\b(dates?|booking|day)\b"),
    _rule(S.ACCOUNT_ACCESS, r"log ?in", r"password", r"my account"),
    _rule(
        S.FEEDBACK, r"great service", r"\bworst\b", r"\brude\b", r"\bhelpful\b", r"thank(s| you)"
    ),
    _rule(
        S.BOOKING_DETAILS,
        r"does my booking",
        r"my (booking|reservation) include",
        r"will the shuttle",
    ),
    _rule(S.GENERAL_QUESTION, r"do you (offer|have)", r"opening hours", r"\bhow (do|can) i\b"),
)
del S

_CATEGORY_OF = {sub: category for category, subs in SUBCATEGORIES.items() for sub in subs}

_DEFAULT_INTENT: dict[Subcategory, Intent] = {
    Subcategory.CHANGE_DATES: Intent.CHANGE_BOOKING,
    Subcategory.CHANGE_CAR_PARK: Intent.CHANGE_BOOKING,
    Subcategory.CONFIRMATION_MISSING: Intent.GET_DOCUMENT,
    Subcategory.BOOKING_DETAILS: Intent.GET_INFORMATION,
    Subcategory.CANCEL_REQUEST: Intent.CANCEL,
    Subcategory.CANCELLATION_TERMS: Intent.GET_INFORMATION,
    Subcategory.REFUND_STATUS: Intent.GET_STATUS,
    Subcategory.REFUND_REQUEST: Intent.GET_REFUND,
    Subcategory.REFUND_AMOUNT_DISPUTE: Intent.GET_REFUND,
    Subcategory.DOUBLE_CHARGE: Intent.GET_REFUND,
    Subcategory.PAYMENT_FAILED: Intent.REPORT_PROBLEM,
    Subcategory.WRONG_AMOUNT: Intent.REPORT_PROBLEM,
    Subcategory.INVOICE_REQUEST: Intent.GET_DOCUMENT,
    Subcategory.CANNOT_FIND_CAR_PARK: Intent.REPORT_PROBLEM,
    Subcategory.SHUTTLE_NOT_ARRIVED: Intent.REPORT_PROBLEM,
    Subcategory.ENTRY_REFUSED: Intent.REPORT_PROBLEM,
    Subcategory.VEHICLE_NOT_READY: Intent.REPORT_PROBLEM,
    Subcategory.KEYS_ISSUE: Intent.REPORT_PROBLEM,
    Subcategory.EXTRA_CHARGE_ON_RETURN: Intent.COMPLAIN,
    Subcategory.VEHICLE_DAMAGE: Intent.REPORT_PROBLEM,
    Subcategory.VEHICLE_BREAK_IN: Intent.REPORT_PROBLEM,
    Subcategory.VEHICLE_THEFT: Intent.REPORT_PROBLEM,
    Subcategory.LOST_PROPERTY: Intent.GET_INFORMATION,
    Subcategory.GENERAL_QUESTION: Intent.GET_INFORMATION,
    Subcategory.ACCOUNT_ACCESS: Intent.REPORT_PROBLEM,
    Subcategory.FEEDBACK: Intent.NONE,
    Subcategory.UNCLASSIFIABLE: Intent.NONE,
    Subcategory.SPAM: Intent.NONE,
}

_VERY_NEGATIVE = re.compile(
    r"furious|ridiculous|\bworst\b|lawyer|chargeback|disgusting|\bscam\b|outrageous|!!!"
)
_NEGATIVE = re.compile(
    r"\bstill\b|\bwaiting\b|\bwrong\b|not fair|\bproblem\b|\bbroken\b|can'?t|won'?t|\bnever\b"
    r"|\bmissing\b|annoyed|disappointed|\bagain\b|hasn'?t|didn'?t|\bgone\b|\bfailed\b|\brude\b"
)
_POSITIVE = re.compile(r"thank|\bgreat\b|helpful|excellent|\blove\b")

_BLOCKING = {
    Subcategory.CANNOT_FIND_CAR_PARK,
    Subcategory.SHUTTLE_NOT_ARRIVED,
    Subcategory.ENTRY_REFUSED,
    Subcategory.VEHICLE_NOT_READY,
    Subcategory.KEYS_ISSUE,
}
_HAPPENING_NOW = re.compile(
    r"\bnow\b|\bwaiting\b|i'?m at|\blanded\b|standing|flight (is|leaves) (in|at)|miss my flight"
    r"|\bstill\b"
)
_HIGH_SUBCATEGORIES = {
    Subcategory.DOUBLE_CHARGE,
    Subcategory.PAYMENT_FAILED,
    Subcategory.WRONG_AMOUNT,
    Subcategory.REFUND_AMOUNT_DISPUTE,
    Subcategory.EXTRA_CHARGE_ON_RETURN,
    Subcategory.VEHICLE_DAMAGE,
    Subcategory.VEHICLE_BREAK_IN,
}
_LOW_SUBCATEGORIES = {
    Subcategory.GENERAL_QUESTION,
    Subcategory.FEEDBACK,
    Subcategory.SPAM,
    Subcategory.UNCLASSIFIABLE,
    Subcategory.INVOICE_REQUEST,
    Subcategory.BOOKING_DETAILS,
    Subcategory.CANCELLATION_TERMS,
}
_LEGAL_THREAT = re.compile(r"chargeback|lawyer|solicitor|legal action|small claims")
_SOON = re.compile(r"\btoday\b|\btomorrow\b|\btonight\b")

_BOOKING_REFERENCE = re.compile(r"\bPF-?([0-9]{5})\b", re.IGNORECASE)
_EURO_AMOUNT = re.compile(
    r"(?:€\s?([0-9]+(?:[.,][0-9]{2})?))|(?:([0-9]+(?:[.,][0-9]{2})?)\s?eur\b)", re.IGNORECASE
)


def classify_subcategory(text: str) -> tuple[Subcategory, str]:
    """Returns the subcategory and a short explanation of the rule that matched."""
    for rule in RULES:
        match = rule.pattern.search(text)
        if match:
            return rule.subcategory, f"matched {match.group(0)!r}"
    return Subcategory.UNCLASSIFIABLE, "no rule matched"


def _intent(subcategory: Subcategory, text: str) -> Intent:
    if subcategory not in (Subcategory.SPAM, Subcategory.FEEDBACK) and re.search(
        r"money back|refund me", text
    ):
        return Intent.GET_REFUND
    return _DEFAULT_INTENT[subcategory]


def _sentiment(text: str) -> Sentiment:
    if _VERY_NEGATIVE.search(text):
        return Sentiment.VERY_NEGATIVE
    if _NEGATIVE.search(text):
        return Sentiment.NEGATIVE
    if _POSITIVE.search(text):
        return Sentiment.POSITIVE
    return Sentiment.NEUTRAL


def _priority(subcategory: Subcategory, text: str) -> tuple[Priority, str]:
    category = _CATEGORY_OF[subcategory]
    if subcategory == Subcategory.VEHICLE_THEFT:
        return Priority.URGENT, "vehicle theft"
    if subcategory in _BLOCKING and _HAPPENING_NOW.search(text):
        return Priority.URGENT, "blocked right now"
    if subcategory in _HIGH_SUBCATEGORIES:
        return Priority.HIGH, "money wrong or vehicle damaged"
    if _LEGAL_THREAT.search(text):
        return Priority.HIGH, "legal or chargeback threat"
    if category in ("booking", "cancellation") and _SOON.search(text):
        return Priority.HIGH, "travel within 48 hours"
    if subcategory in _LOW_SUBCATEGORIES:
        return Priority.LOW, "information, feedback, invoices or spam"
    return Priority.NORMAL, "needs action, not time-critical"


def _entities(original: str) -> dict[str, object]:
    reference = _BOOKING_REFERENCE.search(original)
    amounts = [
        {"value": (match.group(1) or match.group(2)).replace(",", "."), "currency": "EUR"}
        for match in _EURO_AMOUNT.finditer(original)
    ]
    return {
        "booking_reference": f"PF-{reference.group(1)}" if reference else None,
        "airport": None,
        "car_park": None,
        "flight_time": None,
        "flight_number": None,
        "licence_plate": None,
        "dates": [],
        "amounts": amounts,
    }


class KeywordBaselineProvider:
    """An `InterpretationProvider` backed by keyword rules. Deterministic; no I/O."""

    def interpret(self, ticket: TicketText) -> ProviderResult:
        original = "\n".join(part for part in (ticket.subject, ticket.body) if part)
        text = original.lower()
        subcategory, why = classify_subcategory(text)
        priority, priority_reason = _priority(subcategory, text)
        output = {
            "summary": f"Keyword baseline: {subcategory} ({why}).",
            "category": _CATEGORY_OF[subcategory],
            "subcategory": subcategory,
            "intent": _intent(subcategory, text),
            "sentiment": _sentiment(text),
            "priority_suggestion": {
                "level": priority,
                "reason": f"Keyword rule: {priority_reason}.",
            },
            "entities": _entities(original),
        }
        return ProviderResult(
            interpretation=RawInterpretation.model_validate(output),
            model=BASELINE_MODEL,
            prompt_version=BASELINE_RULES_VERSION,
        )
