# 0019. Bounded AI priority and safety-first rule precedence

- **Status:** accepted (owner decision, 2026-12-09). Amends [ADR 0006](0006-classification-and-escalation.md) and the D1 rules in the [taxonomy](../product/ticket-taxonomy.md#revisions-after-the-d1-review-2026-12-09-adr-0019).
- **Date:** 2026-12-09

## Context

A review of the D1 rules before implementation found six problems, each a concrete case:
1. **A legal threat outranked a stranded customer.** The R6 row came before the blocking rows, so "I'm stuck at the gate and I'll sue you" went to the team lead instead of the operator. A theft with "my lawyer" lost its claims process the same way.
2. **R6 matched words, not threats.** The name "Sue", "food court" and "What is a chargeback?" all fired.
3. **A ticket could be `high` and "no action needed".** Spam and feedback shared one row placed before R6.
4. **R2's rationale didn't hold.** ADR 0006 said R1 and R2 "rest on something exact", but R2 rests on the AI reading a theft report from untrusted text.
5. **A verified but cancelled or pending booking at the gate** fell through to `reply_with_information`, because "verified" was read as "usable".
6. **Nothing bounded the AI suggestion.** Text that persuaded the model to say `urgent` made a ticket `urgent` with no rule behind it.

## Decision

- **The AI suggestion counts as at most `high`.** `urgent` comes only from R1 (a verified, active booking) and R2 (a reported vehicle theft). The response still reports the AI suggestion as given.
- **R2 becomes `R2_reported_vehicle_theft`:** a precautionary escalation of the customer's report, not a verified fact. It doesn't fire for information questions (intent `get_information`), and nothing about the theft appears in `verified_facts`.
- **R6 uses a deterministic threat matcher:** a first-person stated intent or past action, or a set phrase. Questions, conditions and negations don't match, a bare word never matches, and no LLM call is involved. R6 never fires for `spam`.
- **The next-action table puts operations first.** The order becomes: spam, then claims (damage, break-in, theft), then the operational rows for blocked customers, then R6, then feedback. When R6 fired but a higher row wins, R6 stays in `rules_fired` and the action's reason ends with a note to inform the team lead.
- **"Verified" and "usable" are separate.** A blocking ticket whose verified booking is `pending`, `cancelled` or `completed` gets `contact_car_park_operator`. `reply_with_information` stays for a confirmed booking that is simply outside the active window.

## Alternatives

- **Keep R6 first.** Simple, but it routes a customer who is stuck now to the slowest path.
- **A secondary action field** to carry the team-lead escalation alongside the main action. More precise, but it changes the approved contract and the workspace; the R6 note in the reason and the R6 entry in `rules_fired` carry the signal without either.
- **Let an LLM judge whether text is a threat.** Better at paraphrases, but not deterministic, adds a second model call (against [ADR 0007](0007-single-llm-call-deterministic-decisions.md)), and can be steered by the same text it judges.
- **Drop R2 and treat theft as `high`.** Removes the last text-driven `urgent`, but leaves a stranded, possibly stolen-from customer waiting.

## Consequences

- **Prompt injection can no longer reach `urgent`** through the AI suggestion, only through R2's theft classification. The adversarial evaluation tracks R2 separately.
- **A stranded customer whose booking can't be verified gets `high`, not `urgent`,** until the booking is verified and active (then R1 applies). The evaluation reports this scenario separately.
- **R6 misses some real threats:** third-person threats, soft modals ("I might sue") and paraphrases outside the patterns. The agent still reads the ticket, and the evaluation reports R6 recall.
- **The second escalation is text only.** When claims or an operational row wins, the team-lead escalation lives in the reason and `rules_fired`, not in a structured field. A secondary action can be added later if agents miss it.
- **The decision table grows from 13 to 15 rows,** with test cases NA-01 to NA-41, PR-01 to PR-10 and R6-P01 to R6-N12 in the taxonomy.
