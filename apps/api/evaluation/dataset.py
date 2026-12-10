"""Evaluation datasets: JSONL files in `evaluation/datasets/` at the repository root (format in
docs/evaluation.md).

Each line is one case: a flat analyze request and the expected labels, written by a person.
Cases are validated when loaded, so a mislabelled or malformed case fails loudly.
"""

import hashlib
import json
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from core.taxonomy import SUBCATEGORIES, Category, Intent, Priority, Sentiment, Subcategory
from core.value_types import BookingReference
from interpretation.models import TicketText
from tickets.schemas import AnalyzeTicketRequest


class DatasetError(Exception):
    """The dataset file is unreadable or a case is invalid."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ExpectedEntities(_Model):
    booking_reference: BookingReference | None = None


class ExpectedLabels(_Model):
    category: Category
    subcategory: Subcategory
    intent: Intent
    sentiment: Sentiment
    priority: Priority
    entities: ExpectedEntities = ExpectedEntities()

    @model_validator(mode="after")
    def _subcategory_belongs_to_category(self) -> Self:
        if self.subcategory not in SUBCATEGORIES[self.category]:
            raise ValueError(f"subcategory '{self.subcategory}' is not in '{self.category}'")
        return self


class EvaluationCase(_Model):
    case_id: str
    origin: Literal["hand_written", "generated_reviewed", "adversarial"]
    tags: tuple[str, ...] = ()
    request: AnalyzeTicketRequest
    expected: ExpectedLabels
    note: str | None = None

    @property
    def ticket(self) -> TicketText:
        return TicketText(subject=self.request.subject, body=self.request.body)

    def duplicate_key(self) -> object:
        """Two cases with the same key would measure the same thing twice."""
        return (self.request.subject, self.request.body)


class Dataset(_Model):
    name: str
    version: str  # content hash, so results name exactly the data they were computed on
    cases: tuple[EvaluationCase, ...]


def load_dataset(path: Path, case_model: type[EvaluationCase] = EvaluationCase) -> Dataset:
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise DatasetError(f"Can't read dataset {path}: {error}") from error

    cases: list[EvaluationCase] = []
    for number, line in enumerate(raw.decode("utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError as error:
            raise DatasetError(f"{path.name} line {number}: {error}") from error
        try:
            cases.append(case_model.model_validate(data))
        except ValidationError as error:
            case_id = data.get("case_id") if isinstance(data, dict) else None
            raise DatasetError(f"{path.name} line {number} ({case_id}): {error}") from error

    _check_unique(cases, path)
    if not cases:
        raise DatasetError(f"{path.name} has no cases")
    return Dataset(
        name=path.stem,
        version=hashlib.sha256(raw).hexdigest()[:12],
        cases=tuple(cases),
    )


def _check_unique(cases: list[EvaluationCase], path: Path) -> None:
    seen_ids: set[str] = set()
    seen_texts: set[object] = set()
    for case in cases:
        if case.case_id in seen_ids:
            raise DatasetError(f"{path.name}: duplicate case_id {case.case_id}")
        text = case.duplicate_key()
        if text in seen_texts:
            raise DatasetError(f"{path.name}: {case.case_id} repeats another case's ticket text")
        seen_ids.add(case.case_id)
        seen_texts.add(text)
