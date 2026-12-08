# Structured outputs

**In one line:** ask the model for data that matches a JSON schema, so the reply can be checked by code instead of read by a person.

## What it is
Instead of free text, the request includes a JSON schema, and the model must reply with one JSON object that follows it. OpenAI's *strict* mode makes the model stick to the schema's shape: field names, types and enum values.

## Why SupportPilot needs it
The analysis feeds code, not a person: labels go into the inbox order, entities go into lookups. Free text would need guessing to parse.

## Where it lives
- `apps/api/providers/openai_provider.py`: `OUTPUT_FORMAT` sends the schema with `"strict": True`, using the Responses API.
- `apps/api/interpretation/models.py`: `RawInterpretation`, whose `model_json_schema()` *is* the schema.

## How it works here
1. The schema is generated from the Pydantic model, so the contract and the code can't drift apart.
2. Strict mode can't express every rule. For example, "a subcategory must belong to its category" is a rule across two fields. So the reply is **validated again** in Python ([output validation](output-validation.md)).
3. If the reply breaks the contract, the model gets **one corrective retry** that says what was wrong ([retries and failures](retries-and-failures.md)).

## Common mistakes
- Believing strict mode means correct data. It guarantees the shape, not the truth: a well-formed booking reference can still be invented.
- Writing the schema by hand next to a Pydantic model. Two sources of truth drift apart.

## Related
[Output validation](output-validation.md) · [Prompts and injection](prompts-and-injection.md) · [ADR 0007](../../docs/adr/0007-single-llm-call-deterministic-decisions.md)
