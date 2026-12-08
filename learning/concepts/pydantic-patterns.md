# Pydantic v2 patterns

**In one line:** models that refuse bad data at the door, so the rest of the code can trust what it receives.

## What it is
Pydantic turns type hints into validation: build a model from data and it either matches the contract or raises a clear error.

## Patterns used here
| Pattern | Why | Example |
|---|---|---|
| `extra="forbid"` | Unknown fields are rejected, so a client can't smuggle in "facts" | `AnalyzeTicketRequest` |
| `frozen=True` | Immutable records: no caller can change shared data | the records in `bookings/models.py` |
| `@model_validator(mode="after")` | Rules across several fields | `Fact` (data ⇔ verified), `PolicyEvidence` |
| `@computed_field` | A derived value included in the JSON output | `VerifiedFacts.unknowns` |
| Generics `Fact[T]` | One envelope, typed data | `Fact[BookingData]` |
| `StrEnum` labels | Closed sets that appear in the OpenAPI schema and the TS types | `core/taxonomy.py` |
| `Annotated[str, StringConstraints(...)]` | Reusable formats | `BookingReference` in `core/value_types.py` |
| `SecretStr` | The API key never prints in logs | `core/config.py` |

## Common mistakes
- A plain `@property` for data the API must return: it isn't serialised. Use `@computed_field`.
- Validating with `if` statements scattered through the code, instead of once in the model.

## Related
[Output validation](output-validation.md) · [FastAPI patterns](fastapi-patterns.md)
