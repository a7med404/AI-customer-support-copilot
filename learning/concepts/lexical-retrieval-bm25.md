# Lexical retrieval (BM25)

**In one line:** find the policy sections that share the most important words with the ticket, with a formula you can explain line by line.

## What it is
**BM25** scores each section by the query words it contains:
- **Rare words count more**, through IDF (inverse document frequency). "twice" is in one section, "booking" in many.
- **Repeats have diminishing returns**, through the `k1` setting.
- **Long sections are slightly penalised**, through the `b` setting, so a focused section wins.

## Why SupportPilot needs it
Agents should see ParkFly's real wording, cited, not a model's paraphrase. With about 35 sections, a vector database would be infrastructure without a measured need.

## Where it lives
- `apps/api/policies/ranking.py`: `normalize_terms`, `strip_suffix` and `rank_passages`.
- `apps/api/policies/library.py`: loads `policies/data/*.md`.
- `apps/api/investigation/investigate.py`: `_retrieve_policies` searches the ticket's category first, then all policies, and returns at most 3 passages.

## How it works here
- Text is lower-cased, punctuation removed, stop words dropped, and one suffix stripped ("damaged" → "damag" = "damage").
- Each passage carries `matched_terms`, so a score is explainable.
- The relevance threshold is `0.0` until evaluation tunes it (D9, D1).

## Common mistakes
- Calling it semantic search. It matches **words, not meaning**: "scratch" doesn't find "damage".
- Adding embeddings before measuring recall. The plan is to measure first, then add synonyms or hybrid search.

## Related
[Policy retrieval](../../docs/architecture/policy-retrieval.md) (worked example: "I was charged twice") · [Grounding](grounding-and-trust-levels.md)
