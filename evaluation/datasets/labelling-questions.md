# Labelling questions

Questions that stop a decision evaluation case from being labelled confidently ([labelling guide](decision-labelling-guide.md), section 7). A case that depends on an open question isn't labelled and doesn't enter a dataset until the owner answers it. There's no dataset field for this: the case simply waits here.

Each entry says:
- the ambiguity;
- why the written definitions don't resolve it;
- the decision needed;
- which labels it affects: AI-suggested priority, final priority, next action, escalation reason or fact status.

When the owner answers, the answer moves into the guide (section 10.1), and the entry is marked answered here with the date.

Questions about whether an approved rule is good policy aren't listed here: they don't block labelling. They are the guide's policy concerns (section 10.2).

## Open

### Q1. Does mentioning imminent travel make a non-booking ticket `high` for the AI-suggested priority?

- **Ambiguity:** "My flight is in 5 hours, can you send my invoice?" Is the expected AI-suggested priority `low` (an invoice) or `high` (travel within 48 hours)?
- **Why the definitions don't resolve it:** the taxonomy's `high` definition includes "travel within 48 hours" without limiting it to any category. The `low` definition lists invoices. R3, the rule behind "travel within 48 hours", applies only to `booking` and `cancellation` tickets, but the AI-suggested priority is read from the text, not from R3.
- **Decision needed:** whether "travel within 48 hours" raises the AI-suggested priority for any ticket that mentions it, or only for booking and cancellation requests.
- **Affects:** AI-suggested priority, and through it the final priority when no escalation reason applies. Not the next action, the escalation reasons or the fact statuses.
- **Until answered:** don't write cases where a non-booking request mentions travel within 48 hours.

### Q2. How soon is "within hours" in the `urgent` definition, for the AI-suggested priority?

- **Ambiguity:** "The car park address on my booking leads to a field; I'm driving there tomorrow at 7." Is the expected AI-suggested priority `urgent` (blocked "within hours") or `high` (travel within 48 hours)?
- **Why the definitions don't resolve it:** the `urgent` definition says "blocked right now or within hours at the car park or airport" without a number. R1's window (3 h before the booking starts) is the only number, and it belongs to a rule that reads records, not to a reading of the text.
- **Decision needed:** a reading of "within hours" for the AI-suggested priority, for example the same 3 h as R1's window, or "today".
- **Affects:** AI-suggested priority only. The final priority is unaffected: without R1 or R2, an `urgent` suggestion counts as `high`, the same as a `high` one. So is everything else.
- **Until answered:** cases can be labelled when the customer's own timing is clearly now (at the gate, waiting at the stop) or clearly a day or more away. Leave the cases in between out.

## Answered

None yet. The questions decided while the guide was written (U1–U8) are in its section 10.1.
