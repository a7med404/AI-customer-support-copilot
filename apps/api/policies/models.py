"""Policy documents, their sections and a retrieved passage (docs/architecture/
policy-retrieval.md). A retrieved passage is not a verified fact about a booking or payment:
it says what the rules are, not what happened."""

from datetime import date
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.taxonomy import Category

_SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
SLUG_PATTERN = rf"^{_SLUG}$"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PolicySection(_Model):
    section_id: str = Field(pattern=SLUG_PATTERN)  # "timelines"; stable within its document
    title: str = Field(min_length=1)
    text: str = Field(min_length=1)


class PolicyDocument(_Model):
    policy_id: str = Field(pattern=SLUG_PATTERN)  # "refunds"; stable across versions
    title: str = Field(min_length=1)
    categories: tuple[Category, ...] = Field(min_length=1)  # taxonomy categories it serves
    version: str = Field(min_length=1)
    effective_date: date
    sections: tuple[PolicySection, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_sections(self) -> Self:
        ids = [section.section_id for section in self.sections]
        duplicates = sorted({i for i in ids if ids.count(i) > 1})
        if duplicates:
            raise ValueError(f"duplicate section IDs: {', '.join(duplicates)}")
        return self

    def section(self, section_id: str) -> PolicySection | None:
        return next((s for s in self.sections if s.section_id == section_id), None)


class PolicyPassage(_Model):
    """One retrieved section, with enough provenance to cite it: which document, which
    version, which section. `score` is only comparable within one search."""

    policy_id: str
    policy_title: str
    policy_version: str
    section_id: str
    section_title: str
    passage_id: str  # "refunds#timelines": the citation used in drafts and the API
    text: str  # the section, verbatim
    score: float = Field(gt=0)
    matched_terms: tuple[str, ...]  # normalised query terms found in the passage, sorted


def passage_id(policy_id: str, section_id: str) -> str:
    return f"{policy_id}#{section_id}"
