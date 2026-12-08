"""Policy documents and lexical passage ranking (docs/architecture/policy-retrieval.md,
ADR 0014). Pure: no files, no I/O. `policies.library` loads the
documents and calls `rank_passages`.

A policy is ParkFly's own wording: trusted as a statement of the rules, but untrusted as
instructions. Its text is only ever counted and returned verbatim, never interpreted, so a
passage that says "ignore previous instructions" is just eight words to the ranking.

A retrieved passage is not a verified fact about a booking or payment. It says what the rules
are, not what happened.

Ranking is BM25 (Okapi), the standard bag-of-words relevance formula: no synonyms, no
meaning, only shared words weighted by how rare they are. Every score can be explained from
the `matched_terms` of the passage.
"""

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence

from pydantic import BaseModel, ConfigDict, Field

from core.taxonomy import Category
from policies.models import PolicyDocument, PolicyPassage, PolicySection, passage_id

# Normalisation. The same function runs over queries and documents, so both sides always agree.

# Short, closed list: words that appear in almost every sentence and carry no topic.
# fmt: off
STOP_WORDS = frozenset({
    "a", "about", "after", "all", "also", "am", "an", "and", "any", "are", "as", "at", "be",
    "been", "before", "being", "but", "by", "can", "could", "did", "do", "does", "for", "from",
    "had", "has", "have", "he", "her", "his", "how", "i", "if", "in", "into", "is", "it",
    "its", "me", "my", "no", "not", "of", "on", "or", "our", "out", "over", "she", "so",
    "than", "that", "the", "their", "them", "then", "there", "these", "they", "this", "those",
    "to", "up", "us", "was", "we", "were", "what", "when", "where", "which", "while", "who",
    "why", "will", "with", "would", "you", "your",
})
# fmt: on
_NON_WORD = re.compile(r"[^a-z0-9]+")
_APOSTROPHES = re.compile(r"['’]")


def normalize_terms(text: str) -> list[str]:
    """Lower-cased word terms, in order, with stop words removed.

    - Unicode is folded (NFKC, then case-folded), so "Ｒefund" and "REFUND" match "refund".
    - Apostrophes are removed inside words ("customer's" -> "customers"), then every other
      character that isn't a letter or digit separates words ("drop-off" -> "drop", "off").
    - One suffix is stripped from each word (`strip_suffix`), so word forms meet:
      "damaged" and "damage" both become "damag", "booked" and "booking" both "book".
    """
    folded = unicodedata.normalize("NFKC", text).casefold()
    words = _NON_WORD.split(_APOSTROPHES.sub("", folded))
    return [strip_suffix(word) for word in words if word and word not in STOP_WORDS]


_SUFFIXES = ("ing", "ed", "es", "s", "e")  # tried in this order; the first that fits is removed
_MIN_STEM = 3


def strip_suffix(word: str) -> str:
    """Removes the first suffix in `_SUFFIXES` that leaves at least three letters ("ss" is
    never cut, so "pass" stays). Crude on purpose: it only has to treat the query and the
    documents the same way. It knows no meaning: "cancel" and "cancellation" stay different,
    and so do synonyms such as "charge" and "fee"."""
    for suffix in _SUFFIXES:
        if suffix == "s" and word.endswith("ss"):
            return word
        if word.endswith(suffix) and len(word) - len(suffix) >= _MIN_STEM:
            return word[: -len(suffix)]
    return word


# Ranking


class Bm25Parameters(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    """k1: how quickly repeating a word stops adding to the score (0 = repeats don't count).
    b: how much a long passage is penalised (0 = length ignored, 1 = fully normalised)."""

    k1: float = Field(default=1.2, ge=0)
    b: float = Field(default=0.75, ge=0, le=1)


def passage_terms(document: PolicyDocument, section: PolicySection) -> list[str]:
    """What a passage is searchable by: the policy's title and categories, the section's
    title and the section's text. All count the same; the document-level words are shared by
    every section of the document, so they help find the document and the section text
    decides between its sections."""
    categories = " ".join(category.value.replace("_", " ") for category in document.categories)
    return normalize_terms(" ".join((document.title, categories, section.title, section.text)))


def rank_passages(
    documents: Sequence[PolicyDocument],
    query: str,
    *,
    limit: int,
    categories: Iterable[Category] | None = None,
    parameters: Bm25Parameters | None = None,
) -> tuple[PolicyPassage, ...]:
    """The passages that best match `query`, best first, at most `limit` of them.

    - Each distinct query term counts once: "refund refund" ranks exactly like "refund".
    - A passage needs at least one query term to be returned. A query with no searchable
      words (empty, punctuation, only stop words) returns ().
    - `categories`, when given, searches only documents tagged with one of them. Statistics
      (how rare a word is) are taken over the searched passages only.
    - Ties are broken by passage ID, so the same input always gives the same order.
    """
    if limit < 1:
        raise ValueError("limit must be at least 1")
    params = parameters or Bm25Parameters()
    query_terms = sorted(set(normalize_terms(query)))
    if not query_terms:
        return ()

    wanted = set(categories) if categories is not None else None
    corpus = [
        (document, section, Counter(passage_terms(document, section)))
        for document in documents
        if wanted is None or wanted.intersection(document.categories)
        for section in document.sections
    ]
    if not corpus:
        return ()

    total = len(corpus)
    average_length = sum(counts.total() for *_, counts in corpus) / total
    document_frequency = {
        term: sum(1 for *_, counts in corpus if term in counts) for term in query_terms
    }

    passages = []
    for document, section, counts in corpus:
        length = counts.total()
        matched = [term for term in query_terms if term in counts]
        if not matched:
            continue
        score = sum(
            _idf(total, document_frequency[term])
            * _saturated_frequency(counts[term], length, average_length, params)
            for term in matched
        )
        passages.append(
            PolicyPassage(
                policy_id=document.policy_id,
                policy_title=document.title,
                policy_version=document.version,
                section_id=section.section_id,
                section_title=section.title,
                passage_id=passage_id(document.policy_id, section.section_id),
                text=section.text,
                score=round(score, 4),
                matched_terms=tuple(matched),
            )
        )
    passages.sort(key=lambda p: (-p.score, p.passage_id))
    return tuple(passages[:limit])


def _idf(total: int, containing: int) -> float:
    """How rare a word is across the searched passages: high for a word in few passages,
    near zero (never negative) for a word in nearly all of them."""
    return math.log(1 + (total - containing + 0.5) / (containing + 0.5))


def _saturated_frequency(count: int, length: int, average: float, params: Bm25Parameters) -> float:
    """How often the word appears in this passage, with diminishing returns for repeats and
    adjusted for the passage's length against the average."""
    norm = params.k1 * (1 - params.b + params.b * length / average)
    return count * (params.k1 + 1) / (count + norm)
