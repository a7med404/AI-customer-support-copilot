# Partial failures

**In one line:** an analysis fails only when the AI interpretation fails; every other problem becomes a labelled unknown and a warning.

## What it is
A design rule: when one source is down, return everything else, clearly marked, instead of failing the whole request.

## Why SupportPilot needs it
A partial, honest analysis ("booking verified, payment unknown") is far more useful to an agent than an error page.

## Where it lives
`apps/api/investigation/investigate.py`: each lookup catches **only** its service's known failure (`BusinessServiceUnavailable`, `PolicyRetrievalUnavailable`) and records it.

## How it works here
| Down | Response |
|---|---|
| The LLM | 502 or 503: there's no analysis without an interpretation |
| The booking service | 200; booking `unavailable`; payment and refund `not_looked_up` |
| The payment service | 200; payment `unavailable`; the booking and refunds are kept |
| The policy library | 200; `policies.status: unavailable`; all facts kept |
| An unexpected bug | 500 `internal_error`, with no details in the body |

Each failure adds a warning (`business_service_unavailable`, `policy_retrieval_unavailable`), and the analysis still returns.

## Common mistakes
- Catching every exception "to be safe". That hides real bugs as "unavailable". Catch only the failures you expect.
- Retrying business lookups inside the request. Here they aren't retried: an unknown is shown instead.

## Related
[Provenance](provenance-and-fact-statuses.md) · [Investigation §5](../../docs/architecture/investigation.md#5-failures-and-edge-cases) · [Retries](retries-and-failures.md)
