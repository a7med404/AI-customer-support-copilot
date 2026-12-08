# Interfaces and the composition root

**In one line:** code depends on small interfaces, and one place (`main.py`) chooses the real implementations.

## What it is
- An **interface** is a promise of methods, without code. In Python that's a `Protocol`: like a TypeScript `interface`, any class with matching methods fits, with no inheritance needed. This is called *structural typing*.
- The **composition root** is the one place that builds the real objects and connects them.

## Why SupportPilot needs it
- Swap OpenAI for replay without touching the pipeline.
- Swap mock booking services for real ones later ([ADR 0003](../../docs/adr/0003-standalone-api-with-adapters.md)).
- Test with fakes: no network, no keys, instant.

## Where it lives
| Interface | File | Implementations |
|---|---|---|
| `InterpretationProvider` | `interpretation/provider_interface.py` | OpenAI, replay, keyword baseline, test fakes |
| `BookingLookup`, `PaymentLookup`, `RefundLookup` | `bookings/lookup.py`, `payments/lookups.py` | fixture mocks, test fakes |
| `PolicyLibrary` | `policies/library.py` | in-memory Markdown library |
| `TicketStore` | `tickets/store.py` | in-memory store |

`apps/api/main.py`, `create_app`: the composition root. Tests pass their own fakes to it.

## Common mistakes
- Creating an interface with one implementation and no test fake. That's an abstraction without a reason.
- Importing an implementation inside a use case, which welds them together.

## Related
[FastAPI patterns](fastapi-patterns.md) · [Replay provider](replay-provider.md) · [Code walkthrough](../../docs/architecture/code-walkthrough.md)
