# Human in the loop

**In one line:** SupportPilot advises; a human agent decides and sends.

## What it is
A design where the AI prepares and suggests, and a person approves every action that affects a customer.

## Why SupportPilot needs it
A wrong refund, cancellation or message is costly and public. AI errors are inevitable; the human catches them.

## Where it lives
- Every analysis returns `advisory: true`.
- There's **no send capability anywhere**: no endpoint, field, status or button.
- Milestone 4 adds drafts with editing, approval and rejection ([draft lifecycle](../../docs/architecture/draft-lifecycle.md)). An approved draft is approved inside SupportPilot, nothing more.

## How it works here
- Business actions such as refunds and cancellations are out of scope; the mock services are read-only.
- The workspace marks AI output ("AI-generated") and unverified details ("Not verified").

## Common mistakes
- Hiding the AI's uncertainty to look polished. The agent needs it to judge.
- "Temporary" auto-send shortcuts. They tend to become permanent.

## Related
[ADR 0002](../../docs/adr/0002-human-in-the-loop-assist.md) · [Grounding](grounding-and-trust-levels.md)
