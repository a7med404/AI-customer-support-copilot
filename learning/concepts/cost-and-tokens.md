# Cost and token tracking

**In one line:** every analysis reports the tokens it used and what they cost, never a guess.

## What it is
Models charge per **token** (about ¾ of a word), with input and output priced separately. Tracking both shows what a feature really costs.

## Why SupportPilot needs it
Choosing a model (D5) is a trade-off between quality, speed and price. Retries multiply cost, so they must be counted.

## Where it lives
- `apps/api/providers/openai_provider.py`: `ModelPrice.cost` and `_sum` (adds up the usage of every call, retries included).
- Settings `SUPPORTPILOT_OPENAI_PRICE_INPUT_PER_1M` and `…_OUTPUT_PER_1M` in `apps/api/core/config.py`.
- The API: `meta.usage` and `meta.estimated_cost_usd`.

## How it works here
- Tokens are taken from what OpenAI reports, never estimated.
- Cost = (input tokens × input price + output tokens × output price) ÷ 1,000,000. It's a `Decimal` rounded half up to 6 places, and returned as a string so no float rounding sneaks in.
- With no price configured, the cost is `null`: unknown, not zero. In replay mode, usage and cost are `null` too.

## Common mistakes
- Using floats for money: `0.1 + 0.2 != 0.3`.
- Reporting a default price when none is set. A wrong number is worse than "unknown".

## Related
[Retries and failures](retries-and-failures.md) · [Evaluation](evaluation.md)
