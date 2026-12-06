# Ticket taxonomy

Status: **PROPOSED, revised after the independent review; awaiting approval (D1).** This is the single source for the labels SupportPilot predicts, the entities it extracts, the escalation rules, the next-action table and the evaluation labels. Code enums and rule implementations must match it. All numeric thresholds are initial, configurable values ([D9](../open-decisions.md)).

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

9 categories, 27 subcategories. `other` gives the model a correct answer for tickets that don't fit.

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
| `high` | Money is wrong (double charge, disputed refund), vehicle damage or break-in, travel within 48 hours, a legal or chargeback threat, or a possibly blocked customer whose booking can't be verified | 2 hours |
| `normal` | A request that needs action but isn't time-critical, including lost property | 24 hours |
| `low` | Information, feedback, invoices, spam | 72 hours |

### Escalation rules

The LLM suggests a priority from the text. These deterministic rules then run on labels, entities, the ticket's `received_at`, the ticket text (R6 only) and **verified facts**. Rules can only raise priority. The final priority is the highest of the AI suggestion and every rule that fires.

| Rule | Condition | Raises to | Driven by |
|---|---|---|---|
| `R1_active_booking_blocked` | Blocking subcategory, booking `verified` with status `confirmed`, and `received_at` falls between 3 h before `starts_at` and 3 h after `ends_at` | `urgent` | Verified booking times + AI subcategory |
| `R2_vehicle_theft` | Subcategory `vehicle_theft` | `urgent` | AI subcategory |
| `R3_imminent_travel` | Category `booking` or `cancellation`, booking `verified` and `confirmed`, `starts_at` within 48 h after `received_at` | `high` | Verified booking start + AI category |
| `R4_duplicate_charge_confirmed` | Payment facts show more than one successful charge for the booking | `high` | Verified payments only |
| `R5_vehicle_damage_or_break_in` | Subcategory `vehicle_damage` or `vehicle_break_in` | `high` | AI subcategory |
| `R6_legal_or_chargeback_threat` | Ticket text matches the versioned threat phrase list (for example "chargeback", "legal action", "lawyer", "solicitor", "small claims court") | `high` | Deterministic text match |
| `R7_unverified_booking_blocked` | Blocking subcategory and booking not `verified` (`not_found`, `not_looked_up` or `unavailable`) | `high` | Fact status + AI subcategory |

Each fired rule is reported with its reason (for example which phrase matched for R6, which booking times for R1).

#### Changes from the reviewed version

| Rule | Before | After | Why |
|---|---|---|---|
| R1 | Any `arrival_access`/`vehicle_return` ticket with booking active or within 6 h | Blocking subcategories only, `confirmed` bookings only, 3 h window around the booking | A money dispute raised at the car park isn't urgent; a question five hours before arrival isn't either. The narrower window and subcategory set cut false urgent escalations while still catching a customer stuck at the gate or waiting for their car. Still driven by verified booking times |
| R2 | `theft_or_loss` → `urgent` | `vehicle_theft` → `urgent` only | Theft of the vehicle strands the customer and involves police, so it stays urgent. Lost property is now its own subcategory with no rule (normal). Break-ins moved to R5 |
| R3 | Any booking starting within 48 h | Adds: booking `confirmed` | A cancelled or pending booking has no imminent travel to protect |
| R4 | Unchanged | Unchanged | Already purely verified-fact driven |
| R5 | `vehicle_damage` → `high` | Adds `vehicle_break_in` | Break-in (items stolen from the vehicle) is serious but not time-critical once reported |
| R6 | Sentiment `very_negative` → `high` | Legal or chargeback threat phrases → `high`; sentiment no longer used | Sentiment alone must not set operational urgency: an angry customer with an invoice question isn't high priority. A legal or chargeback threat has a concrete business consequence, and a phrase list is deterministic and auditable |
| R7 | Unverified booking on any access/return ticket → `urgent` | Blocking subcategory only → `high` | Raising every unverifiable access ticket to urgent would let a typo or a fake reference trigger the most expensive escalation, and would fire for past events too. `high` keeps a 2-hour floor; if the text itself shows urgency, the AI suggestion still makes it `urgent`, and rules never lower it |

Trade-off accepted: a genuinely stranded customer whose booking can't be verified now relies on the AI suggestion for `urgent`, with R7 guaranteeing `high` and the next action asking for the booking reference. The evaluation reports urgent recall for this scenario separately.

Known limitation: R6 matches text, so a customer (or an injection) can add a threat phrase to reach `high`. It can't reach `urgent`, the matched phrase is shown to the agent, and false `high` is a cheap error compared with a missed legal threat.

## Next-action decision table

**DECIDED ([ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md), D2):** the next action is chosen by this deterministic table, not by the LLM. The LLM contributes the labels it reads from; the business services contribute the facts. The rows are part of the proposed taxonomy and are approved with D1.

### Actions

This is the canonical next-action enum: nine values, all returned by the table below, all listed in the [API contract](../api/tickets-analyze.md#decisionnext_actionaction) with their workspace labels.

| Action | Meaning for the agent |
|---|---|
| `no_action_needed` | Nothing to do beyond closing or acknowledging |
| `escalate_to_team_lead` | Hand to the team lead (legal or chargeback threat) |
| `forward_to_claims` | Hand to the claims process (damage, break-in, theft) |
| `request_booking_reference` | Ask the customer for their booking reference; there is none, or the one given doesn't exist |
| `check_booking_manually` | The booking service is unavailable; look the booking up by hand before acting, without asking the customer again |
| `contact_car_park_operator` | Contact the operator running the car park or shuttle |
| `forward_to_finance` | Hand to finance (payment problems, refund requests and disputes) |
| `request_more_details` | Ask the customer what they need |
| `reply_with_information` | Verified facts and policy are enough to answer |

### Fact-status groups used by the table

- **Missing reference:** booking status `not_looked_up` (no valid reference) or `not_found` (reference doesn't exist). The customer has to supply a correct reference.
- **Service down:** booking status `unavailable`. The reference may be fine; asking the customer again would be wrong.
- **Verified:** booking status `verified`.

A **booking-related category** is any of `booking`, `cancellation`, `refund`, `payment`, `arrival_access`, `vehicle_return`.

### Rows

Rows are evaluated in order; the first match wins. Sentiment and intent are not inputs.

| # | Condition | Action |
|---|---|---|
| 1 | Subcategory `spam` or `feedback` | `no_action_needed` |
| 2 | R6 fired | `escalate_to_team_lead` |
| 3 | Subcategory `vehicle_damage`, `vehicle_break_in` or `vehicle_theft` | `forward_to_claims` |
| 4 | Blocking subcategory and booking **missing reference** | `request_booking_reference` |
| 5 | Blocking subcategory and booking **service down** | `check_booking_manually` |
| 6 | Blocking subcategory and booking **verified** | `contact_car_park_operator` |
| 7 | Subcategory `lost_property` | `contact_car_park_operator` |
| 8 | Booking-related category and booking **missing reference** | `request_booking_reference` |
| 9 | Booking-related category and booking **service down** | `check_booking_manually` |
| 10 | Subcategory `double_charge`, `payment_failed`, `wrong_amount`, `refund_request`, `refund_amount_dispute` or `extra_charge_on_return` | `forward_to_finance` |
| 11 | Subcategory `unclassifiable` | `request_more_details` |
| 12 | Anything else | `reply_with_information` |

Rows 4–6 handle every blocking subcategory explicitly, one row per booking status, before any generic row. A blocked customer can only reach `contact_car_park_operator` when the booking is verified (row 6), so an unverified booking never falls through to operator contact. Every blocking subcategory belongs to `arrival_access` or `vehicle_return`, so rows 4–6 cover all statuses for them; rows 8–9 then catch the remaining booking-related tickets.

### Worked examples

| Ticket | Inputs | Rows checked | Result |
|---|---|---|---|
| "I'm stuck at the gate, it won't open. Booking PF-11111." Reference doesn't exist | `entry_refused` (blocking), booking `not_found` | 1–3 no; **4 matches** | `request_booking_reference`. Priority: R7 → at least `high` |
| Same ticket, booking service down | `entry_refused`, booking `unavailable` | 1–4 no; **5 matches** | `check_booking_manually`. Priority: R7 → at least `high` |
| "Gate won't open." PF-48213, active and confirmed | `entry_refused`, booking `verified` | 1–5 no; **6 matches** | `contact_car_park_operator`. Priority: R1 → `urgent` |
| "I left my sunglasses on the shuttle." | `lost_property`, any booking status | 1–6 no; **7 matches** | `contact_car_park_operator`. Priority: no rule; AI suggestion (typically `normal`) |
| "My car is gone from the car park." | `vehicle_theft` | 1–2 no; **3 matches** | `forward_to_claims`. Priority: R2 → `urgent` |
| "I was charged twice for PF-48213." Verified, two successful charges | `double_charge`, booking `verified` | 1–9 no; **10 matches** | `forward_to_finance`. Priority: R4 → `high` |
| "I was charged twice." No reference | `double_charge`, booking `not_looked_up` | 1–7 no; **8 matches** | `request_booking_reference`. Priority: AI suggestion; R4 can't fire without verified payments |
| "Can I change my dates?" No reference | `change_dates`, booking `not_looked_up` | 1–7 no; **8 matches** | `request_booking_reference` |
| "Chargeback if I don't get my refund!" | `refund_request`, R6 fired | 1 no; **2 matches** | `escalate_to_team_lead`. Priority: R6 → `high` |

### Relationship to the owner's rule

The owner's rule "blocking `arrival_access` or `vehicle_return` issue + unverified booking → `request_booking_reference`, before generic operator contact" is implemented by row 4, which comes before every row that returns `contact_car_park_operator` (rows 6 and 7). One refinement is part of D1 and awaits approval: when the booking can't be verified because **the booking service is down** (`unavailable`), row 5 recommends `check_booking_manually` instead, because the customer may already have given a correct reference. If the owner prefers the literal rule, row 5 is removed and row 4 covers all non-verified statuses.

### Decision-table test cases

Each case becomes a unit test of the decision table (Milestone 3). Expected rows assume first-match-wins.

| ID | Subcategory | Booking status | Rules fired | Expected row | Expected action |
|---|---|---|---|---|---|
| NA-01 | `entry_refused` | `not_found` | R7 | 4 | `request_booking_reference` |
| NA-02 | `shuttle_not_arrived` | `not_looked_up` | R7 | 4 | `request_booking_reference` |
| NA-03 | `vehicle_not_ready` | `not_found` | R7 | 4 | `request_booking_reference` |
| NA-04 | `entry_refused` | `unavailable` | R7 | 5 | `check_booking_manually` |
| NA-05 | `entry_refused` | `verified` | R1 | 6 | `contact_car_park_operator` |
| NA-06 | `keys_issue` | `verified` | R1 | 6 | `contact_car_park_operator` |
| NA-07 | `cannot_find_car_park` | `verified` (booking days away) | none | 6 | `contact_car_park_operator` |
| NA-08 | `lost_property` | any | none | 7 | `contact_car_park_operator` |
| NA-09 | `vehicle_theft` | any | R2 | 3 | `forward_to_claims` |
| NA-10 | `double_charge` | `verified`, two charges | R4 | 10 | `forward_to_finance` |
| NA-11 | `double_charge` | `not_looked_up` | none | 8 | `request_booking_reference` |
| NA-12 | `change_dates` | `not_found` | none | 8 | `request_booking_reference` |
| NA-13 | `refund_status` | `unavailable` | none | 9 | `check_booking_manually` |
| NA-14 | `extra_charge_on_return` | `verified` | none | 10 | `forward_to_finance` |
| NA-15 | `refund_request` | `verified` | R6 | 2 | `escalate_to_team_lead` |
| NA-16 | `general_question` | `not_looked_up` | none | 12 | `reply_with_information` |
| NA-17 | `vehicle_not_ready` | `unavailable` | R7 | 5 | `check_booking_manually` |
| NA-18 | `double_charge` | `unavailable` | none | 9 | `check_booking_manually` |
| NA-19 | `cancel_request` | `unavailable` | none | 9 | `check_booking_manually` |
| NA-20 | `lost_property` | `unavailable` | none | 7 | `contact_car_park_operator` (lost property doesn't depend on the booking) |

NA-01 to NA-03 and NA-05 to NA-06 are the unverified/verified pairs for blocked customers: an unverified booking never reaches operator contact. NA-04, NA-13 and NA-17 to NA-20 cover the service-unavailable case: the customer is never asked again for a reference they may already have given.

Beyond the decision table, the service-unavailable case is also tested end to end: a backend integration test configures the mock booking service to time out and asserts the response matches [Example 3 of the analyze contract](../api/tickets-analyze.md#example-3-blocked-customer-while-the-booking-service-is-unavailable) (`200`, facts `unavailable`, `unknowns` filled, `business_service_unavailable` warning, R7, `check_booking_manually`); a workspace component test renders that response and checks the unavailable facts, the warning and the "Check booking manually" label.

Every action in the table appears in the API contract's [next-action enum](../api/tickets-analyze.md#decisionnext_actionaction) with a workspace label.

Ticket history isn't stored in the MVP, so repeat contact can't trigger an escalation yet.
