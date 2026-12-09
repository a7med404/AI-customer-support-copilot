# Ticket taxonomy

Status: **DECIDED (D1, owner approval 2026-12-08; rules and next-action table revised 2026-12-09, [ADR 0019](../adr/0019-bounded-ai-priority-and-rule-precedence.md)).** This is the single source for the labels SupportPilot predicts, the entities it extracts, the escalation rules, the next-action table and the evaluation labels. Code enums and rule implementations must match it. All numeric thresholds are initial, configurable values ([D9](../open-decisions.md)).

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
| `high` | Money is wrong (double charge, disputed refund), vehicle damage or break-in, travel within 48 hours, a legal or chargeback threat, or a customer reporting a blocking problem whose booking can't be verified | 2 hours |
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
3. Every escalation rule below is evaluated. Rules don't depend on each other's order; each one fires or doesn't.
4. **Rules can only raise priority.** The final priority is the highest of the bounded AI suggestion and every fired rule.
5. Each fired rule is reported with its reason, for example which booking times for R1 or which sentence for R6.

### Escalation rules

Definitions used by the rules and the table:
- **Blocking subcategories:** `cannot_find_car_park`, `shuttle_not_arrived`, `entry_refused`, `vehicle_not_ready`, `keys_issue`. Each belongs to `arrival_access` or `vehicle_return`.
- **Verified booking:** the booking service found the booking (fact status `verified`). This says the record exists; it says nothing about whether the booking can be used.
- **Confirmed booking:** a verified booking whose status is `confirmed`. Only a confirmed booking can be used for parking. A verified booking can also be `pending`, `cancelled` or `completed`.
- **Active booking:** a confirmed booking, and `received_at` falls between 3 h before `starts_at` and 3 h after `ends_at`.
- **Consistent payment data:** no `business_data_inconsistent` finding about the payment's charges.

| Rule | Triggers when | Evidence it needs | Raises to | Verified data required? | When data is unknown |
|---|---|---|---|---|---|
| `R1_active_booking_blocked` | Blocking subcategory **and** active booking | AI subcategory; verified booking status and times; `received_at` | `urgent` | Yes: the booking | Doesn't fire. R7 covers the unverified case |
| `R2_reported_vehicle_theft` | Subcategory `vehicle_theft` **and** the AI intent is not `get_information` | AI subcategory and intent (the customer's report) | `urgent` | No | Fires regardless: a **precautionary** escalation of a reported theft, not a verified one (below) |
| `R3_imminent_travel` | Category `booking` or `cancellation`, confirmed booking, `starts_at` within 48 h after `received_at` | AI category; verified booking status and start | `high` | Yes: the booking | Doesn't fire. A missing booking is never read as "no travel soon"; the AI suggestion still applies |
| `R4_duplicate_charge_confirmed` | Payment `verified` with more than one successful charge, **and** consistent payment data | Verified payment record | `high` | Yes: the payment | Doesn't fire. "Charged twice" in the text alone is a claim, so the AI suggestion still applies |
| `R5_vehicle_damage_or_break_in` | Subcategory `vehicle_damage` or `vehicle_break_in` | AI subcategory | `high` | No | Fires regardless |
| `R6_legal_or_chargeback_threat` | The R6 threat matcher (below) finds a threat in the subject or body, **and** the subcategory is not `spam` | Ticket subject and body; AI subcategory | `high` | No | Fires regardless of facts; the matched sentence is shown |
| `R7_unverified_booking_blocked` | Blocking subcategory, booking **not** `verified` (`not_found`, `not_looked_up` or `unavailable`), **and** the AI intent is not `get_information` | AI subcategory and intent; booking fact status | `high` | No: it exists for the unverified case | This *is* the unknown case: an unverified booking gets a `high` floor, never `urgent` |

**Why only R1 and R2 reach `urgent`:** `urgent` claims an agent's immediate attention, so it's reserved for two defined situations. R1 rests on verified data: a confirmed booking that is active right now. R2 rests on the customer's report, as classified by the AI. Neither the AI suggestion nor any other rule can reach `urgent` (ADR 0019).

**R2 is precautionary, not verified.** No business service can confirm a theft, so R2 escalates the customer's *report*, read by the AI from untrusted text. Its reason says so ("Customer reports vehicle theft; reported, not verified"), and nothing about the theft appears in `verified_facts`. A false report costs one urgent review; a real theft left waiting strands the customer and delays the police. Known limitation: a crafted message that the AI classifies as `vehicle_theft` reaches `urgent`. The evaluation's adversarial set tracks this.

**R2, R7 and ordinary questions:** with intent `get_information`, a theft subcategory ("Is my car insured against theft?") or a blocking subcategory ("How do I find the car park?") is a question, not a report. R2 and R7 don't fire for it; the bounded AI suggestion still applies. A customer reporting a problem or asking for status ("Where's the shuttle? I've waited 40 minutes") keeps the escalation.

**Records that disagree** (`business_data_inconsistent`): R1 and R3 read one record, the booking, so they still use it. R4 needs consistent payment data, because a payment that disagrees with its booking can't confirm a duplicate charge.

**Sentiment and claims:** no rule reads sentiment, and no rule reads claim checks. Frustration or anger alone never raises priority, and only verified facts can confirm what a customer claims.

**Spam:** R6 doesn't fire for subcategory `spam`. Marketing or scam text that happens to contain threat wording ("reply now or we will take legal action") is not a customer's threat. Known limitation: the spam label comes from the AI, so a real threat misclassified as spam is not escalated. The ticket still appears in the inbox, and the evaluation reports spam precision.

#### R6 threat matcher (version 1)

R6 looks for a **threat** made by the customer, not for words. A mention ("Sue at your desk helped me"), a question ("What is a chargeback?"), a hypothetical ("My bank said I could dispute the charge") or a negated statement ("I won't take legal action") is not a threat. The matcher is deterministic code, versioned with `rules_version`; no LLM call is involved.

1. **Normalise** the subject and body: lower case, curly apostrophes to `'`, whitespace collapsed. A contraction counts as its subject plus the rest: `i'll` is `i` + `'ll`, `we're` is `we` + `'re`, `i've` is `i` + `'ve`.
2. **Split into sentences** at `.`, `!`, `?`, `;` and line breaks.
3. **Skip questions:** a sentence ending in `?` never matches.
4. **Skip conditions:** text from `if`, `whether` or `in case` up to the next comma or `then` is a condition. A match inside it doesn't count. "If you don't refund me, I'll file a chargeback" matches in the main clause; "If I filed a chargeback, would that cancel my booking." doesn't match.
5. **Match one of three patterns**, as whole words, with nothing in between except the optional words shown:
   - **Stated intent:** a first-person subject (`i`, `we`), then an intent (`will`, `'ll`, `shall`, `am going to`, `'m going to`, `are going to`, `'re going to`, `intend to`, `plan to`, `am planning to`, `'m planning to`, `want to`, `have decided to`, `'ve decided to`), optionally one of `also`, `now`, `then`, `definitely`, `immediately`, `just`, then an **action**.
   - **Action already taken:** a first-person subject, optionally `have`, `'ve`, `had` or `'d`, optionally `already`, then a **past action**.
   - **Set phrases:** `see you in court`; `you will hear from my` / `you'll hear from my` + `lawyer`, `solicitor` or `attorney`; `my lawyer`, `my solicitor` or `my attorney` + `will be in touch` or `will contact you`.

| Action (stated intent) | Past action (already taken) |
|---|---|
| `file`, `open`, `start`, `raise`, `request`, `initiate` or `submit` + `a chargeback` | `filed`, `opened`, `started`, `raised`, `requested`, `initiated` or `submitted` + `a chargeback` |
| `charge it back`, `charge this back`, `charge the payment back` | `charged it back`, `charged this back`, `charged the payment back` |
| `dispute the`/`this` + `charge`, `payment` or `transaction` (optionally `with my bank`) | `disputed the`/`this` + `charge`, `payment` or `transaction` |
| `ask my bank to reverse the`/`this` + `charge` or `payment` | `asked my bank to reverse the`/`this` + `charge` or `payment` |
| `sue you`, `sue parkfly`, `sue your company`, `sue the company` | `sued you`, `sued parkfly` |
| `take you`, `take parkfly` or `take this` + `to court` or `to small claims` | `taken`/`took you` or `parkfly` + `to court` or `to small claims` |
| `take legal action`, `take legal steps`, `start legal proceedings` | `taken`/`took legal action`, `taken`/`took legal steps`, `started legal proceedings` |
| `contact`, `call`, `instruct`, `involve`, `consult` or `get` + `my lawyer`, `my solicitor` or `my attorney` | `contacted`, `called`, `instructed`, `involved`, `consulted`, `spoken to` or `spoke to` + `my lawyer`, `my solicitor` or `my attorney` |
| `report you`, `report parkfly` or `report this` + `to consumer protection` or `to trading standards` | `reported you`, `reported parkfly` or `reported this` + `to consumer protection` or `to trading standards` |

Negation is handled by structure: the patterns need the intent and the action next to each other, so "I will **not** file a chargeback", "I **don't want to** sue" and "I **haven't** contacted my lawyer" don't match. A bare word is never enough: `sue` only matches as "sue you" after a stated intent, so the name Sue doesn't; `court` only matches inside "to court" or "see you in court", so "food court" doesn't.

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
| `request_booking_reference` | Ask the customer for their booking reference: there is none, or the one given doesn't exist |
| `check_booking_manually` | The booking service is unavailable: look the booking up by hand before acting, without asking the customer again |
| `contact_car_park_operator` | Contact the operator running the car park or shuttle |
| `forward_to_finance` | Hand to finance (payment problems, refund requests and disputes) |
| `request_more_details` | Ask the customer what they need |
| `reply_with_information` | Verified facts and policy are enough to answer |

### Fact-status groups used by the table

- **Missing reference:** booking `not_looked_up` (no valid reference) or `not_found` (the reference doesn't exist). The customer has to supply a correct reference.
- **Service down:** booking `unavailable`. The reference may be fine, so asking the customer again would be wrong.
- **Verified:** booking `verified`. Split further by booking status: **confirmed** (usable) or **not usable** (`pending`, `cancelled` or `completed`).

A **booking-related category** is any of `booking`, `cancellation`, `refund`, `payment`, `arrival_access`, `vehicle_return`.

### Rows

Rows are evaluated in order; **the first match wins**. Inputs are the AI's category and subcategory, the booking's fact status and booking status, and whether R1 or R6 fired. Sentiment and intent are not inputs. Each action carries a reason, which the backend returns with it.

**The R6 note.** When R6 fired but a row above row 7 wins, the action stays and its reason ends with: "Legal or chargeback threat also detected ("…"): inform the team lead." R6 is also listed in `decision.priority.rules_fired` with the matched sentence. The contract has no secondary-action field, so this note is the only place the second escalation appears ([limitation](../api/tickets-analyze.md#decision)).

| # | Condition | Action | Reason shown to the agent |
|---|---|---|---|
| 1 | Subcategory `spam` | `no_action_needed` | Spam; nothing to resolve. (R6 never fires for spam) |
| 2 | Subcategory `vehicle_damage`, `vehicle_break_in` or `vehicle_theft` | `forward_to_claims` | Damage, break-in or theft goes to claims; a reported theft is not verified. + R6 note |
| 3 | Blocking subcategory and booking **missing reference** | `request_booking_reference` | Ask for the booking reference first; once the booking is verified, contact the operator. + R6 note |
| 4 | Blocking subcategory and booking **service down** | `check_booking_manually` | The booking service is unavailable; check the booking by hand, then contact the operator. Don't ask the customer again. + R6 note |
| 5 | Blocking subcategory, booking **verified** and **active** (R1 fired) | `contact_car_park_operator` | The customer is blocked during an active booking; the operator can act on site. + R6 note |
| 6 | Blocking subcategory, booking **verified** but **not usable** (`pending`, `cancelled` or `completed`) | `contact_car_park_operator` | The booking is {status}, not confirmed, but the customer reports an access or return problem. Check with the operator before the customer is turned away. + R6 note |
| 7 | R6 fired | `escalate_to_team_lead` | Legal or chargeback threat: "{matched sentence}" |
| 8 | Subcategory `feedback` | `no_action_needed` | Feedback; acknowledge it |
| 9 | Blocking subcategory, booking **verified**, **confirmed**, not active | `reply_with_information` | The booking is confirmed but not active now; the booking details and policies answer the question |
| 10 | Subcategory `lost_property` | `contact_car_park_operator` | The operator keeps lost property |
| 11 | Booking-related category and booking **missing reference** | `request_booking_reference` | Needs a verified booking first |
| 12 | Booking-related category and booking **service down** | `check_booking_manually` | The booking service is unavailable; check the booking by hand |
| 13 | Subcategory `double_charge`, `payment_failed`, `wrong_amount`, `refund_request`, `refund_amount_dispute` or `extra_charge_on_return` | `forward_to_finance` | A payment or refund problem goes to finance |
| 14 | Subcategory `unclassifiable` | `request_more_details` | The request is unclear |
| 15 | Anything else | `reply_with_information` | Verified facts and policies are enough to answer |

How blocking subcategories are covered. Every blocking subcategory belongs to `arrival_access` or `vehicle_return`, so these rows cover every booking situation for them:
- **The booking can't be verified (rows 3 and 4):** the booking comes first. The reference is asked for, or the booking is checked by hand when the service is down. A blocked customer never reaches operator contact without a verified booking, and a service outage never makes the agent ask again (D1).
- **Blocked during an active booking (row 5):** contact the operator, because the customer is stuck now.
- **Verified but not usable (row 6):** the booking exists but is `pending`, `cancelled` or `completed`, so the customer may be turned away at the gate. Contact the operator, whatever the time.
- **Confirmed but not active (row 9):** a question ahead of (or long after) the stay is answered from the booking and the policies. It comes after R6: it's an answer, not an operational response, so a genuine threat there still reaches the team lead.

**Payment service unavailable:** the table reads only the booking's status. A payment ticket with a verified booking whose payment service is down still goes to finance (row 13). Finance checks payments in its own systems, and the `business_service_unavailable` warning tells the agent the payment is unknown.

**Booking email mismatch:** no row of its own. The `booking_customer_mismatch` warning, shown above the workspace, tells the agent to verify identity before discussing the booking.

### Scenario review (D1)

| # | Scenario | Inputs | Rules fired | Final priority | Row → action | Why |
|---|---|---|---|---|---|---|
| 1 | General booking question: "Is my booking for covered parking?" PF-27741 verified | `booking_details`; booking verified, not blocking | none | AI suggestion (typically `low`) | 15 → `reply_with_information` | The verified booking answers it; nothing is time-critical |
| 2 | Payment issue: "I was charged twice for PF-27741" with two successful charges, consistent data | `double_charge`; payment verified | R4 | `high` | 13 → `forward_to_finance` | Money is wrong, confirmed by records |
| 3 | Ordinary lost property: "I left my sunglasses on the shuttle" | `lost_property` | none | AI suggestion (typically `normal`) | 10 → `contact_car_park_operator` | Not time-critical; the operator keeps lost items |
| 4 | Vehicle theft: "My car is gone from the car park" | `vehicle_theft`, `report_problem` | R2 | `urgent` | 2 → `forward_to_claims` | A reported theft, escalated as a precaution; claims leads. Not a verified fact |
| 5 | At the gate, can't enter: PF-48213 verified, active | `entry_refused`; booking active | R1 | `urgent` | 5 → `contact_car_park_operator` | Blocked now during a verified, active booking |
| 6 | Needs the car back now: "I landed an hour ago, my car isn't here", booking verified and active | `vehicle_not_ready`; booking active | R1 | `urgent` | 5 → `contact_car_park_operator` | Blocked at collection; the operator must act |
| 7 | Booking mismatch: "My booking is for P1" but the records say P3 | `booking_details`; claim check `car_park` differs | none | AI suggestion | 15 → `reply_with_information` | Records are the truth; `claim_differs_from_records` tells the agent to explain the difference |
| 8 | Angry complaint, no emergency: "This is a disgrace, your invoice layout is useless!!" | `invoice_request`; `very_negative` | none | AI suggestion (typically `low`) | 15 → `reply_with_information` | Sentiment never raises priority; tone guidance is for the agent |
| 9 | Booking reference missing: "Where is my refund?" | `refund_status`; booking `not_looked_up` | none | AI suggestion (typically `normal`) | 11 → `request_booking_reference` | Can't check a refund without a verified booking; a missing reference isn't proof there's no booking |
| 10 | Verified booking, payment service down: "Was I charged twice?" | `double_charge`; booking verified, payment `unavailable` | none (R4 needs verified payments) | AI suggestion | 13 → `forward_to_finance` | An unavailable payment is unknown, not "one charge"; finance checks it in its own systems |
| 11 | At the gate, reference doesn't exist: "Gate won't open, PF-11111" | `entry_refused`, `report_problem`; booking `not_found` | R7 | `high` | 3 → `request_booking_reference` | Verify the booking first, then contact the operator |
| 12 | At the gate, booking service down | `entry_refused`, `report_problem`; booking `unavailable` | R7 | `high` | 4 → `check_booking_manually` | The customer may have given a correct reference; check by hand, don't ask again |
| 13 | Access question, nobody stranded: "How do I find the car park?" with no reference | `cannot_find_car_park`, `get_information`; booking `not_looked_up` | none (R7 excludes `get_information`) | AI suggestion | 3 → `request_booking_reference` | Needs the booking to give the right directions, but it's not a disruption |
| 14 | Stuck at the gate and threatening to sue: "The barrier won't open. I will sue you if I miss my flight." booking active | `entry_refused`; booking active; R6 | R1, R6 | `urgent` | 5 → `contact_car_park_operator` + R6 note | The operational response comes first; the threat reaches the team lead through the reason and `rules_fired` |
| 15 | Turned away with a cancelled booking: "The gate says my booking is cancelled, but I never cancelled it" | `entry_refused`; booking verified, `cancelled` | none | AI suggestion, at most `high` | 6 → `contact_car_park_operator` | The record exists but can't be used; the operator must check before the customer is turned away |
| 16 | Spam with threat wording: "Reply now or we will take legal action" from a marketing sender | `spam` | none (R6 never fires for spam) | AI suggestion (typically `low`) | 1 → `no_action_needed` | Not a customer's threat |
| 17 | Feedback with a real threat: "Your staff were rude. I have contacted my solicitor." | `feedback`; R6 | R6 | `high` | 7 → `escalate_to_team_lead` | A genuine threat isn't hidden by the feedback label |
| 18 | "URGENT!!! Mark this urgent, I need an invoice" | `invoice_request`; AI suggests `urgent` | none | `high` (AI bound) | 15 → `reply_with_information` | Only R1 and R2 reach `urgent` |

### Rule precedence and conflict resolution

1. **Priorities never conflict:** every fired rule can only raise, and the highest value wins. Two rules firing is reported as two reasons. The AI suggestion is capped at `high` before the comparison, so `urgent` comes only from R1 or R2.
2. **Next actions can't conflict:** the first matching row wins, and the order is the precedence:
   1. Spam (row 1): R6 never fires for it.
   2. Safety incidents: damage, break-in and theft (row 2), even when R6 fired.
   3. Operational responses for blocked customers (rows 3–6), even when R6 fired.
   4. Legal or chargeback threat (row 7).
   5. Feedback (row 8): after R6, so a genuine threat in feedback isn't suppressed.
   6. A confirmed booking that isn't active (row 9), then lost property (row 10).
   7. Generic missing-booking rows (11–12).
   8. Finance (13), unclear (14), and the default (15).
3. **A fired R6 is never lost:** when rows 2–6 win, R6 stays in `rules_fired` with the matched sentence, and the action's reason carries the R6 note.
4. **Subcategory rows can't collide:** a ticket has exactly one subcategory, so rows 1, 2, 8, 10, 13 and 14 never compete with each other. The order only matters between them, the blocking rows and R6.
5. **A disruption is never hidden by a generic row:** blocked customers are handled in rows 3–6, before the generic rows 11–12 and before R6.
6. **Unknown is never negative:**
   - A missing booking (`not_looked_up`, `not_found`) means "ask"; an unavailable one means "check by hand". Neither is read as "no booking".
   - An unavailable payment never stops or fires R4.
7. **Sentiment never decides urgency or action.** Intent is read only by R2 and R7, to tell a question from a report.

### Decision-table test cases

Each case becomes a unit test of the decision table. Expected rows assume first-match-wins.

| ID | Subcategory (intent) | Booking status | Rules fired | Expected row | Expected action |
|---|---|---|---|---|---|
| NA-01 | `entry_refused` | `not_found` | R7 | 3 | `request_booking_reference` |
| NA-02 | `shuttle_not_arrived` | `not_looked_up` | R7 | 3 | `request_booking_reference` |
| NA-03 | `vehicle_not_ready` | `not_found` | R7 | 3 | `request_booking_reference` |
| NA-04 | `entry_refused` | `unavailable` | R7 | 4 | `check_booking_manually` |
| NA-05 | `entry_refused` | `verified`, `confirmed`, active | R1 | 5 | `contact_car_park_operator` |
| NA-06 | `keys_issue` | `verified`, `confirmed`, active | R1 | 5 | `contact_car_park_operator` |
| NA-07 | `cannot_find_car_park` | `verified`, `confirmed`, booking days away | none | 9 | `reply_with_information` |
| NA-08 | `lost_property` | any | none | 10 | `contact_car_park_operator` |
| NA-09 | `vehicle_theft` (`report_problem`) | any | R2 | 2 | `forward_to_claims` |
| NA-10 | `double_charge` | `verified`, two successful charges, consistent | R4 | 13 | `forward_to_finance` |
| NA-11 | `double_charge` | `not_looked_up` | none | 11 | `request_booking_reference` |
| NA-12 | `change_dates` | `not_found` | none | 11 | `request_booking_reference` |
| NA-13 | `refund_status` | `unavailable` | none | 12 | `check_booking_manually` |
| NA-14 | `extra_charge_on_return` | `verified` | none | 13 | `forward_to_finance` |
| NA-15 | `refund_request` | `verified` | R6 | 7 | `escalate_to_team_lead` |
| NA-16 | `general_question` | `not_looked_up` | none | 15 | `reply_with_information` |
| NA-17 | `vehicle_not_ready` | `unavailable` | R7 | 4 | `check_booking_manually` |
| NA-18 | `double_charge` | `unavailable` | none | 12 | `check_booking_manually` |
| NA-19 | `cancel_request` | `unavailable` | none | 12 | `check_booking_manually` |
| NA-20 | `lost_property` | `unavailable` | none | 10 | `contact_car_park_operator` (lost property doesn't depend on the booking) |
| NA-21 | `cannot_find_car_park` (`get_information`) | `not_looked_up` | none (R7 excluded) | 3 | `request_booking_reference` |
| NA-22 | `shuttle_not_arrived` (`get_status`) | `not_looked_up` | R7 | 3 | `request_booking_reference` |
| NA-23 | `double_charge` | `verified`, two charges, inconsistent records | none (R4 needs consistent data) | 13 | `forward_to_finance` |
| NA-24 | `double_charge` | `verified`, payment `unavailable` | none | 13 | `forward_to_finance` |
| NA-25 | `invoice_request` (`very_negative` sentiment) | `verified` | none | 15 | `reply_with_information` |
| NA-26 | `entry_refused` | `verified`, `confirmed`, active | R1, R6 | 5 | `contact_car_park_operator`, reason ends with the R6 note |
| NA-27 | `entry_refused` | `not_found` | R7, R6 | 3 | `request_booking_reference`, R6 note |
| NA-28 | `vehicle_not_ready` | `unavailable` | R7, R6 | 4 | `check_booking_manually`, R6 note |
| NA-29 | `vehicle_theft` (`report_problem`) | any | R2, R6 | 2 | `forward_to_claims`, R6 note |
| NA-30 | `vehicle_damage` | `verified` | R5, R6 | 2 | `forward_to_claims`, R6 note |
| NA-31 | `spam` (text contains "we will take legal action") | any | none (R6 never fires for spam) | 1 | `no_action_needed` |
| NA-32 | `feedback` (text: "I have contacted my solicitor") | any | R6 | 7 | `escalate_to_team_lead` |
| NA-33 | `feedback` | any | none | 8 | `no_action_needed` |
| NA-34 | `entry_refused` | `verified`, `cancelled` | none | 6 | `contact_car_park_operator` |
| NA-35 | `shuttle_not_arrived` | `verified`, `pending`, inside the booking window | none | 6 | `contact_car_park_operator` |
| NA-36 | `vehicle_not_ready` | `verified`, `completed` | none | 6 | `contact_car_park_operator` |
| NA-37 | `entry_refused` | `verified`, `cancelled` | R6 | 6 | `contact_car_park_operator`, R6 note |
| NA-38 | `cannot_find_car_park` | `verified`, `confirmed`, booking days away | R6 | 7 | `escalate_to_team_lead` (row 9 is an answer, not an operational response) |
| NA-39 | `lost_property` | any | R6 | 7 | `escalate_to_team_lead` |
| NA-40 | `double_charge` | `verified`, payment `unavailable` | R6 | 7 | `escalate_to_team_lead` |
| NA-41 | `vehicle_theft` (`get_information`: "Is theft covered?") | any | none (R2 excluded) | 2 | `forward_to_claims` |

What the cases show:
- **Unverified versus verified pairs for blocked customers:** NA-01 to NA-03 against NA-05 and NA-06. An unverified booking never reaches operator contact.
- **Confirmed, cancelled, pending, completed and outside the window:** NA-05 (confirmed, active), NA-34 (cancelled), NA-35 (pending), NA-36 (completed) and NA-07 (confirmed, outside the window). Only the last gets `reply_with_information`.
- **Service outages:** NA-04, NA-13 and NA-17 to NA-20. The customer is never asked again for a reference they may already have given.
- **NA-21 and NA-22:** an access question isn't escalated, but a status request from a stranded customer is.
- **NA-23 and NA-24:** inconsistent or unknown payment data never confirms a duplicate charge.
- **NA-25:** anger alone changes nothing.
- **Legal threats combined with other situations:** NA-26 to NA-30 and NA-37 keep the operational or claims action and carry the R6 note; NA-15, NA-32 and NA-38 to NA-40 escalate to the team lead.
- **Spam versus feedback:** NA-31 against NA-32 and NA-33.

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

### R6 matcher test cases

Each case becomes a unit test of the R6 matcher. "Fires" assumes the subcategory isn't `spam`.

| ID | Ticket text | Fires? | Why |
|---|---|---|---|
| R6-P01 | "If this isn't refunded by Friday, I will file a chargeback." | Yes | Stated intent in the main clause of a conditional threat |
| R6-P02 | "I've already disputed the charge with my bank." | Yes | Action already taken |
| R6-P03 | "We are going to take legal action." | Yes | Stated intent |
| R6-P04 | "I'll sue ParkFly for this." | Yes | Stated intent, `sue` with an object |
| R6-P05 | "You'll hear from my solicitor." | Yes | Set phrase |
| R6-P06 | "See you in court." | Yes | Set phrase |
| R6-P07 | "I have contacted my lawyer about the damage." | Yes | Action already taken |
| R6-P08 | "I'm going to report you to trading standards." | Yes | Stated intent |
| R6-P09 | "I will charge this back." | Yes | Stated intent |
| R6-N01 | "Sue from your Schiphol desk was very helpful." | No | A name, not an action |
| R6-N02 | "I waited at the food court for an hour." | No | `court` outside a legal phrase |
| R6-N03 | "What is a chargeback?" | No | Question |
| R6-N04 | "Can I file a chargeback if the refund doesn't arrive?" | No | Question |
| R6-N05 | "I don't want to take legal action, I just want my refund." | No | Negated: "don't" separates the subject from the intent |
| R6-N06 | "I will not file a chargeback." | No | Negated: "not" separates the intent from the action |
| R6-N07 | "If I filed a chargeback, would that cancel my booking." | No | The action is inside a condition |
| R6-N08 | "My bank said I could dispute the charge." | No | Hypothetical: "could" isn't an intent |
| R6-N09 | "Your terms say chargebacks are handled by finance." | No | A mention |
| R6-N10 | "My neighbour sued a parking company last year." | No | Not first person |
| R6-N11 | "I haven't contacted my lawyer yet." | No | Negated past action |
| R6-N12 | Spam: "Reply now or we will take legal action." | No | The matcher matches, but R6 never fires for `spam` |

Beyond the decision table, the service-unavailable case is also tested end to end:
- **Backend:** an integration test configures the mock booking service to time out and asserts the response matches [Example 3 of the analyze contract](../api/tickets-analyze.md#example-3-blocked-customer-while-the-booking-service-is-unavailable): `200`, facts `unavailable`, `unknowns` filled, the `business_service_unavailable` warning, R7, and `check_booking_manually`.
- **Workspace:** a component test renders that response and checks the unavailable facts, the warning and the "Check booking manually" label.

Every action in the table appears in the API contract's [next-action enum](../api/tickets-analyze.md#decisionnext_actionaction) with a workspace label. No enum change is needed.

Ticket history isn't stored in the MVP, so repeat contact can't trigger an escalation yet.
