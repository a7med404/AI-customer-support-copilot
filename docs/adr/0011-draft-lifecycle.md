# 0011. Draft lifecycle with immutable versions

- **Status:** proposed (D18; lifecycle shape proposed by the owner)
- **Date:** 2026-12-06
- **Refines:** the lifecycle in [ADR 0002](0002-human-in-the-loop-assist.md) (`generated → approved | edited_and_approved | rejected`). ADR 0002's decision (assist only, human approval mandatory, no sending capability) is unchanged.

## Context

ADR 0002 named the outcomes of a draft but not how edits, versions and decisions are represented. The agent workspace needs to show the original draft, the agent's edits and the final decision; the evaluation needs to compare what the AI wrote with what the agent approved; and the approval rule needs an unambiguous record of which text was approved.

## Decision (proposed)

- Lifecycle: `generated → edited (optional, repeatable) → approved | rejected`. `approved` and `rejected` are terminal. ADR 0002's `edited_and_approved` is represented as `approved` with an edited version.
- Every draft holds **append-only versions**: version 1 is the generated text; each saved edit adds a version. Nothing is overwritten.
- The fact check runs on every version, including agent edits.
- A decision records the outcome, the version it applies to, who decided, when, any acknowledged fact-check flags (required to approve a flagged version) and, for rejections, a reason from a fixed list.
- `approved` means approved inside SupportPilot. No sending capability is introduced: no send endpoint, field, status or button. The term "ready to send" is not used.
- Full representation: [Draft lifecycle](../architecture/draft-lifecycle.md).

## Alternatives

- **Overwrite the draft text on edit.** Simpler, but loses the original, so draft acceptance can't be measured and the audit trail can't show what changed.
- **Allow edits after approval.** Convenient, but makes "which text was approved" ambiguous.
- **Free-text rejection reasons only.** More expressive, but not countable in evaluation; a fixed list plus an optional note keeps both.

## Consequences

- The draft endpoints contract (Milestone 4) follows this shape.
- Draft acceptance is computed from data rather than raters' memory.
- Regenerating means a new draft, so a ticket can have several drafts; the workspace shows the latest and keeps earlier ones visible.
