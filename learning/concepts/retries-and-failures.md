# Retries and failure handling

**In one line:** retry what a retry can fix, never what it can't, and always count the attempts.

## What it is
A model call can fail in several ways: a timeout, a rate limit, a server error, a bad key, a reply that isn't JSON, a refusal, or a cut-off reply. Each one needs a different response.

## Why SupportPilot needs it
Agents need an answer or a clear error, not a hang or a silent wrong result. Evaluations must count every attempt honestly, because retries cost money.

## Where it lives
`apps/api/providers/openai_provider.py`: `RetryPolicy`, `_is_transient`, `_check_finished`, and the loop in `interpret`.

## How it works here
| Failure | Retried? | Becomes |
|---|---|---|
| Timeout, connection error, rate limit, 5xx | Up to **2** times, waiting 0.5 s and then 1 s | `llm_unavailable` (503) |
| Bad key, quota used up, bad request | No: a retry can't help | `llm_unavailable` (503) |
| Not JSON, or breaks the contract | **Once**, with a correction saying what was wrong | `llm_invalid_output` (502) |
| Refusal or cut-off reply | No | `llm_invalid_output` (502) |

- The SDK's own retries are off (`max_retries=0`), so there's exactly one retry policy.
- Every result and error carries `attempts`, the number of model calls including retries. Token usage is summed over all of them.
- Errors never include the SDK's message (OpenAI's 401 message repeats part of the API key).

## Common mistakes
- Retrying everything, which only delays a guaranteed failure.
- Losing count across retry rounds: a bug found and fixed by the repository audit.

## Related
[Cost and tokens](cost-and-tokens.md) · [Structured outputs](structured-outputs.md) · [Partial failures](partial-failures.md)
