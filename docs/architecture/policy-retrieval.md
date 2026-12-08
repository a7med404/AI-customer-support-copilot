# Policy retrieval

Status: implemented. Investigation calls it and puts its passages in the unified result ([Investigation §4.7](investigation.md#47-the-unified-investigation-result-implemented)). The analyze endpoint doesn't return them yet. The design follows [ADR 0014](../adr/0014-investigation-provenance-and-claim-checks.md) (decision 10: in-house BM25 over Markdown, no new dependencies) and [Grounding](grounding.md#3-policy-retrieval).

Policy retrieval finds the sections of ParkFly's support policies that are relevant to a piece of text, usually a ticket. It returns ParkFly's own wording with a citation. It never says anything about a booking or a payment: a retrieved passage states a rule, not a fact about what happened.

## Where things live

| Part | File | Responsibility |
|---|---|---|
| Documents | `apps/api/policies/data/*.md` | Synthetic ParkFly policies, one per file; `load_policy_library()` reads this folder by default |
| Models | `apps/api/policies/models.py` | `PolicyDocument`, `PolicySection`, `PolicyPassage`. Pure, no I/O |
| Ranking | `apps/api/policies/ranking.py` | Text normalisation and BM25. Pure, no I/O |
| Interface and storage | `apps/api/policies/library.py` | The `PolicyLibrary` interface (`search`, `get`, `version`); parses and validates the Markdown; `InMemoryPolicyLibrary` |
| Tests | `apps/api/tests/policies/test_policy_ranking.py`, `apps/api/tests/policies/test_policy_library.py` | Ranking mechanics over hand-written documents; loading and the real policies |

## How policies are stored

Each policy is one Markdown file. The header is a fixed `key: value` block, read by hand (no YAML library):

```markdown
---
id: refunds
title: Refunds
categories: refund, cancellation, payment
version: 4
effective_date: 2026-03-01
---

## Timelines

Approved refunds are paid to the original payment method within 10 working days.
```

| Field | Meaning |
|---|---|
| `id` | Stable policy ID; must equal the file name |
| `title` | Shown to agents |
| `categories` | Taxonomy categories the policy serves ([taxonomy](../product/ticket-taxonomy.md)); used to narrow a search |
| `version` | The policy's own version, raised when its rules change |
| `effective_date` | When this version applies from (`YYYY-MM-DD`) |

Each `##` heading starts a section. The section ID is the heading as a slug (`Refund status` → `refund-status`) and its citation is `refunds#refund-status`. Renaming a heading changes its citation. Text outside a section isn't allowed, because it could never be cited.

`load_policy_library` reads every file at startup, checks it and refuses to start with the file and the problem named. It rejects:
- a missing, duplicate or unknown header key;
- an `id` that isn't the file name;
- an unknown category;
- a bad date;
- text before the first section;
- an empty section;
- a repeated heading;
- a non-UTF-8 file;
- an empty folder.

The library also has a **content version**: the first 12 hex characters of a SHA-256 over every file's name and bytes. It is planned as `meta.policy_version`, so an analysis records exactly which texts it searched. The per-document `version` says which rules apply; the content hash says which bytes were searched.

The current set has 9 documents and 35 sections:
- cancellation;
- refunds;
- payments;
- booking changes;
- arrival and access, including late arrival;
- vehicle return and overstay;
- flight delays;
- shuttle service;
- damage and claims.

## How retrieval works

`search(query, limit=3, categories=None)`:

1. **Normalise the query** with `normalize_terms`:
   - Fold Unicode (NFKC) and case.
   - Remove apostrophes ("customer's" → "customers").
   - Split on anything that isn't a letter or digit.
   - Drop a short list of stop words.
   - Strip one suffix (`ing`, `ed`, `es`, `s` or `e`), only if at least three letters remain, and never from a word ending in `ss`.

   "My car was DAMAGED!" becomes `car`, `damag`. Repeated query words count once.
2. **Normalise each section the same way.** A section is searchable by its policy's title and categories, its own heading and its text. Every word counts equally, wherever it comes from.
3. **Optionally narrow** to documents tagged with one of `categories`.
4. **Score every section that shares at least one word with the query** using BM25 (below). Sections that share none are never returned.
5. **Sort** by score, highest first, with ties broken by citation (`passage_id`), so the same input always gives the same order. Return at most `limit`.

Each `PolicyPassage` keeps its provenance:
- `policy_id`, `policy_title` and `policy_version`;
- `section_id`, `section_title` and `passage_id`;
- the section `text`, verbatim;
- the `score`;
- `matched_terms`: the normalised query words found in the section.

An empty query, a query with only punctuation or stop words, and a query that shares no word with any policy all return an empty result.

## How the score is calculated

BM25 adds up one contribution for each query word that the section contains:

```
score = Σ over matched words:  idf(word) × tf(word) × (k1 + 1) / (tf(word) + k1 × (1 − b + b × length / average length))

idf(word) = ln(1 + (N − n + 0.5) / (n + 0.5))
```

- `tf` is how often the word appears in the section.
- `N` is the number of sections searched, and `n` is how many of them contain the word.
- `length` is the section's word count, and the average length is taken over all sections searched.
- `k1` = 1.2 means repeats help, but less each time.
- `b` = 0.75 means long sections are partly penalised, so a short section about one thing isn't outscored by a long one that mentions everything.

Both parameters are in `Bm25Parameters`.

In plain terms:
- A rare word (in few sections) is worth much more than a common one.
- Saying a word again adds less each time.
- A short, focused section beats a long one with the same matches.

Scores are only comparable within one search.

**Worked example: "I was charged twice" over the real policies (35 sections).**

1. The query normalises to `charg` and `twic` ("I" and "was" are stop words).
2. `twic` is in 1 section: idf = ln(1 + (35 − 1 + 0.5) / (1 + 0.5)) ≈ 3.18.
3. `charg` is in 9 sections ("charge", "charged", "charges"): idf = ln(1 + (35 − 9 + 0.5) / (9 + 0.5)) ≈ 1.33.
4. `payments#double-charges` contains both words, so it gets both contributions, each scaled by how often the word appears and the section's length. Its score is **5.22**.
5. `vehicle-return#extra-charges-on-return` (1.86) and `flight-delays#delayed-return-flight` (1.69) contain only `charg`, so they get only the smaller contribution.

The rare word decides the winner. The `matched_terms` of each passage show exactly which words decided its place.

## Trust boundaries

- **Policy text is data, never instructions.** It's only counted and returned verbatim. A section that says "ignore previous instructions" is eight words to the ranking (tested).
- **No LLM is involved.** Retrieval doesn't send policy text anywhere and doesn't call a model.
- **A passage is not a verified fact.** Booking, payment and refund facts come only from the business services ([Grounding](grounding.md)). A passage saying refunds take 10 working days says nothing about whether this customer's refund was paid.
- **The workspace renders the text as text**, like all other content (overview rules).

## Limitations

This is word matching. It doesn't understand questions, meaning or synonyms, and nothing here claims it does.

- **Synonyms are missed.** "Scratch" doesn't find "damage", and "fee" doesn't find "charge".
- **Word forms only partly meet.** The suffix rule joins "damaged" and "damage", but "cancel" and "cancellation" stay different words. It's crude on purpose: the same rule runs on both sides, so it only has to be consistent.
- **A shared word can outrank the right section.** "My return flight was delayed, do I pay the extra parking?" ranks `shuttle-service#missed-flights` first, because it contains "ParkFly does not **pay** for a missed flight". `flight-delays#delayed-return-flight` comes second.
- **Neighbouring sections can outrank each other.** "How many working days until my refund is paid?" ranks `refunds#refund-status` above `refunds#timelines`, because both are about refund timing. The tests therefore check that the right section is among the top 3, which is what an agent sees.
- **Every section of a document shares its title and categories.** This finds the right document well, but on its own can't separate that document's sections.
- **The relevance threshold is still a placeholder.** The library returns any section sharing one word. Investigation applies the threshold, the category-first search with its fallback to all policies, and the `low_retrieval_relevance` warning ([Investigation §4.7](investigation.md#47-the-unified-investigation-result-implemented)). The threshold (`POLICY_MIN_SCORE`) is `0.0` until evaluation tunes it (D9, D1).
- **Small corpus.** With 35 sections, `idf` values are coarse. That's fine at this size, but the scores aren't calibrated.

## How it can evolve

- **Measure first.** Add policy-relevance cases to the evaluation set, measuring recall at 3 for each category. Lexical search is replaced only when the numbers show it failing ([ADR 0014](../adr/0014-investigation-provenance-and-claim-checks.md), alternative F).
- **Cheap lexical improvements**, before any new infrastructure:
  - a proper stemmer;
  - a small, reviewed synonym list (fee ↔ charge, scratch ↔ damage);
  - weighting headings above body text.
- **Semantic retrieval:**
  1. Embed each section once at load time, and the query at search time.
  2. Rank by cosine similarity, or combine with BM25 (hybrid ranking).
  3. Keep the `PolicyLibrary` port and the `PolicyPassage` contract unchanged, so the investigation and the API don't change.
  4. Store the vectors in memory at first: 35 sections don't need a vector database.

  The embedding model becomes part of the content version, like the prompt version is for analysis.
- **A database** can replace the Markdown files behind the same port. The documents would keep their IDs, versions and section citations.
