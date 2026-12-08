# Draft lifecycle

Status: PROPOSED (D18, [ADR 0011](../adr/0011-draft-lifecycle.md)). Nothing is implemented. Drafts arrive in Milestone 4; the API contract is written from this page before implementation.

A **draft** is a reply SupportPilot suggests for one ticket. A human agent edits it (optionally) and then approves or rejects it.

**Approved means approved inside SupportPilot, nothing more.** SupportPilot has no sending capability: no send endpoint, field, status or button. What happens to an approved reply afterwards (an agent copying it into another tool, for example) is outside SupportPilot and outside the MVP ([ADR 0002](../adr/0002-human-in-the-loop-assist.md)).

## States

```mermaid
stateDiagram-v2
    [*] --> generated: draft generated
    generated --> edited: agent saves an edit
    edited --> edited: agent saves another edit
    generated --> approved: agent approves
    edited --> approved: agent approves
    generated --> rejected: agent rejects
    edited --> rejected: agent rejects
    approved --> [*]
    rejected --> [*]
```

| State | Meaning | Allowed next |
|---|---|---|
| `generated` | The LLM produced version 1; no agent change yet | `edited`, `approved`, `rejected` |
| `edited` | The agent saved at least one edited version | `edited`, `approved`, `rejected` |
| `approved` | Terminal. The agent approved a specific version inside SupportPilot | none |
| `rejected` | Terminal. The agent rejected the draft | none |

Rules:
- **Terminal states are final.** No edits after approval or rejection. To try again, the agent requests a new draft, which gets a new `draft_id`.
- **Approval is always of a specific version**, so it's unambiguous which text was approved.
- **There is no sending.** `approved` is the final state; there is no send field, endpoint, status or button.
- **The approval rule:** a draft reaches `approved` only through a decision record naming a version, with every fact-check flag on that version acknowledged. It's enforced in the application layer, not by storage, and covered by automated tests ([ADR 0009](../adr/0009-approval-state-before-persistence.md)).

## Representation

Versions are append-only: the original generated text is never overwritten, so evaluation can compare what the AI wrote with what the agent approved.

```json
{
  "draft_id": "d-3f9a1c",
  "ticket_id": "t-10293",
  "analysis_id": "6f1c2a9e-3b7d-4c51-9a8e-2d4f0b7c1e55",
  "status": "approved",
  "versions": [
    {
      "version": 1,
      "origin": "generated",
      "text": "Hi Sam, I'm sorry the shuttle hasn't arrived...",
      "citations": [
        { "kind": "verified_fact", "ref": "booking.car_park.operator" },
        { "kind": "policy_passage", "ref": "shuttle-service#delays" }
      ],
      "fact_check": { "flags": [] },
      "created_by": "system",
      "created_at": "2026-12-06T07:43:10Z",
      "generation": { "model": "<configured model id>", "prompt_version": "draft-v1" }
    },
    {
      "version": 2,
      "origin": "agent_edit",
      "text": "Hi Sam, I'm sorry the shuttle hasn't arrived. I've contacted the car park operator...",
      "citations": [
        { "kind": "verified_fact", "ref": "booking.car_park.operator" },
        { "kind": "policy_passage", "ref": "shuttle-service#delays" }
      ],
      "fact_check": { "flags": [] },
      "created_by": "agent-04",
      "created_at": "2026-12-06T07:45:02Z",
      "generation": null
    }
  ],
  "decision": {
    "outcome": "approved",
    "version": 2,
    "decided_by": "agent-04",
    "decided_at": "2026-12-06T07:45:20Z",
    "acknowledged_flags": [],
    "rejection_reason": null
  }
}
```

| Field | Meaning |
|---|---|
| `versions[0]` | Always the original generated draft (`origin: generated`), with its citations, fact-check result and the model and prompt version that produced it |
| `versions[n > 0]` | Each saved agent edit (`origin: agent_edit`). The fact check runs again on every edited version, because an agent can introduce an amount or date that doesn't match the verified facts |
| `citations` | References to verified-fact fields and policy passages. Carried over to edited versions; the fact check decides whether they still hold |
| `decision` | `null` until a terminal state. `version` is the approved version, or the version current at rejection |
| `acknowledged_flags` | Required when the approved version has fact-check flags: the agent must acknowledge each one explicitly. Approval without acknowledging every flag is refused |
| `rejection_reason` | Required on rejection: one of `wrong_facts`, `wrong_policy`, `tone`, `incomplete`, `other`, plus an optional note. Feeds the evaluation |
| `created_by`, `decided_by` | `system` for generation; an agent ID for edits and decisions. Where agent IDs come from without authentication is D16 |

## How evaluation uses it

- **Draft acceptance** (target ≥ 70% accepted as-is or with minor edits): compare version 1 with the approved version. Approved version 1 = accepted as is.
- **Rejection reasons** show where drafts fail.
- **Fact-check flags on agent edits** show where agents introduce unsupported facts themselves.

## Storage

In memory behind a storage interface until Milestone 6 ([ADR 0009](../adr/0009-approval-state-before-persistence.md)), then PostgreSQL with the same shape. The in-memory store is demo-only and lost on restart.
