# Output validation and normalisation

**In one line:** valid JSON is not correct data, so check every AI reply in code and clean it into canonical formats.

## What it is
Two shapes:
- **`RawInterpretation`** is what a provider must return. It's strict: a wrong label, a subcategory outside its category, or a missing or extra field fails the whole reply.
- **`Interpretation`** is the cleaned result. Entities are converted to canonical formats, such as `PF-12345`, `14:30` and amounts as decimal strings.

## Why SupportPilot needs it
The rest of the system relies on these values: a booking reference becomes a lookup key, a category decides which policies are searched. One malformed value mustn't crash the analysis or slip into a lookup.

## Where it lives
- `apps/api/interpretation/output_validation.py`: `parse_provider_output` (strict check) and `normalize_interpretation` (cleaning).
- `apps/api/interpretation/analyze.py`: runs both on every provider result, even from trusted providers.

## How it works here
- Labels or structure wrong → the analysis fails with `llm_invalid_output` (502).
- One entity can't be normalised (for example `PF-4821`, which has four digits) → that entity is dropped, with an `invalid_entity_dropped` warning, and the rest of the analysis is kept.
- Nothing is guessed: an unclear value becomes `null`, never "probably X".

## Common mistakes
- Validating only at the provider. `analyze_ticket` validates again, so a faulty provider or replay recording can't bypass the contract.
- Failing everything for one bad entity. Dropping it with a warning keeps the analysis useful and honest.

## Related
[Structured outputs](structured-outputs.md) · [Grounding](../../docs/architecture/grounding.md) · [Pydantic patterns](pydantic-patterns.md)
