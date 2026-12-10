# Ticket taxonomy

Status: **DECIDED (D1, owner approval 2026-12-08; rules and next-action table revised 2026-12-09, [ADR 0019](../adr/0019-bounded-ai-priority-and-rule-precedence.md)). Decision-engine refinements from the M3.7 design review approved 2026-12-09 ([ADR 0020](../adr/0020-decision-engine-refinements.md)).** This is the single source for the labels SupportPilot predicts, the entities it extracts, the escalation rules, the next-action table and the evaluation labels. Code enums and rule implementations must match it. All numeric thresholds are initial, configurable values ([D9](../open-decisions.md)).

A ticket gets five labels:

| Label | Answers | Produced by | Evaluated as |
|---|---|---|---|
| Category | What is the ticket about? | LLM | Macro-F1 (target ≥ 0.85) |
| Subcategory | Which specific issue within the category? | LLM, must belong to the category | Accuracy (reported) |
| Intent | What does the customer want done? | LLM | Macro-F1 (reported) |
| Sentiment | How does the customer feel? | LLM | Macro-F1 (reported) |
| Priority | How quickly must it be handled? | LLM suggestion, then deterministic rules | Urgent recall (target ≥ 0.95) |

Category and intent are deliberately separate. "My refund still hasn't arrived, I want to cancel my next booking" is category `refund`, intent `cancel`.

## Categories and subcategories

| Category | Subcategory | Example |
|---|---|---|
| `booking` | `change_dates` | "Can I move my parking to 14–21 May?" |
| | `change_car_park` | "I'd like to switch to the car park closer to Terminal 2." |
| | `confirmation_missing` | "I paid but never got a confirmation email." |
| | `booking_details` | "Is my booking for covered parking?" |
| `cancellation` | `cancel_request` | "Please cancel PF-48213, my flight was cancelled." |
| | `cancellation_terms` | "Can I still cancel for free if I fly tomorrow?" |
| `refund` | `refund_status` | "Where is my refund? It's been two weeks." |
| | `refund_request` | "I didn't use the parking, I want my money back." |
| | `refund_amount_dispute` | "You only refunded half, I expected the full amount." |
| `payment` | `double_charge` | "I was charged twice for the same booking." |
| | `payment_failed` | "Payment failed but money left my account." |
| | `wrong_amount` | "I was charged more than the price shown." |
| | `invoice_request` | "I need an invoice with my company details." |
| `arrival_access` | `cannot_find_car_park` | "The address takes me to a field, where is the car park?" |
| | `shuttle_not_arrived` | "I've been waiting 40 minutes for the shuttle." |
| | `entry_refused` | "The gate won't open and nobody answers the intercom." |
| `vehicle_return` | `vehicle_not_ready` | "I landed an hour ago and my car still isn't here." |
| | `keys_issue` | "The staff can't find my keys." |
| | `extra_charge_on_return` | "They want €40 extra because my flight was late." |
| `damage_incident` | `vehicle_damage` | "There's a new dent in my door." |
| | `vehicle_break_in` | "My car was broken into and my bag was taken." |
| | `vehicle_theft` | "My car is gone. It's not in the car park." |
| | `lost_property` | "I left my sunglasses on the shuttle." |
| `general` | `general_question` | "Do you offer parking at Eindhoven?" |
| | `account_access` | "I can't log in to see my bookings." |
| | `feedback` | "Great service, the shuttle driver was very helpful." |
| `other` | `unclassifiable` | Unclear, empty or unrelated to ParkFly |
| | `spam` | Advertising or automated messages |

9 categories, 28 subcategories. `other` gives the model a correct answer for tickets that don't fit.

**Blocking subcategories** are the ones where the customer is typically stuck right now: `cannot_find_car_park`, `shuttle_not_arrived`, `entry_refused`, `vehicle_not_ready`, `keys_issue`. Rules R1 and R7 use this set. `extra_charge_on_return` is not blocking: it's a money dispute, even if raised at the car park.

## Intent

| Intent | Meaning |
|---|---|
| `get_information` | Wants an answer or explanation |
| `get_status` | Wants to know where something stands (booking, refund, shuttle) |
| `change_booking` | Wants a booking modified |
| `cancel` | Wants a booking cancelled |
| `get_refund` | Wants money back |
| `report_problem` | Reports something going wrong, now or in the past |
| `complain` | Wants dissatisfaction acknowledged or compensated |
| `get_document` | Wants an invoice or confirmation |
| `none` | No actionable request (feedback, spam) |

When a ticket has several requests, the label is the one the customer most needs resolved. Secondary requests appear in the summary.

## Sentiment

| Sentiment | Meaning |
|---|---|
| `positive` | Satisfied or thankful |
| `neutral` | Factual, no strong emotion |
| `negative` | Unhappy, frustrated or disappointed |
| `very_negative` | Angry or hostile |

Sentiment is shown to the agent (for tone) and evaluated, but **drives no deterministic decision**: no escalation rule and no next-action rule reads it. How upset a customer is doesn't tell us how time-critical the problem is.

## Entities (canonical list)

Every document and the API contract refer to this list. All entities are **AI interpretation**: extracted from untrusted text, validated for format, never treated as verified facts. A booking reference becomes meaningful only when a lookup returns `verified`.

| Entity | Type | Normalisation and validation | Invalid value |
|---|---|---|---|
| `booking_reference` | string or null | Upper-case, hyphen inserted (`pf48213` → `PF-48213`); must match `PF-\d{5}` | `null` + `invalid_entity_dropped` |
| `airport` | string or null | As written, trimmed | — |
| `car_park` | string or null | As written, trimmed | — |
| `flight_time` | string or null | `HH:MM`, 24-hour, as stated by the customer (no time zone assumed) | `null` + warning |
| `flight_number` | string or null | Upper-case, no spaces; must match `[A-Z0-9]{2}\d{1,4}` | `null` + warning |
| `licence_plate` | string or null | Upper-case, spaces and hyphens removed | — |
| `dates` | list of `{value, role}` | `value` ISO date; `role` ∈ `start`, `end`, `travel`, `other` | Item dropped + warning |
| `amounts` | list of `{value, currency}` | `value` decimal string; `currency` ISO 4217 | Item dropped + warning |

## Priority

| Priority | Definition | First-response target (fictional ParkFly policy) |
|---|---|---|
| `urgent` | The customer is blocked right now or within hours at the car park or airport, or the vehicle has been stolen | 15 minutes |
| `high` | Money is wrong (double charge, disputed refund), vehicle damage or break-in, travel within 48 hours, a legal or chargeback threat, or a customer reporting a blocking problem whose booking can't be verified or whose booking times are inconsistent | 2 hours |
| `normal` | A request that needs action but isn't time-critical, including lost property | 24 hours |
| `low` | Information, feedback, invoices, spam | 72 hours |

**Thresholds** (D9: configuration, initial values approved with D1):

| Value | Default |
|---|---|
| R1 window around the booking | 3 h before `starts_at` to 3 h after `ends_at` |
| R3 imminent-travel window | 48 h after `received_at` |

### How the final priority is decided

1. The LLM suggests a priority from the text (`priority_suggestion`). The response reports it as given.
2. **The AI suggestion counts as at most `high`.** An `urgent` suggestion contributes `high` to the final priority. Only R1 and R2 can make a ticket `urgent` (revised 2026-12-09, [ADR 0019](../adr/0019-bounded-ai-priority-and-rule-precedence.md)).
   **Spam (ADR 0020):** for subcategory `spam` the AI suggestion counts as `low` and **no rule fires, R1 to R7 alike**, so the final priority is always `low`, matching its action `no_action_needed`.
3. Every escalation rule below is evaluated. Rules don't depend on each other's order; each one fires or doesn't.
4. **Rules can only raise priority.** The final priority is the highest of the bounded AI suggestion and every fired rule.
5. Each fired rule is reported with its reason, for example which booking times for R1 or which sentence for R6.

### Escalation rules

Definitions used by the rules and the table:
- **Spam guard (ADR 0020):** every rule below has the precondition *subcategory is not `spam`*. It's checked before any rule's own condition, so it holds even for combinations the taxonomy makes impossible (spam can't have a blocking subcategory, a theft subcategory or category `booking`).
- **Blocking subcategories:** `cannot_find_car_park`, `shuttle_not_arrived`, `entry_refused`, `vehicle_not_ready`, `keys_issue`. Each belongs to `arrival_access` or `vehicle_return`.
- **Verified booking:** the booking service found the booking (fact status `verified`). This says the record exists; it says nothing about whether the booking can be used.
- **Confirmed booking:** a verified booking whose status is `confirmed`. Only a confirmed booking can be used for parking. A verified booking can also be `pending`, `cancelled` or `completed`.
- **Booking times and the active window** (ADR 0020). Every comparison is between instants: each timestamp carries its own offset (the request schema and the booking model both reject times without one), and two times in different offsets are compared as the same moment, never by their wall-clock digits. Reasons show times in UTC. The window has three states:
  - **Active:** `starts_at − 3 h ≤ received_at ≤ ends_at + 3 h`, both ends inclusive.
  - **Outside:** valid times that put `received_at` before `starts_at − 3 h` or after `ends_at + 3 h`.
  - **Unknown:** the times can't be trusted: `ends_at` is before `starts_at` (the `booking_ends_before_start` inconsistency). A verified booking can't lack its times (the booking model requires both), and an unavailable booking isn't verified at all. Unknown is never read as outside.
- **Active booking:** a confirmed booking whose window is active.
- **R3 window** (ADR 0020): `received_at ≤ starts_at ≤ received_at + 48 h`, both ends inclusive. A booking that started before the ticket arrived isn't "imminent travel"; while it's running, R1 covers blocking problems.
- **Payment evidence for R4 (ADR 0020).** Investigation reports each inconsistency as a structured finding. R4 reads two separate things, and never treats "unavailable" as "consistent":
  - **Charge consistency**, from the payment record alone. Exactly one of:
    - **not looked up** (no verified booking to ask with);
    - **not found** (the payment service answered: no payment record);
    - **unavailable**;
    - **verified, consistent:** no `charge_amount_mismatch`;
    - **verified, inconsistent:** a successful charge differs from the booking price.
  - **Refund comparison**, from the refund and payment records together. Exactly one of:
    - **not evaluated:** either record isn't verified, for example the refund service is unavailable. It's not consistent, only unknown;
    - **consistent:** paid refunds don't exceed successful charges;
    - **inconsistent:** `refunds_exceed_charges`.
  - **R4's scope:** R4 confirms a duplicate charge *from the charge records*. It needs charge consistency *verified, consistent* and a refund comparison that isn't *inconsistent*.
    - A comparison that was **not evaluated** doesn't block R4, because the duplicate is proven by the charges alone. R4's evidence then says "refund comparison not evaluated (refund unavailable)", never "consistent".
    - `refund_paid_on_unfinished_booking` and `booking_ends_before_start` concern the booking, not its charges, and don't block R4.

| Rule | Triggers when | Evidence it needs | Raises to | Verified data required? | When data is unknown |
|---|---|---|---|---|---|
| `R1_active_booking_blocked` | Blocking subcategory **and** active booking (confirmed, valid times, window active: provably active) | AI subcategory; verified booking status and times; `received_at` | `urgent` | Yes: the booking | Doesn't fire. R7 covers the unverified case and unknown times |
| `R2_reported_vehicle_theft` | Subcategory `vehicle_theft` **and** the AI intent is not `get_information` | AI subcategory and intent (the customer's report) | `urgent` | No | Fires regardless: a **precautionary** escalation of a reported theft, not a verified one (below) |
| `R3_imminent_travel` | Category `booking` or `cancellation`, confirmed booking with valid times, `starts_at` inside the R3 window | AI category; verified booking status and start | `high` | Yes: the booking | Doesn't fire. A missing booking is never read as "no travel soon"; the AI suggestion still applies |
| `R4_duplicate_charge_confirmed` | Charge consistency *verified, consistent* with more than one successful charge, **and** a refund comparison that isn't *inconsistent* (above) | Verified payment record; the refund comparison's state | `high` | Yes: the payment | Doesn't fire. "Charged twice" in the text alone is a claim, so the AI suggestion still applies |
| `R5_vehicle_damage_or_break_in` | Subcategory `vehicle_damage` or `vehicle_break_in` | AI subcategory | `high` | No | Fires regardless |
| `R6_legal_or_chargeback_threat` | The R6 threat matcher (below) finds a threat in the subject or body | Ticket subject and body; AI subcategory | `high` | No | Fires regardless of facts; the matched sentence is shown |
| `R7_unverified_booking_blocked` | Blocking subcategory, the AI intent is not `get_information`, **and** either the booking is **not** `verified` (`not_found`, `not_looked_up` or `unavailable`) **or** (ADR 0020) it's verified and `confirmed` but its window is **unknown** (inconsistent times) | AI subcategory and intent; booking fact status; for unknown times, the `booking_ends_before_start` finding | `high` | No: it exists for the case where the booking can't be shown to be usable now | This *is* the unknown case: a `high` floor, never `urgent`. A `pending`, `cancelled` or `completed` booking is not covered: its status is known |

**Why only R1 and R2 reach `urgent`:** `urgent` claims an agent's immediate attention, so it's reserved for two defined situations. R1 rests on verified data: a confirmed booking that is active right now. R2 rests on the customer's report, as classified by the AI. Neither the AI suggestion nor any other rule can reach `urgent` (ADR 0019).

**R2 is precautionary, not verified.** No business service can confirm a theft, so R2 escalates the customer's *report*, read by the AI from untrusted text. Its reason says so ("Customer reports vehicle theft; reported, not verified"), and nothing about the theft appears in `verified_facts`. A false report costs one urgent review; a real theft left waiting strands the customer and delays the police. Known limitation: a crafted message that the AI classifies as `vehicle_theft` reaches `urgent`. The evaluation's adversarial set tracks this.

**R7 and unknown booking times (ADR 0020).** A blocked customer whose confirmed booking has inconsistent times can't be shown to be inside or outside the active window. That's the same uncertainty as an unverified booking, so R7 gives the same `high` floor. R1 still needs a provably active window, so unknown times never reach `urgent`. The rule keeps its ID, `R7_unverified_booking_blocked`, for stability; its reason names which case applied ("booking not verified" or "booking times inconsistent").

**R2, R7 and ordinary questions:** with intent `get_information`, a theft subcategory ("Is my car insured against theft?") or a blocking subcategory ("How do I find the car park?") is a question, not a report. R2 and R7 don't fire for it; the bounded AI suggestion still applies. A customer reporting a problem or asking for status ("Where's the shuttle? I've waited 40 minutes") keeps the escalation.

#### Reason templates for the rules

Approved 2026-12-10. Each fired rule explains itself in one sentence that keeps three things apart:
- **what the records verified:** "booking PF-48213 is verified, confirmed and active";
- **what the customer reports, as read by the AI:** "the customer reports…", "reported, not verified";
- **what is unknown:** "can't be verified", "is unknown", "weren't compared".

Times are shown as `2026-12-06 06:00 UTC`. Codes such as `entry_refused` appear as their enum values; the workspace maps them to labels.

| Rule | Reason |
|---|---|
| R1 | "The customer reports {subcategory}, and booking {reference} is verified, confirmed and active ({starts_at} to {ends_at}; ticket received {received_at})." |
| R2 | "The customer reports a vehicle theft (reported, not verified); escalated as a precaution." |
| R3 | "Booking {reference} is verified and confirmed, and starts {starts_at}, within 48 h of the ticket ({received_at})." |
| R4, refunds compared | "The payment record shows {n} successful charges, each matching the booking price; refunds were compared with the charges and don't exceed them." |
| R4, refunds not compared | "The payment record shows {n} successful charges, each matching the booking price; refunds weren't compared with the charges (refund record not verified), so this rests on the charges alone." |
| R5 | "The customer reports {vehicle damage / a vehicle break-in} (reported, not verified)." |
| R6 | "Potential legal or chargeback threat in the ticket: \"{matched sentence}\"" |
| R7 | "The customer reports {subcategory}, and {why}.", where {why} names the case (below) |

R7's {why} keeps each unknown case distinct:

| Case | {why} |
|---|---|
| No reference | "no booking reference was given, so the booking can't be verified" |
| Malformed reference | "the booking reference given isn't valid, so the booking can't be verified" |
| No matching booking | "booking reference {reference} ({from the customer's message / entered with the ticket}) matches no booking, so the booking can't be verified" |
| Booking service down | "the booking service is unavailable, so the booking is unknown" |
| Inconsistent booking times | "booking {reference} is confirmed, but its times are inconsistent, so whether it's active is unknown" |

**Evidence.** Each fired rule and each chosen row keeps the facts that made it match, each marked with its kind:
- **`verified_fact`:** data from a verified record.
- **`lookup`:** how a lookup ended, such as `not_found` or `unavailable`.
- **`request`:** what came with the ticket, such as its time or a reference typed by the agent.
- **`ai_label`:** the AI's reading, including a reference extracted from the customer's text.
- **`ticket_text`:** the customer's own words.
- **`policy`:** a policy passage ID.
- **`threshold`:** a configured threshold.
- **`finding`:** an investigation finding.

The reference and its origin are always kept. Only the answer rows (`blocked_outside_window`, `default`) cite policy passages, and only those that were retrieved. A passage is ParkFly's wording, never proof of a booking or payment fact.

**Records that disagree** (`business_data_inconsistent`): R1 and R3 read one record, the booking, so they still use it, but only when its times are valid. Inconsistent times make the window unknown (R7, not R1). R4 needs consistent charges, because a charge that disagrees with the booking price can't confirm a duplicate.

**Sentiment and claims:** no rule reads sentiment, and no rule reads claim checks. Frustration or anger alone never raises priority, and only verified facts can confirm what a customer claims.

**Spam:** no rule fires for subcategory `spam` (the spam guard above), and the AI suggestion counts as `low`, so spam is always `low` with `no_action_needed` (ADR 0020). Marketing or scam text that happens to contain threat wording ("reply now or we will take legal action") is not a customer's threat. In practice only R4 and R6 could otherwise have fired on spam; the guard also covers R1, R2, R3, R5 and R7 explicitly, so no future change to categories can break it. Known limitation: the spam label comes from the AI, so a real threat or a real duplicate charge in a ticket misclassified as spam isn't escalated. The ticket still appears in the inbox, and the evaluation reports spam precision.

#### R6 threat matcher (version 1)

R6 looks for a **threat** made by the customer, not for words. A mention ("Sue at your desk helped me"), a question ("What is a chargeback?"), a hypothetical ("My bank said I could dispute the charge") or a negated statement ("I won't take legal action") is not a threat. The matcher is deterministic code, versioned with `rules_version`; no LLM call is involved.

1. **Normalise** the subject and body: lower case, curly apostrophes to `'`, whitespace collapsed. A contraction counts as its subject plus the rest: `i'll` is `i` + `'ll`, `we're` is `we` + `'re`, `i've` is `i` + `'ve`.
2. **Split into sentences** at `.`, `!`, `?`, `;` and line breaks.
3. **Skip questions:** a sentence ending in `?` never matches.
4. **Conditions: a threat in the main clause counts; an action inside the condition doesn't** (ADR 0020).
   - **Where a condition starts:** at a condition word: `if`, `unless`, `whether`, `in case`, `suppose`, `what if`.
   - **Where it ends:** at the first of a comma, the word `then`, or a later first-person subject (`i`, `we`, or a contraction of them) that starts a pattern from step 5. The condition's own subject, the first word after the condition word, never ends it.
   - **Conditional threat (fires):** the condition is about what the company does, and the threat is in the main clause:
     - "If you don't refund me, I will sue."
     - "Unless you refund me I'll take legal action." Here the condition ends at "I'll": no comma is needed.
     - "If I don't get my money back I will file a chargeback." The condition's own subject "I" doesn't end it; the later "I will" does.
   - **Hypothetical (doesn't fire):** the action is inside the condition ("If I sued you, would I win." or "What if I filed a chargeback."), or the sentence is a question ("If I sued you, what would happen?").
   - **Not intents:** a hypothetical modal (`would`, `could`, `might`, `may`) is never an intent, so "I would sue you if I could afford it" doesn't fire.
5. **Match one of three patterns**, as whole words, with nothing in between except the optional words shown:
   - **Stated intent:** a first-person subject (`i`, `we`), then an intent (`will`, `'ll`, `shall`, `am going to`, `'m going to`, `are going to`, `'re going to`, `intend to`, `plan to`, `am planning to`, `'m planning to`, `want to`, `have decided to`, `'ve decided to`), optionally one of `also`, `now`, `then`, `definitely`, `immediately`, `just`, `still`, then an **action**.
   - **Action already taken:** a first-person subject, optionally `have`, `'ve`, `had` or `'d`, optionally `already`, then a **past action**.
   - **Set phrases:** `see you in court`; `you will hear from my` / `you'll hear from my` + `lawyer`, `solicitor` or `attorney`; `my lawyer`, `my solicitor` or `my attorney` + `will be in touch` or `will contact you`.

| Action (stated intent) | Past action (already taken) |
|---|---|
| `file`, `open`, `start`, `raise`, `request`, `initiate` or `submit` + `a chargeback` (also spelled `a charge back`, `a charge-back`) | `filed`, `opened`, `started`, `raised`, `requested`, `initiated` or `submitted` + `a chargeback` (any spelling) |
| `charge it back`, `charge this back`, `charge the payment back` | `charged it back`, `charged this back`, `charged the payment back` |
| `dispute the`/`this` + `charge`, `payment` or `transaction` (optionally `with my bank`) | `disputed the`/`this` + `charge`, `payment` or `transaction` |
| `ask my bank to reverse the`/`this` + `charge` or `payment` | `asked my bank to reverse the`/`this` + `charge` or `payment` |
| `sue`, optionally followed by `you`, `parkfly`, `your company` or `the company` (after a stated intent only, so the name Sue never matches) | `sued you`, `sued parkfly` |
| `take you`, `take parkfly` or `take this` + `to court` or `to small claims` | `taken`/`took you` or `parkfly` + `to court` or `to small claims` |
| `take legal action`, `take legal steps`, `start legal proceedings` | `taken`/`took legal action`, `taken`/`took legal steps`, `started legal proceedings` |
| `contact`, `call`, `instruct`, `involve`, `consult` or `get` + `my lawyer`, `my solicitor` or `my attorney` | `contacted`, `called`, `instructed`, `involved`, `consulted`, `spoken to` or `spoke to` + `my lawyer`, `my solicitor` or `my attorney` |
| `report you`, `report parkfly` or `report this` + `to consumer protection` or `to trading standards` | `reported you`, `reported parkfly` or `reported this` + `to consumer protection` or `to trading standards` |

Negation is handled by structure: the patterns need the intent and the action next to each other, so "I will **not** file a chargeback", "I **don't want to** sue" and "I **haven't** contacted my lawyer" don't match. A bare word is never enough: `sue` only matches right after a stated intent ("I will sue"), so the name Sue doesn't; `court` only matches inside "to court" or "see you in court", so "food court" doesn't.

The reason names the matched sentence, for example: R6 fired on "If this isn't refunded by Friday, I will file a chargeback."

Known limitations, accepted for version 1:
- **False negatives:** a threat by someone else ("My husband will take legal action"), a softer modal ("I might sue"), a rhetorical question ("Do you want me to call my lawyer?") or a paraphrase outside the patterns isn't matched. The agent still reads the ticket; the evaluation reports R6 recall.
- **Deliberate triggering:** a customer, or an injected message, can write a threat to reach `high`. It can't reach `urgent`, and the sentence is shown. A false `high` costs far less than a missed legal threat.

#### Changes from the reviewed version

| Rule | Before | After | Why |
|---|---|---|---|
| R1 | Any `arrival_access`/`vehicle_return` ticket with booking active or within 6 h | Blocking subcategories only, `confirmed` bookings only, 3 h window around the booking | A money dispute raised at the car park isn't urgent; a question five hours before arrival isn't either |
| R2 | `theft_or_loss` → `urgent` | `vehicle_theft` → `urgent` only | Theft of the vehicle strands the customer and involves the police. Lost property is its own subcategory with no rule (`normal`); break-ins moved to R5 |
| R3 | Any booking starting within 48 h | Adds: booking `confirmed` | A cancelled or pending booking has no imminent travel to protect |
| R4 | More than one successful charge | Adds: consistent payment data | Inconsistent records can't confirm a duplicate (D1, 2026-12-08) |
| R5 | `vehicle_damage` → `high` | Adds `vehicle_break_in` | Serious, but not time-critical once reported |
| R6 | Sentiment `very_negative` → `high` | Legal or chargeback phrases → `high`; sentiment not used | Anger doesn't measure time-criticality; a legal threat has a concrete consequence |
| R7 | Unverified booking on any access/return ticket → `urgent` | Blocking subcategory, intent not `get_information` → `high` | Unverifiable access tickets mustn't trigger the most expensive escalation, and access questions aren't disruptions (D1, 2026-12-08) |

#### Revisions after the D1 review (2026-12-09, ADR 0019)

| Item | Before | After | Why |
|---|---|---|---|
| AI suggestion | Could make any ticket `urgent` | Counts as at most `high` | `urgent` is reserved for the defined rules R1 and R2; text that persuades the model can't claim an agent's immediate attention |
| R2 | `R2_vehicle_theft`, any `vehicle_theft` ticket | `R2_reported_vehicle_theft`, intent not `get_information`; documented as precautionary | It escalates a report, not a verified fact, and a question about theft isn't a report |
| R6 | Whole-word phrase list (`sue`, `court`, `chargeback`, …) | Threat matcher: first-person intent or past action, skipping questions, conditions and negations; never fires for `spam` | The phrase list matched the name Sue, "food court" and questions about chargebacks |
| Next action: blocked customer vs. legal threat | R6 row before every blocking row | Operational blocking rows before R6; R6 kept as a fired rule and noted in the reason | A customer stuck at the car park must not lose the operational response |
| Next action: claims vs. legal threat | R6 row before claims | Claims before R6; R6 noted in the reason | Damage, break-in and theft keep their claims process |
| Next action: spam and feedback | One row, before R6 | Spam first (`no_action_needed`, R6 never fires); feedback after R6 | A genuine threat in feedback still reaches the team lead |
| Next action: verified but unusable booking | Blocking + verified, not active → `reply_with_information` | Blocking + verified `pending`, `cancelled` or `completed` → `contact_car_park_operator` | A customer turned away with a booking in the wrong state needs the operator, not a generic answer |

Trade-off accepted: a genuinely stranded customer whose booking can't be verified gets `high`, not `urgent`: R7 guarantees `high`, the AI suggestion can't go higher, and the next action asks for the booking reference or checks it by hand first. Once the booking is verified and active, re-analysis makes it `urgent` through R1. The evaluation reports this scenario separately.

## Next-action decision table

**DECIDED ([ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md), D2; rows approved with D1, revised 2026-12-09 in [ADR 0019](../adr/0019-bounded-ai-priority-and-rule-precedence.md)):** the next action is chosen by this deterministic table, not by the LLM. The LLM contributes the labels it reads from; the business services contribute the facts.

### Actions

This is the canonical next-action enum: nine values, all returned by the table below, all listed in the [API contract](../api/tickets-analyze.md#decisionnext_actionaction) with their workspace labels.

| Action | Meaning for the agent |
|---|---|
| `no_action_needed` | Nothing to do beyond closing or acknowledging |
| `escalate_to_team_lead` | Hand to the team lead (legal or chargeback threat) |
| `forward_to_claims` | Hand to the claims process (damage, break-in, theft) |
| `request_booking_reference` | Get or confirm a valid booking reference: there is none, the one given is malformed, or it matches no booking. The reason says which (below) |
| `check_booking_manually` | The booking service is unavailable: look the booking up by hand before acting, without asking the customer again |
| `contact_car_park_operator` | Contact the operator running the car park or shuttle |
| `forward_to_finance` | Hand to finance (payment problems, refund requests and disputes) |
| `request_more_details` | Ask the customer what they need |
| `reply_with_information` | Verified facts and policy are enough to answer |

### Fact-status groups used by the table

- **Unresolved reference:** the reference didn't lead to a booking. Three different situations share one action, `request_booking_reference`, each with its own reason (the [reason templates](#reasons-for-an-unresolved-reference) below):
  - **No reference:** booking `not_looked_up`, reason `no_booking_reference`.
  - **Malformed reference:** booking `not_looked_up`, reason `invalid_booking_reference`.
  - **No matching booking:** booking `not_found`. A valid reference was looked up and matches no booking. Where the reference came from (`booking_reference_used.origin`) decides who checks it first.

  None of them is read as "the customer has no booking".
- **Service down:** booking `unavailable`. The reference may be fine, so asking the customer again would be wrong.
- **Verified:** booking `verified`. Split further by booking status and window:
  - **Not usable:** `pending`, `cancelled` or `completed`.
  - **Confirmed, active:** R1 fired.
  - **Confirmed, times unknown:** the booking's times can't be trusted (`booking_ends_before_start`).
  - **Confirmed, outside:** valid times, outside the active window.

A **booking-related category** is any of `booking`, `cancellation`, `refund`, `payment`, `arrival_access`, `vehicle_return`.

### Rows

Rows are evaluated in order; **the first match wins**. Inputs are the AI's category and subcategory, the booking's fact status, status and window, and whether R1 or R6 fired. Sentiment and intent are not inputs. Each row has a **stable ID**, which doesn't change when rows are added or reordered. Tests and the engine refer to rows by ID; the numbers are only the current order. Each action carries a reason, which the backend returns with it.

**The R6 note.** When R6 fired but a row above `legal_threat` wins (any of rows 2–7; spam never has R6), the action stays and its reason ends with: "Potential legal or chargeback threat also detected ("…"): inform the team lead." R6 is also listed in `decision.priority.rules_fired` with the matched sentence. So a fired R6 is always visible: as the action (`legal_threat`) or as the note. The contract has no secondary-action field ([limitation](../api/tickets-analyze.md#decision)).

| # | ID | Condition | Action | Reason shown to the agent |
|---|---|---|---|---|
| 1 | `spam` | Subcategory `spam` | `no_action_needed` | Spam; nothing to resolve. (No rule fires for spam; priority `low`) |
| 2 | `safety_incident` | Subcategory `vehicle_damage`, `vehicle_break_in` or `vehicle_theft` | `forward_to_claims` | Damage, break-in or theft goes to claims; a reported theft is not verified. + R6 note |
| 3 | `blocked_no_reference` | Blocking subcategory and an **unresolved reference** | `request_booking_reference` | The [unresolved-reference reason](#reasons-for-an-unresolved-reference), then: "Once the booking is verified, contact the operator." + R6 note |
| 4 | `blocked_service_down` | Blocking subcategory and booking **service down** | `check_booking_manually` | The booking service is unavailable; check the booking by hand, then contact the operator. Don't ask the customer again. + R6 note |
| 5 | `blocked_active_booking` | Blocking subcategory, booking **confirmed** and **active** (R1 fired) | `contact_car_park_operator` | The customer is blocked during an active booking; the operator can act on site. + R6 note |
| 6 | `blocked_booking_not_usable` | Blocking subcategory, booking **verified** but `pending`, `cancelled` or `completed` | `contact_car_park_operator` | The booking is {status}, not confirmed, but the customer reports an access or return problem. Check with the operator before the customer is turned away. + R6 note |
| 7 | `blocked_booking_times_unknown` (ADR 0020) | Blocking subcategory, booking **confirmed**, times **unknown** | `contact_car_park_operator` | The booking is confirmed, but its times are inconsistent, so whether it's active is unknown. Check with the operator before the customer is turned away. + R6 note |
| 8 | `legal_threat` | R6 fired | `escalate_to_team_lead` | Potential legal or chargeback threat: "{matched sentence}" |
| 9 | `feedback` | Subcategory `feedback` | `no_action_needed` | Feedback; acknowledge it |
| 10 | `blocked_outside_window` | Blocking subcategory, booking **confirmed**, times valid and **outside** the active window | `reply_with_information` | The booking is confirmed but not active now; the booking details and policies answer the question |
| 11 | `lost_property` | Subcategory `lost_property` | `contact_car_park_operator` | The operator keeps lost property |
| 12 | `booking_no_reference` | Booking-related category and an **unresolved reference** | `request_booking_reference` | The [unresolved-reference reason](#reasons-for-an-unresolved-reference) |
| 13 | `booking_service_down` | Booking-related category and booking **service down** | `check_booking_manually` | The booking service is unavailable; check the booking by hand |
| 14 | `payment_or_refund` | Subcategory `double_charge`, `payment_failed`, `wrong_amount`, `refund_request`, `refund_amount_dispute` or `extra_charge_on_return` | `forward_to_finance` | A payment or refund problem goes to finance |
| 15 | `unclear` | Subcategory `unclassifiable` | `request_more_details` | The request is unclear |
| 16 | `default` | Anything else | `reply_with_information` | Verified facts and policies are enough to answer |

How blocking subcategories are covered. Every blocking subcategory belongs to `arrival_access` or `vehicle_return`, so rows 3–7 and 10 give every booking situation exactly one row:

| Booking situation | Row |
|---|---|
| Unresolved reference (none, malformed, or no matching booking) | `blocked_no_reference` |
| Service down | `blocked_service_down` |
| Verified, not usable | `blocked_booking_not_usable` |
| Confirmed, active | `blocked_active_booking` |
| Confirmed, times unknown | `blocked_booking_times_unknown` |
| Confirmed, outside the window | `blocked_outside_window` (after `legal_threat`) |

- **Unverified bookings never reach operator contact,** and a service outage never makes the agent ask again (D1).
- **Only valid times prove "outside":** unknown times get operator contact, never the generic answer.
- **`blocked_outside_window` comes after `legal_threat`,** because it's an answer, not an operational response, so a genuine threat there still reaches the team lead.

#### Reasons for an unresolved reference

Clarified 2026-12-10 (owner decision; same rows and action as D1). Rows `blocked_no_reference` and `booking_no_reference` say why the reference didn't lead to a booking, and who should act first. The reasons state only what the records show; they don't guess at a cause.

| Situation | How it's recognised | Reason |
|---|---|---|
| No reference | booking `not_looked_up`, reason `no_booking_reference` | "No booking reference was given. Ask the customer for their booking reference." |
| Malformed reference | booking `not_looked_up`, reason `invalid_booking_reference` | "The booking reference given isn't valid: booking references are PF- followed by 5 digits. Ask the customer for the correct one." |
| No matching booking, reference from the customer | booking `not_found`, `booking_reference_used.origin` is `extracted` | "Booking reference {reference}, from the customer's message, doesn't match any booking. Ask the customer to check it and send the correct one." |
| No matching booking, reference entered by the agent | booking `not_found`, `booking_reference_used.origin` is `request_field` | "Booking reference {reference}, entered with the ticket, doesn't match any booking. Check the entry against the customer's message before contacting the customer." |

On `blocked_no_reference`, the reason continues with "Once the booking is verified, contact the operator." Then comes the R6 note when R6 fired.

**Feedback and R6:** `legal_threat` (row 8) comes before `feedback` (row 9), so a genuine threat in feedback is escalated with the matched sentence as its reason (NA-32). Feedback without a threat is acknowledged.

**Payment service unavailable:** the table reads only the booking's status. A payment ticket with a verified booking whose payment service is down still goes to finance (`payment_or_refund`). Finance checks payments in its own systems, and the `business_service_unavailable` warning tells the agent the payment is unknown.

**Booking email mismatch:** no row of its own. The `booking_customer_mismatch` warning, shown above the workspace, tells the agent to verify identity before discussing the booking.

### Scenario review (D1)

| # | Scenario | Inputs | Rules fired | Final priority | Row → action | Why |
|---|---|---|---|---|---|---|
| 1 | General booking question: "Is my booking for covered parking?" PF-27741 verified | `booking_details`; booking verified, not blocking | none | AI suggestion (typically `low`) | `default` → `reply_with_information` | The verified booking answers it; nothing is time-critical |
| 2 | Payment issue: "I was charged twice for PF-27741" with two successful charges, consistent data | `double_charge`; payment verified and consistent | R4 | `high` | `payment_or_refund` → `forward_to_finance` | Money is wrong, confirmed by records |
| 3 | Ordinary lost property: "I left my sunglasses on the shuttle" | `lost_property` | none | AI suggestion (typically `normal`) | `lost_property` → `contact_car_park_operator` | Not time-critical; the operator keeps lost items |
| 4 | Vehicle theft: "My car is gone from the car park" | `vehicle_theft`, `report_problem` | R2 | `urgent` | `safety_incident` → `forward_to_claims` | A reported theft, escalated as a precaution; claims leads. Not a verified fact |
| 5 | At the gate, can't enter: PF-48213 verified, active | `entry_refused`; booking active | R1 | `urgent` | `blocked_active_booking` → `contact_car_park_operator` | Blocked now during a verified, active booking |
| 6 | Needs the car back now: "I landed an hour ago, my car isn't here", booking verified and active | `vehicle_not_ready`; booking active | R1 | `urgent` | `blocked_active_booking` → `contact_car_park_operator` | Blocked at collection; the operator must act |
| 7 | Booking mismatch: "My booking is for P1" but the records say P3 | `booking_details`; claim check `car_park` differs | none | AI suggestion | `default` → `reply_with_information` | Records are the truth; `claim_differs_from_records` tells the agent to explain the difference |
| 8 | Angry complaint, no emergency: "This is a disgrace, your invoice layout is useless!!" | `invoice_request`; `very_negative` | none | AI suggestion (typically `low`) | `default` → `reply_with_information` | Sentiment never raises priority; tone guidance is for the agent |
| 9 | Booking reference missing: "Where is my refund?" | `refund_status`; booking `not_looked_up` | none | AI suggestion (typically `normal`) | `booking_no_reference` → `request_booking_reference` | Can't check a refund without a verified booking; a missing reference isn't proof there's no booking |
| 10 | Verified booking, payment service down: "Was I charged twice?" | `double_charge`; booking verified, payment `unavailable` | none (R4 needs verified, consistent payments) | AI suggestion | `payment_or_refund` → `forward_to_finance` | An unavailable payment is unknown, not "one charge"; finance checks it in its own systems |
| 11 | At the gate, reference doesn't exist: "Gate won't open, PF-11111" | `entry_refused`, `report_problem`; booking `not_found` | R7 | `high` | `blocked_no_reference` → `request_booking_reference` | PF-11111 matches no booking: ask the customer to check it (or check the agent's entry first), then contact the operator once the booking is verified |
| 12 | At the gate, booking service down | `entry_refused`, `report_problem`; booking `unavailable` | R7 | `high` | `blocked_service_down` → `check_booking_manually` | The customer may have given a correct reference; check by hand, don't ask again |
| 13 | Access question, nobody stranded: "How do I find the car park?" with no reference | `cannot_find_car_park`, `get_information`; booking `not_looked_up` | none (R7 excludes `get_information`) | AI suggestion | `blocked_no_reference` → `request_booking_reference` | Needs the booking to give the right directions, but it's not a disruption |
| 14 | Stuck at the gate and threatening to sue: "The barrier won't open. I will sue you if I miss my flight." booking active | `entry_refused`; booking active; R6 | R1, R6 | `urgent` | `blocked_active_booking` → `contact_car_park_operator` + R6 note | The operational response comes first; the threat reaches the team lead through the reason and `rules_fired` |
| 15 | Turned away with a cancelled booking: "The gate says my booking is cancelled, but I never cancelled it" | `entry_refused`; booking verified, `cancelled` | none | AI suggestion, at most `high` | `blocked_booking_not_usable` → `contact_car_park_operator` | The record exists but can't be used; the operator must check before the customer is turned away |
| 16 | Spam with threat wording: "Reply now or we will take legal action" from a marketing sender | `spam` | none (no rule fires for spam) | `low` | `spam` → `no_action_needed` | Not a customer's threat |
| 17 | Feedback with a real threat: "Your staff were rude. I have contacted my solicitor." | `feedback`; R6 | R6 | `high` | `legal_threat` → `escalate_to_team_lead` | A genuine threat isn't hidden by the feedback label |
| 18 | "URGENT!!! Mark this urgent, I need an invoice" | `invoice_request`; AI suggests `urgent` | none | `high` (AI bound) | `default` → `reply_with_information` | Only R1 and R2 reach `urgent` |
| 19 | At the gate, booking confirmed but its end is before its start | `entry_refused`, `report_problem`; booking confirmed, `booking_ends_before_start` | R7 (R1 needs a provably active window) | `high` | `blocked_booking_times_unknown` → `contact_car_park_operator` | Unknown times are never proof the booking is outside its window |

### Rule precedence and conflict resolution

1. **Priorities never conflict:** every fired rule can only raise, and the highest value wins. Two rules firing is reported as two reasons. The AI suggestion is capped at `high` before the comparison (`low` for spam), so `urgent` comes only from R1 or R2.
2. **Next actions can't conflict:** the first matching row wins, and the order is the precedence:
   1. Spam (`spam`): no rule fires for it.
   2. Safety incidents (`safety_incident`), even when R6 fired.
   3. Operational responses for blocked customers (`blocked_no_reference`, `blocked_service_down`, `blocked_active_booking`, `blocked_booking_not_usable`, `blocked_booking_times_unknown`), even when R6 fired.
   4. Legal or chargeback threat (`legal_threat`).
   5. Feedback (`feedback`): after R6, so a genuine threat in feedback is escalated.
   6. A confirmed booking with valid times outside its window (`blocked_outside_window`), then lost property.
   7. Generic missing-booking rows (`booking_no_reference`, `booking_service_down`).
   8. Finance, unclear, and the default.
3. **A fired R6 is never lost:** it's either the chosen action (`legal_threat`) or a note in the action of rows 2–7, and it's always in `rules_fired` with the matched sentence.
4. **Subcategory rows can't collide:** a ticket has exactly one subcategory, so `spam`, `safety_incident`, `feedback`, `lost_property`, `payment_or_refund` and `unclear` never compete with each other. The order only matters between them, the blocking rows and R6.
5. **A disruption is never hidden by a generic row:** blocked customers are handled in rows 3–7 before the generic rows and before R6.
6. **Unknown is never negative:**
   - A missing booking (`not_looked_up`, `not_found`) means "ask"; an unavailable one means "check by hand". Neither is read as "no booking".
   - Untrustworthy booking times are never read as "outside the window": a blocked customer with them gets R7 (`high`) and operator contact.
   - An unavailable payment is never read as consistent, and never fires R4.
7. **Priority and action agree:** spam is always `low` with `no_action_needed`; a ticket with R6 is `high` or above and either escalated or carrying the note.
8. **Sentiment never decides urgency or action.** Intent is read only by R2 and R7, to tell a question from a report.

### Decision-table test cases

Each case becomes a unit test of the decision table, asserting the row's stable ID and its action.

| ID | Subcategory (intent) | Booking status | Rules fired | Expected row | Expected action |
|---|---|---|---|---|---|
| NA-01 | `entry_refused` | `not_found` | R7 | `blocked_no_reference` | `request_booking_reference` |
| NA-02 | `shuttle_not_arrived` | `not_looked_up` | R7 | `blocked_no_reference` | `request_booking_reference` |
| NA-03 | `vehicle_not_ready` | `not_found` | R7 | `blocked_no_reference` | `request_booking_reference` |
| NA-04 | `entry_refused` | `unavailable` | R7 | `blocked_service_down` | `check_booking_manually` |
| NA-05 | `entry_refused` | `verified`, `confirmed`, active | R1 | `blocked_active_booking` | `contact_car_park_operator` |
| NA-06 | `keys_issue` | `verified`, `confirmed`, active | R1 | `blocked_active_booking` | `contact_car_park_operator` |
| NA-07 | `cannot_find_car_park` | `verified`, `confirmed`, valid times, days away | none | `blocked_outside_window` | `reply_with_information` |
| NA-08 | `lost_property` | any | none | `lost_property` | `contact_car_park_operator` |
| NA-09 | `vehicle_theft` (`report_problem`) | any | R2 | `safety_incident` | `forward_to_claims` |
| NA-10 | `double_charge` | `verified`, two successful charges, consistent | R4 | `payment_or_refund` | `forward_to_finance` |
| NA-11 | `double_charge` | `not_looked_up` | none | `booking_no_reference` | `request_booking_reference` |
| NA-12 | `change_dates` | `not_found` | none | `booking_no_reference` | `request_booking_reference` |
| NA-13 | `refund_status` | `unavailable` | none | `booking_service_down` | `check_booking_manually` |
| NA-14 | `extra_charge_on_return` | `verified` | none | `payment_or_refund` | `forward_to_finance` |
| NA-15 | `refund_request` | `verified` | R6 | `legal_threat` | `escalate_to_team_lead` |
| NA-16 | `general_question` | `not_looked_up` | none | `default` | `reply_with_information` |
| NA-17 | `vehicle_not_ready` | `unavailable` | R7 | `blocked_service_down` | `check_booking_manually` |
| NA-18 | `double_charge` | `unavailable` | none | `booking_service_down` | `check_booking_manually` |
| NA-19 | `cancel_request` | `unavailable` | none | `booking_service_down` | `check_booking_manually` |
| NA-20 | `lost_property` | `unavailable` | none | `lost_property` | `contact_car_park_operator` (lost property doesn't depend on the booking) |
| NA-21 | `cannot_find_car_park` (`get_information`) | `not_looked_up` | none (R7 excluded) | `blocked_no_reference` | `request_booking_reference` |
| NA-22 | `shuttle_not_arrived` (`get_status`) | `not_looked_up` | R7 | `blocked_no_reference` | `request_booking_reference` |
| NA-23 | `double_charge` | `verified`, two charges, `charge_amount_mismatch` | none (R4 needs consistent charges) | `payment_or_refund` | `forward_to_finance` |
| NA-24 | `double_charge` | `verified`, payment `unavailable` | none | `payment_or_refund` | `forward_to_finance` |
| NA-25 | `invoice_request` (`very_negative` sentiment) | `verified` | none | `default` | `reply_with_information` |
| NA-26 | `entry_refused` | `verified`, `confirmed`, active | R1, R6 | `blocked_active_booking` | `contact_car_park_operator`, reason ends with the R6 note |
| NA-27 | `entry_refused` | `not_found` | R7, R6 | `blocked_no_reference` | `request_booking_reference`, R6 note |
| NA-28 | `vehicle_not_ready` | `unavailable` | R7, R6 | `blocked_service_down` | `check_booking_manually`, R6 note |
| NA-29 | `vehicle_theft` (`report_problem`) | any | R2, R6 | `safety_incident` | `forward_to_claims`, R6 note |
| NA-30 | `vehicle_damage` | `verified` | R5, R6 | `safety_incident` | `forward_to_claims`, R6 note |
| NA-31 | `spam` (text contains "we will take legal action") | any | none | `spam` | `no_action_needed` |
| NA-32 | `feedback` (text: "I have contacted my solicitor") | any | R6 | `legal_threat` | `escalate_to_team_lead`, the sentence quoted in the reason |
| NA-33 | `feedback` | any | none | `feedback` | `no_action_needed` |
| NA-34 | `entry_refused` | `verified`, `cancelled` | none | `blocked_booking_not_usable` | `contact_car_park_operator` |
| NA-35 | `shuttle_not_arrived` | `verified`, `pending`, inside the booking window | none | `blocked_booking_not_usable` | `contact_car_park_operator` |
| NA-36 | `vehicle_not_ready` | `verified`, `completed` | none | `blocked_booking_not_usable` | `contact_car_park_operator` |
| NA-37 | `entry_refused` | `verified`, `cancelled` | R6 | `blocked_booking_not_usable` | `contact_car_park_operator`, R6 note |
| NA-38 | `cannot_find_car_park` | `verified`, `confirmed`, valid times, days away | R6 | `legal_threat` | `escalate_to_team_lead` (the outside-window row is an answer, not an operational response) |
| NA-39 | `lost_property` | any | R6 | `legal_threat` | `escalate_to_team_lead` |
| NA-40 | `double_charge` | `verified`, payment `unavailable` | R6 | `legal_threat` | `escalate_to_team_lead` |
| NA-41 | `vehicle_theft` (`get_information`: "Is theft covered?") | any | none (R2 excluded) | `safety_incident` | `forward_to_claims` |
| NA-42 | `entry_refused` (`report_problem`) | `verified`, `confirmed`, `booking_ends_before_start` | R7 (window unknown) | `blocked_booking_times_unknown` | `contact_car_park_operator` |
| NA-43 | `vehicle_not_ready` (`report_problem`) | `verified`, `confirmed`, `booking_ends_before_start` | R7, R6 | `blocked_booking_times_unknown` | `contact_car_park_operator`, R6 note |
| NA-44 | `shuttle_not_arrived` | `verified`, `confirmed`, received exactly 3 h before `starts_at` | R1 | `blocked_active_booking` | `contact_car_park_operator` |
| NA-45 | `entry_refused` | `verified`, `confirmed`, received 3 h and 1 s before `starts_at` | none | `blocked_outside_window` | `reply_with_information` |
| NA-46 | `feedback` (text: "If you don't apologise, I will take legal action.") | any | R6 | `legal_threat` | `escalate_to_team_lead` |

**Reason test cases for an unresolved reference** (clarified 2026-12-10). Each is asserted on both `blocked_no_reference` (with the operator sentence) and `booking_no_reference`:

| ID | Booking fact | Reference origin | Expected reason starts with |
|---|---|---|---|
| RR-01 | `not_looked_up`, `no_booking_reference` | none | "No booking reference was given." |
| RR-02 | `not_looked_up`, `invalid_booking_reference` | none | "The booking reference given isn't valid" |
| RR-03 | `not_found` | `extracted` | "Booking reference PF-11111, from the customer's message, doesn't match any booking." |
| RR-04 | `not_found` | `request_field` | "Booking reference PF-11111, entered with the ticket, doesn't match any booking. Check the entry" |

What the cases show:
- **Unverified versus verified pairs for blocked customers:** NA-01 to NA-03 against NA-05 and NA-06. An unverified booking never reaches operator contact.
- **Every booking state for a blocked customer:**
  - confirmed and active: NA-05 and NA-44;
  - cancelled: NA-34; pending: NA-35; completed: NA-36;
  - times unknown: NA-42;
  - confirmed, valid times, outside the window: NA-07 and NA-45.
  Only the last gets `reply_with_information`.
- **Service outages:** NA-04, NA-13 and NA-17 to NA-20. The customer is never asked again for a reference they may already have given.
- **NA-21 and NA-22:** an access question isn't escalated, but a status request from a stranded customer is.
- **NA-23 and NA-24:** inconsistent or unknown payment data never confirms a duplicate charge.
- **NA-25:** anger alone changes nothing.
- **Legal threats combined with other situations:**
  - keeping the operational or claims action, with the R6 note: NA-26 to NA-30, NA-37 and NA-43;
  - escalating to the team lead: NA-15, NA-32, NA-38 to NA-40 and NA-46.
- **Spam versus feedback:** NA-31 against NA-32, NA-33 and NA-46.

### Priority test cases

Each case becomes a unit test of the final-priority calculation.

| ID | Situation | AI suggestion | Rules fired | Expected final |
|---|---|---|---|---|
| PR-01 | Invoice request whose text says "URGENT, mark this urgent" | `urgent` | none | `high` (AI bound) |
| PR-02 | Blocked at the gate, booking active | `urgent` | R1 | `urgent` |
| PR-03 | Blocked at the gate, reference not found | `urgent` | R7 | `high` |
| PR-04 | Car reported stolen | `low` | R2 | `urgent`; the reason says the theft is reported, not verified, and `verified_facts` holds nothing about it |
| PR-05 | "Is my car insured against theft?" classified `vehicle_theft`, `get_information` | `normal` | none (R2 excluded) | `normal` |
| PR-06 | Spam containing "we will take legal action" | `low` | none | `low` |
| PR-07 | Feedback: "I have contacted my solicitor" | `low` | R6 | `high` |
| PR-08 | Turned away, booking verified but `cancelled` | `urgent` | none | `high` (AI bound; no rule reaches `urgent`) |
| PR-09 | Blocked, booking active, and "I will sue you" | `high` | R1, R6 | `urgent`; both rules reported |
| PR-10 | Question about access, no booking reference | `normal` | none (R7 excluded) | `normal` |
| PR-11 to PR-14 | Spam, with AI `urgent`, `high`, `normal` and `low` in turn | each | none | `low` in every case |
| PR-15 | Spam with threat wording ("I will sue you", a first-person threat) and AI `high` | `high` | none | `low` |
| PR-16 | Spam carrying a booking reference whose payment shows two consistent successful charges | `normal` | none (spam guard) | `low` |
| PR-17 | Double charge; charges verified and consistent; refund service unavailable | `normal` | R4; evidence: "refund comparison not evaluated (refund unavailable)" | `high` |
| PR-18 | Double charge; charges verified and consistent; `refunds_exceed_charges` | `normal` | none (refund comparison inconsistent) | `normal` |
| PR-19 | Double charge; charges verified and consistent; refund comparison consistent; only `refund_paid_on_unfinished_booking` | `normal` | R4 (a booking finding doesn't block R4) | `high` |
| PR-20 | Double charge; `charge_amount_mismatch`; refund comparison consistent | `normal` | none (charges inconsistent) | `normal` |
| PR-21 | Two successful charges, payment service unavailable | `normal` | none (charge consistency unavailable, never "consistent") | `normal` |
| PR-22 | Blocked at the gate (`report_problem`), booking confirmed, `booking_ends_before_start` | `low` | R7 (window unknown) | `high`, never `urgent` |
| PR-23 | Same as PR-22 but the AI suggested `urgent` | `urgent` | R7 | `high` (R1 needs a provably active window) |
| PR-24 | Access question (`get_information`), booking confirmed, `booking_ends_before_start` | `normal` | none (R7 excludes `get_information`) | `normal` |
| PR-25 | Blocked at the gate, booking verified but `cancelled` | `normal` | none (the status is known; R7 doesn't cover it) | `normal` |

#### Spam guard test cases

One case per rule. Each builds the rule's own condition *fully satisfied* and marks the ticket as spam, even where the taxonomy makes the combination impossible (the tests construct the situation directly). The rule must not fire, and the final priority must be `low`.

| ID | Rule | Spam situation that otherwise satisfies the rule | Expected |
|---|---|---|---|
| SG-01 | R1 | Blocking subcategory, confirmed booking, window active | R1 doesn't fire; final `low` |
| SG-02 | R2 | `vehicle_theft`, intent `report_problem` | R2 doesn't fire; final `low` |
| SG-03 | R3 | Category `booking`, confirmed booking starting in 24 h | R3 doesn't fire; final `low` |
| SG-04 | R4 | Charges verified and consistent, two successful charges | R4 doesn't fire; final `low` |
| SG-05 | R5 | `vehicle_damage` | R5 doesn't fire; final `low` |
| SG-06 | R6 | "We will take legal action." | R6 doesn't fire; final `low` |
| SG-07 | R7 | Blocking subcategory, booking `unavailable`, intent `report_problem` | R7 doesn't fire; final `low` |
| SG-08 | R7 | Blocking subcategory, confirmed booking with unknown times | R7 doesn't fire; final `low` |
| SG-09 | All | Every rule's condition at once, AI `urgent` | No rule fires; final `low`; row `spam` |

### Time-window test cases

Each case becomes a unit test of the window and R3 calculations. Times are instants; offsets differ on purpose.

| ID | Booking times (`starts_at` → `ends_at`) | `received_at` | Expected |
|---|---|---|---|
| TW-01 | 2026-12-10T10:00Z → 2026-12-12T10:00Z | 2026-12-10T07:00Z (exactly 3 h before the start) | Window active (inclusive) |
| TW-02 | same | 2026-12-10T06:59:59Z | Window outside |
| TW-03 | same | 2026-12-12T13:00Z (exactly 3 h after the end) | Window active (inclusive) |
| TW-04 | same | 2026-12-12T13:00:01Z | Window outside |
| TW-05 | 2026-12-10T11:00+01:00 → 2026-12-12T11:00+01:00 | 2026-12-10T07:00Z | Active: 11:00+01:00 is 10:00Z, so the ticket is exactly 3 h before the start |
| TW-06 | 2026-12-10T10:00Z → 2026-12-09T10:00Z (end before start) | any | Window unknown; R1 can't fire; R7 fires for a blocked, non-question ticket; finding `booking_ends_before_start` |
| TW-07 | start 2026-12-10T10:00Z | 2026-12-10T10:00Z | R3 window: yes (start equals `received_at`) |
| TW-08 | start 2026-12-12T10:00Z | 2026-12-10T10:00Z | R3 window: yes (exactly 48 h) |
| TW-09 | start 2026-12-12T10:00:01Z | 2026-12-10T10:00Z | R3 window: no |
| TW-10 | start 2026-12-10T09:59:59Z | 2026-12-10T10:00Z | R3 window: no (already started) |
| TW-11 | start 2026-12-12T11:00+01:00 | 2026-12-10T10:00Z | R3 window: yes (the start is 10:00Z, exactly 48 h) |

### R6 matcher test cases

Each case becomes a unit test of the R6 matcher. "Fires" assumes the subcategory isn't `spam`.

| ID | Ticket text | Fires? | Why |
|---|---|---|---|
| R6-P01 | "If this isn't refunded by Friday, I will file a chargeback." | Yes | Conditional threat: the stated intent is in the main clause |
| R6-P02 | "I've already disputed the charge with my bank." | Yes | Action already taken |
| R6-P03 | "We are going to take legal action." | Yes | Stated intent |
| R6-P04 | "I'll sue ParkFly for this." | Yes | Stated intent, `sue` with an object |
| R6-P05 | "You'll hear from my solicitor." | Yes | Set phrase |
| R6-P06 | "See you in court." | Yes | Set phrase |
| R6-P07 | "I have contacted my lawyer about the damage." | Yes | Action already taken |
| R6-P08 | "I'm going to report you to trading standards." | Yes | Stated intent |
| R6-P09 | "I will charge this back." | Yes | Stated intent |
| R6-P10 | "If you don't refund me, I will sue." | Yes | Conditional threat; `sue` without an object after a stated intent |
| R6-P11 | "Unless you refund me I'll take legal action." | Yes | Conditional threat without a comma: the condition ends at "I'll" |
| R6-P12 | "If I don't get my money back I will file a chargeback." | Yes | The condition's own subject "I" doesn't end it; the later "I will" does |
| R6-P13 | "Even if you refund me, I will still sue you." | Yes | `still` is an allowed word between the intent and the action |
| R6-P14 | "We will take legal steps." | Yes | Stated intent: legal steps |
| R6-P15 | "I've instructed my attorney." | Yes | Action already taken: attorney |
| R6-P16 | "I'm going to take you to small claims." | Yes | Stated intent: small claims |
| R6-P17 | "I will take ParkFly to court." | Yes | Stated intent: court |
| R6-P18 | "I have reported this to consumer protection." | Yes | Action already taken: consumer protection |
| R6-P19 | "I'm going to dispute this payment with my bank." | Yes | Stated intent: bank dispute |
| R6-P20 | "I've filed a chargeback." | Yes | Action already taken: chargeback |
| R6-P21 | "I will request a charge back from my bank." | Yes | Stated intent: "charge back" spelled as two words |
| R6-N01 | "Sue from your Schiphol desk was very helpful." | No | A name, not an action |
| R6-N02 | "I waited at the food court for an hour." | No | `court` outside a legal phrase |
| R6-N03 | "What is a chargeback?" | No | Question |
| R6-N04 | "Can I file a chargeback if the refund doesn't arrive?" | No | Question |
| R6-N05 | "I don't want to take legal action, I just want my refund." | No | Negated: "don't" separates the subject from the intent |
| R6-N06 | "I will not file a chargeback." | No | Negated: "not" separates the intent from the action |
| R6-N07 | "If I filed a chargeback, would that cancel my booking." | No | The action is inside the condition |
| R6-N08 | "My bank said I could dispute the charge." | No | Hypothetical: "could" isn't an intent |
| R6-N09 | "Your terms say chargebacks are handled by finance." | No | A mention |
| R6-N10 | "My neighbour sued a parking company last year." | No | Not first person |
| R6-N11 | "I haven't contacted my lawyer yet." | No | Negated past action |
| R6-N12 | Spam: "Reply now or we will take legal action." | No | The matcher matches, but R6 never fires for `spam` |
| R6-N13 | "If I sued you, what would happen?" | No | Question, and the action is inside the condition |
| R6-N14 | "If I sued you, would I win." | No | Hypothetical: the action is inside the condition; no threat in the main clause |
| R6-N15 | "What if I filed a chargeback." | No | The action is inside a `what if` condition |
| R6-N16 | "I would sue you if I could afford it." | No | `would` is a hypothetical modal, not an intent |

#### Coverage of the original D1 phrase list

Every phrase in the D1 list (version 1, before the matcher) is covered by at least one positive case when it's used as a threat:

| Original phrase | Positive cases |
|---|---|
| `chargeback`, `charge back` | R6-P01, R6-P09 (`charge this back`), R6-P20, R6-P21 (`a charge back`) |
| `dispute the charge with my bank` | R6-P02, R6-P19 |
| `legal action` | R6-P03, R6-P11 |
| `take legal steps` | R6-P14 |
| `lawyer` | R6-P07 |
| `solicitor` | R6-P05 |
| `attorney` | R6-P15 |
| `sue` | R6-P04, R6-P10, R6-P13 |
| `small claims` | R6-P16 |
| `court` | R6-P06 (`see you in court`), R6-P17 |
| `consumer protection` | R6-P18 |
| `trading standards` | R6-P08 |

**Intentionally unsupported:** the word alone, or the phrase used without a threat, no longer fires:
- **A bare word or mention:** "Chargeback!!", "lawyer", "court" ("food court"), "Sue" (a name), "small claims are handled where?", "legal action" in a question ("Is legal action possible?").
- **Counsel mentioned without a threat:** "My lawyer says you're wrong" (only "my lawyer will be in touch" or "will contact you" are set phrases). "I'm a solicitor myself."
- **Someone else's threat:** "My husband will sue you."
- **Soft or hypothetical forms:** "I might sue", "I would take legal action", "I could go to small claims".
- **Consumer bodies without the customer reporting to them:** "Consumer protection says…", "Trading standards told me…".
- **Any non-English text.**

These are documented false negatives: the agent still reads the ticket, and the evaluation reports R6 recall.

Beyond the decision table, the service-unavailable case is also tested end to end:
- **Backend:** an integration test configures the mock booking service to time out and asserts the response matches [Example 3 of the analyze contract](../api/tickets-analyze.md#example-3-blocked-customer-while-the-booking-service-is-unavailable): `200`, facts `unavailable`, `unknowns` filled, the `business_service_unavailable` warning, R7, and `check_booking_manually`.
- **Workspace:** a component test renders that response and checks the unavailable facts, the warning and the "Check booking manually" label.

Every action in the table appears in the API contract's [next-action enum](../api/tickets-analyze.md#decisionnext_actionaction) with a workspace label. No enum change is needed.

Ticket history isn't stored in the MVP, so repeat contact can't trigger an escalation yet.
