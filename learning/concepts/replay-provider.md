# Replay provider

**In one line:** serve recorded real answers, so demos run without an API key and tests always give the same result.

## What it is
A provider that doesn't call a model. It looks up a stored answer, recorded once from a real OpenAI run, by a hash of the ticket text and the prompt version.

## Why SupportPilot needs it
- **Demos:** anyone can run the full app with no key and no cost.
- **Tests:** a test can't depend on a real model, which is slow, paid and non-deterministic.

## Where it lives
- `apps/api/providers/replay_provider.py`: `recording_key` (a SHA-256 of the prompt version plus the whitespace-normalised subject and body) and `ReplayInterpretationProvider`.
- `apps/api/providers/recordings/`: one JSON file per synthetic ticket.
- `apps/api/providers/record_replays.py`: makes recordings (`uv run python -m providers.record_replays`).

## How it works here
- An unknown ticket raises `NoReplayRecordingError` (`422 no_replay_recording`). It **never makes up** an answer.
- The model shows as `replay:<model>`, so nobody mistakes a replay for a live call.
- Evaluation **refuses** replay: measuring recorded answers would measure nothing new.
- Recordings are checked against the taxonomy version at startup.

## Common mistakes
- Falling back to a "default" answer for unknown tickets. That's an invented analysis.
- Evaluating on replays and calling it model quality.

## Related
[ADR 0008](../../docs/adr/0008-replay-llm-provider.md) · [Evaluation](evaluation.md) · [Interfaces](interfaces-and-composition-root.md)
