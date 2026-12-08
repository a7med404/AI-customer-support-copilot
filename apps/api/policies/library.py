"""ParkFly policy documents, loaded from Markdown and searched in memory
(docs/architecture/policy-retrieval.md).

    policies/data/
    ├── refunds.md
    ├── shuttle-service.md
    └── …

Each file is one policy: a header between `---` lines, then sections under `##` headings.

    ---
    id: refunds
    title: Refunds
    categories: refund, cancellation
    version: 4
    effective_date: 2026-03-01
    ---

    ## Timelines

    Approved refunds are paid to the original payment method within 10 working days.

The header is a fixed `key: value` format, read by hand, so no YAML library is needed. A
section's ID is its heading as a slug ("Refund status" -> "refund-status"), and its citation
is `<policy id>#<section id>`. Renaming a heading changes its citation, so headings are part
of the format.

`load_policy_library` reads and checks every file at once and stops startup with the file and
the problem named: a missing or unknown header key, an ID that isn't the file name, an unknown
category, a bad date, text outside a section, an empty section or a repeated heading.

The text is stored and returned verbatim. Nothing in it is executed, followed or rendered.
"""

import hashlib
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError

from core.taxonomy import Category
from policies import DATA_DIR
from policies.models import PolicyDocument, PolicyPassage, PolicySection
from policies.ranking import Bm25Parameters, rank_passages

# Policy retrieval (docs/architecture/policy-retrieval.md). Read-only. Implementation today:
# Markdown documents searched in memory (`policies.library`); a
# database or embedding-backed search can replace it behind the same methods.


class PolicyLibrary(Protocol):
    @property
    def version(self) -> str:
        """A hash of the policy texts searched, so a result can record which texts it saw."""
        ...

    def get(self, policy_id: str) -> PolicyDocument | None:
        """The document with this ID, or None."""
        ...

    def search(
        self, query: str, *, limit: int = 3, categories: Iterable[Category] | None = None
    ) -> tuple[PolicyPassage, ...]:
        """The passages that best match the query, best first; () when none match.
        `categories` limits the search to documents tagged with one of them. Raises
        `PolicyRetrievalUnavailable` when the library can't search."""
        ...


_HEADER_KEYS = ("id", "title", "categories", "version", "effective_date")
_FENCE = "---"
_SECTION = "## "


class PolicyLibraryError(Exception):
    """The policy documents are missing or malformed. The service refuses to start."""


def section_slug(heading: str) -> str:
    folded = unicodedata.normalize("NFKC", heading).casefold()
    return re.sub(r"[^a-z0-9]+", "-", folded).strip("-")


def parse_policy(name: str, text: str) -> PolicyDocument:
    """One policy document from its file name (without `.md`) and its Markdown text."""
    lines = text.replace("\r\n", "\n").split("\n")
    header, body = _split_header(name, lines)
    if header["id"] != name:
        raise PolicyLibraryError(f"{name}.md: id {header['id']!r} must match the file name")
    try:
        return PolicyDocument(
            policy_id=header["id"],
            title=header["title"],
            categories=tuple(Category(value.strip()) for value in header["categories"].split(",")),
            version=header["version"],
            effective_date=_iso_date(header["effective_date"]),
            sections=_sections(name, body),
        )
    except (ValueError, ValidationError) as error:
        raise PolicyLibraryError(f"{name}.md: {error}") from error


def _iso_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"effective_date must be YYYY-MM-DD, not {value!r}") from None


def _split_header(name: str, lines: list[str]) -> tuple[dict[str, str], list[str]]:
    if not lines or lines[0].strip() != _FENCE:
        raise PolicyLibraryError(f"{name}.md: must start with a '---' header")
    try:
        end = next(i for i, line in enumerate(lines[1:], start=1) if line.strip() == _FENCE)
    except StopIteration:
        raise PolicyLibraryError(f"{name}.md: the header has no closing '---'") from None

    header: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip():
            continue
        key, separator, value = line.partition(":")
        key = key.strip()
        if not separator or key not in _HEADER_KEYS:
            raise PolicyLibraryError(f"{name}.md: unexpected header line {line.strip()!r}")
        if key in header:
            raise PolicyLibraryError(f"{name}.md: header key {key!r} appears twice")
        header[key] = value.strip()
    missing = [key for key in _HEADER_KEYS if not header.get(key)]
    if missing:
        raise PolicyLibraryError(f"{name}.md: header is missing {', '.join(missing)}")
    return header, lines[end + 1 :]


def _sections(name: str, body: list[str]) -> tuple[PolicySection, ...]:
    sections: list[tuple[str, list[str]]] = []
    for line in body:
        if line.startswith(_SECTION):
            sections.append((line[len(_SECTION) :].strip(), []))
        elif sections:
            sections[-1][1].append(line)
        elif line.strip():
            # Text that belongs to no section could never be cited, so it isn't allowed.
            raise PolicyLibraryError(f"{name}.md: text before the first '## ' section")
    return tuple(
        PolicySection(section_id=section_slug(title), title=title, text="\n".join(text).strip())
        for title, text in sections
    )


@dataclass(frozen=True)
class InMemoryPolicyLibrary:
    """A `PolicyLibrary` over documents held in memory. Immutable: the same query always
    gets the same answer."""

    documents: tuple[PolicyDocument, ...]
    version: str
    parameters: Bm25Parameters = Bm25Parameters()

    def get(self, policy_id: str) -> PolicyDocument | None:
        return next((d for d in self.documents if d.policy_id == policy_id), None)

    def search(
        self, query: str, *, limit: int = 3, categories: Iterable[Category] | None = None
    ) -> tuple[PolicyPassage, ...]:
        return rank_passages(
            self.documents,
            query,
            limit=limit,
            categories=categories,
            parameters=self.parameters,
        )


def load_policy_library(
    directory: Path = DATA_DIR, parameters: Bm25Parameters | None = None
) -> InMemoryPolicyLibrary:
    """Every `*.md` file in `directory`, parsed, checked and ordered by policy ID."""
    try:
        files = sorted(directory.glob("*.md"))
        contents = [(path.stem, path.read_bytes()) for path in files]
    except OSError as error:
        raise PolicyLibraryError(f"Can't read the policy documents: {error}") from error
    if not contents:
        raise PolicyLibraryError(f"No policy documents (*.md) in {directory}")

    documents = []
    digest = hashlib.sha256()
    for name, raw in contents:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as error:
            raise PolicyLibraryError(f"{name}.md: not UTF-8 text") from error
        documents.append(parse_policy(name, text))
        digest.update(name.encode() + b"\0" + raw + b"\0")

    return InMemoryPolicyLibrary(
        documents=tuple(documents),
        version=digest.hexdigest()[:12],
        parameters=parameters or Bm25Parameters(),
    )
