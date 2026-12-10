"""The R6 threat matcher (docs/product/ticket-taxonomy.md#r6-threat-matcher-version-1, ADR 0020).

Looks for a legal or chargeback *threat* made by the customer, not for words: a mention, a
question, a hypothetical or a negated statement isn't a threat. Deterministic, no LLM. Whether
R6 fires also depends on the subcategory (never for spam); that's the rule's job, not this one.

How a sentence is matched:
1. Normalise: lower case, curly apostrophes to straight ones, whitespace collapsed, and
   "charge back" / "charge-back" spelled "chargeback". A contraction of `i` or `we` is split
   into its subject and the rest (`i'll` -> `i`, `'ll`).
2. Split into sentences at `.`, `!`, `?`, `;` and line breaks. A sentence ending in `?` is a
   question and never matches, even when closing quotes or brackets follow the `?`.
3. Find condition clauses (`if`, `unless`, `whether`, `in case`, `suppose`, `what if`). A clause
   ends at a comma, at `then`, or at a later first-person subject that starts a pattern; the
   condition's own subject never ends it. A match inside a condition doesn't count.
4. Match a pattern, word by word with nothing in between except the optional words listed:
   a stated intent (`i will …`), an action already taken (`i've filed …`) or a set phrase
   (`see you in court`). Negation is structural: "I will not sue" doesn't match because "not"
   sits between the intent and the action.
"""

import re
from dataclasses import dataclass
from typing import Literal

SENTENCE_CAP = 200
"""The matched sentence is quoted to the agent up to this many characters (design, G9)."""

# Vocabulary (the taxonomy's tables, as word sets)

SUBJECTS = frozenset({"i", "we"})
COUNSEL = frozenset({"lawyer", "solicitor", "attorney"})
INTENTS: tuple[tuple[str, ...], ...] = (
    ("will",),
    ("'ll",),
    ("shall",),
    ("am", "going", "to"),
    ("'m", "going", "to"),
    ("are", "going", "to"),
    ("'re", "going", "to"),
    ("intend", "to"),
    ("plan", "to"),
    ("am", "planning", "to"),
    ("'m", "planning", "to"),
    ("want", "to"),
    ("have", "decided", "to"),
    ("'ve", "decided", "to"),
)
INTENT_ADVERBS = frozenset({"also", "now", "then", "definitely", "immediately", "just", "still"})
PAST_AUXILIARIES = frozenset({"have", "'ve", "had", "'d"})
CONDITION_WORDS = frozenset({"if", "unless", "whether", "suppose"})  # plus "in case"

# An action is a sequence of slots; each slot is the set of words allowed there.
type Template = tuple[frozenset[str], ...]


def _t(*slots: str | set[str]) -> Template:
    return tuple(frozenset({slot}) if isinstance(slot, str) else frozenset(slot) for slot in slots)


_DET = {"the", "this"}
_OBJECT = {"you", "parkfly", "this"}
_BODIES: tuple[tuple[str, str], ...] = (("consumer", "protection"), ("trading", "standards"))

ACTIONS: tuple[Template, ...] = (
    _t({"file", "open", "start", "raise", "request", "initiate", "submit"}, "a", "chargeback"),
    _t("charge", {"it", "this"}, "back"),
    _t("charge", "the", "payment", "back"),
    _t("dispute", _DET, {"charge", "payment", "transaction"}),
    _t("ask", "my", "bank", "to", "reverse", _DET, {"charge", "payment"}),
    _t("sue"),  # only ever after a stated intent, so the name Sue can't match
    _t("take", _OBJECT, "to", "court"),
    _t("take", _OBJECT, "to", "small", "claims"),
    _t("take", "legal", {"action", "steps"}),
    _t("start", "legal", "proceedings"),
    _t({"contact", "call", "instruct", "involve", "consult", "get"}, "my", COUNSEL),
    *(_t("report", _OBJECT, "to", first, second) for first, second in _BODIES),
)
PAST_ACTIONS: tuple[Template, ...] = (
    _t(
        {"filed", "opened", "started", "raised", "requested", "initiated", "submitted"},
        "a",
        "chargeback",
    ),
    _t("charged", {"it", "this"}, "back"),
    _t("charged", "the", "payment", "back"),
    _t("disputed", _DET, {"charge", "payment", "transaction"}),
    _t("asked", "my", "bank", "to", "reverse", _DET, {"charge", "payment"}),
    _t("sued", {"you", "parkfly"}),
    _t({"taken", "took"}, {"you", "parkfly"}, "to", "court"),
    _t({"taken", "took"}, {"you", "parkfly"}, "to", "small", "claims"),
    _t({"taken", "took"}, "legal", {"action", "steps"}),
    _t("started", "legal", "proceedings"),
    _t({"contacted", "called", "instructed", "involved", "consulted"}, "my", COUNSEL),
    _t({"spoken", "spoke"}, "to", "my", COUNSEL),
    *(_t("reported", _OBJECT, "to", first, second) for first, second in _BODIES),
)
SET_PHRASES: tuple[Template, ...] = (
    _t("see", "you", "in", "court"),
    _t("you", "will", "hear", "from", "my", COUNSEL),
    _t("you'll", "hear", "from", "my", COUNSEL),
    _t("my", COUNSEL, "will", "be", "in", "touch"),
    _t("my", COUNSEL, "will", "contact", "you"),
)

# The result


@dataclass(frozen=True)
class ThreatMatch:
    """What R6 fired on, for the reason and the evidence."""

    field: Literal["subject", "body"]
    sentence: str  # as the customer wrote it, capped at SENTENCE_CAP characters
    pattern: Literal["stated_intent", "past_action", "set_phrase"]
    phrase: str  # the matched words, normalised, e.g. "i will file a chargeback"


def find_threat(subject: str | None, body: str) -> ThreatMatch | None:
    """The first threat in the subject, then the body; None if there's none."""
    for field, text in (("subject", subject), ("body", body)):
        if not text:
            continue
        for sentence in _sentences(text):
            found = _match_sentence(_tokens(sentence))
            if found is not None:
                pattern, words = found
                return ThreatMatch(
                    field=field,  # type: ignore[arg-type]
                    sentence=_cap(sentence),
                    pattern=pattern,
                    phrase=" ".join(words),
                )
    return None


# Text handling

_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+|\n+")
_APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "ʼ": "'"})
_CHARGEBACK = re.compile(r"\bcharge[\s-]+back\b")
_TOKEN = re.compile(r"[a-z]+(?:'[a-z]+)?|'[a-z]+|,")
_CLOSING = "\"')]}\u201d\u2019»"  # closing quotes and brackets after a final "?"
_SPLIT_CONTRACTION = re.compile(r"^(i|we)('[a-z]+)$")


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_END.split(text) if part.strip()]


def _cap(sentence: str) -> str:
    sentence = " ".join(sentence.split())
    return sentence if len(sentence) <= SENTENCE_CAP else sentence[: SENTENCE_CAP - 1] + "…"


def _tokens(sentence: str) -> list[str] | None:
    """Normalised words and commas; None for a question, which never matches."""
    text = " ".join(sentence.translate(_APOSTROPHES).lower().split())
    if text.rstrip(_CLOSING).endswith("?"):  # 'Should I say "I will sue you?"' is a question
        return None
    text = _CHARGEBACK.sub("chargeback", text)
    words: list[str] = []
    for token in _TOKEN.findall(text):
        split = _SPLIT_CONTRACTION.match(token)
        words.extend(split.groups() if split else (token,))
    return words


# Matching

type Found = tuple[Literal["stated_intent", "past_action", "set_phrase"], list[str]]


def _match_sentence(words: list[str] | None) -> Found | None:
    if words is None:
        return None
    inside = _condition_positions(words)
    for start in range(len(words)):
        found = _match_at(words, start)
        if found is not None and start not in inside:
            return found
    return None


def _condition_positions(words: list[str]) -> set[int]:
    """Positions inside a condition clause: from just after the condition word to the end of
    the clause (a comma, `then`, or a later first-person subject that starts a pattern)."""
    inside: set[int] = set()
    i = 0
    while i < len(words):
        if words[i] in CONDITION_WORDS:
            begin = i + 1
        elif words[i] == "in" and i + 1 < len(words) and words[i + 1] == "case":
            begin = i + 2
        else:
            i += 1
            continue
        own_subject = begin  # the condition's own subject never ends it
        end = begin
        while end < len(words):
            word = words[end]
            if word in (",", "then"):
                break
            if end > own_subject and word in SUBJECTS and _match_at(words, end) is not None:
                break
            end += 1
        inside.update(range(begin, end))
        i = end
    return inside


def _match_at(words: list[str], start: int) -> Found | None:
    for phrase in SET_PHRASES:
        if _fits(words, start, phrase):
            return "set_phrase", words[start : start + len(phrase)]
    if words[start] not in SUBJECTS:
        return None
    after = start + 1
    for intent in INTENTS:
        if tuple(words[after : after + len(intent)]) != intent:
            continue
        at = after + len(intent)
        for position in (at, at + 1) if at < len(words) and words[at] in INTENT_ADVERBS else (at,):
            for action in ACTIONS:
                if _fits(words, position, action):
                    return "stated_intent", words[start : position + len(action)]
    at = after
    if at < len(words) and words[at] in PAST_AUXILIARIES:
        at += 1
    if at < len(words) and words[at] == "already":
        at += 1
    for action in PAST_ACTIONS:
        if _fits(words, at, action):
            return "past_action", words[start : at + len(action)]
    return None


def _fits(words: list[str], start: int, template: Template) -> bool:
    if start + len(template) > len(words):
        return False
    return all(words[start + n] in allowed for n, allowed in enumerate(template))
