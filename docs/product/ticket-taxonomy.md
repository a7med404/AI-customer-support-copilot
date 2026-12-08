# Ticket taxonomy

Status: **DECIDED (D1, owner approval 2026-12-08).** This is the single source for the labels SupportPilot predicts, the entities it extracts, the escalation rules, the next-action table and the evaluation labels. Code enums and rule implementations must match it. All numeric thresholds are initial, configurable values ([D9](../open-decisions.md)).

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

1. The LLM suggests a priority from the text (`priority_suggestion`).
2. Every escalation rule below is evaluated. Rules don't depend on each other's order; each one fires or doesn't.
3. **Rules can only raise priority.** The final priority is the highest of the AI suggestion and every fired rule.
4. Each fired rule is reported with its reason, for example which booking times for R1 or which phrase for R6.

### Escalation rules

Definitions used by the rules:
- **Blocking subcategories:** `cannot_find_car_park`, `shuttle_not_arrived`, `entry_refused`, `vehicle_not_ready`, `keys_issue`. Each belongs to `arrival_access` or `vehicle_return`.
- **Booking active:** the booking is `verified`, its status is `confirmed`, and `received_at` falls between 3 h before `starts_at` and 3 h after `ends_at`.
- **Consistent payment data:** no `business_data_inconsistent` finding about the payment's charges.

| Rule | Triggers when | Evidence it needs | Raises to | Verified data required? | When data is unknown |
|---|---|---|---|---|---|
| `R1_active_booking_blocked` | Blocking subcategory **and** booking active | AI subcategory; verified booking status and times; `received_at` | `urgent` | Yes: the booking | Doesn't fire. R7 covers the unverified case |
| `R2_vehicle_theft` | Subcategory `vehicle_theft` | AI subcategory | `urgent` | No | Fires regardless: theft strands the customer and needs the police, whatever the records say |
| `R3_imminent_travel` | Category `booking` or `cancellation`, booking `verified` and `confirmed`, `starts_at` within 48 h after `received_at` | AI category; verified booking status and start | `high` | Yes: the booking | Doesn't fire. A missing booking is never read as "no travel soon"; the AI suggestion still applies |
| `R4_duplicate_charge_confirmed` | Payment `verified` with more than one successful charge, **and** consistent payment data | Verified payment record | `high` | Yes: the payment | Doesn't fire. "Charged twice" in the text alone is a claim, so the AI suggestion still applies |
| `R5_vehicle_damage_or_break_in` | Subcategory `vehicle_damage` or `vehicle_break_in` | AI subcategory | `high` | No | Fires regardless |
| `R6_legal_or_chargeback_threat` | The ticket text matches the R6 phrase list (below) | Ticket subject and body | `high` | No | Fires regardless; the matched phrase is shown |
| `R7_unverified_booking_blocked` | Blocking subcategory, booking **not** `verified` (`not_found`, `not_looked_up` or `unavailable`), **and** the AI intent is not `get_information` | AI subcategory and intent; booking fact status | `high` | No: it exists for the unverified case | This *is* the unknown case: an unverified booking gets a `high` floor, never `urgent` by itself |

**Why only R1 and R2 reach `urgent`:** both rest on something exact. R1 rests on a verified, active booking; R2 on a stolen vehicle. Every other rule stops at `high`, which limits costly false urgent escalations. When the text itself shows urgency, the AI suggestion can still make a ticket `urgent`.

**R7 and ordinary questions:** a blocking subcategory with intent `get_information` is a question about access, not a reported disruption ("How do I find the car park?"). R7 doesn't fire for it, so it gets no `high` floor; the AI suggestion still applies. A customer reporting a problem or asking for status ("Where's the shuttle? I've waited 40 minutes") keeps the floor.

**Records that disagree** (`business_data_inconsistent`): R1 and R3 read one record, the booking, so they still use it. R4 needs consistent payment data, because a payment that disagrees with its booking can't confirm a duplicate charge.

**Sentiment and claims:** no rule reads sentiment, and no rule reads claim checks. Frustration or anger alone never raises priority, and only verified facts can confirm what a customer claims.

#### R6 phrase list (version 1)

Matched case-insensitively as whole words or phrases in the ticket's subject and body. The list is versioned with `rules_version`, and the matched phrase is shown to the agent.

`chargeback` · `charge back` · `dispute the charge with my bank` · `legal action` · `take legal steps` · `lawyer` · `solicitor` · `attorney` · `sue` · `small claims` · `court` · `consumer protection` · `trading standards`

Known limitation: R6 matches text, so a customer, or an injected message, can add a phrase to reach `high`. It can't reach `urgent`, the phrase is shown, and a false `high` costs far less than a missed legal threat.

#### Changes from the reviewed version

| Rule | Before | After | Why |
|---|---|---|---|
| R1 | Any `arrival_access`/`vehicle_return` ticket with booking active or within 6 h | Blocking subcategories only, `confirmed` bookings only, 3 h window around the booking | A money dispute raised at the car park isn't urgent; a question five hours before arrival isn't either |
| R2 | `theft_or_loss` → `urgent` | `vehicle_theft` → `urgent` only | Theft of the vehicle strands the customer and involves the police. Lost property is its own subcategory with no rule (`normal`); break-ins moved to R5 |
| R3 | Any booking starting within 48 h | Adds: booking `confirmed` | A cancelled or pending booking has no imminent travel to protect |
| R4 | More than one successful charge | Adds: consistent payment data | Inconsistent records can't confirm a duplicate (D1, 2026-12-08) |
| R5 | `vehicle_damage` → `high` | Adds `vehicle_break_in` | Serious, but not time-critical once reported |
| R6 | Sentiment `very_negative` → `high` | Legal or chargeback phrases → `high` (list v1 above); sentiment not used | Anger doesn't measure time-criticality; a legal threat has a concrete consequence |
| R7 | Unverified booking on any access/return ticket → `urgent` | Blocking subcategory, intent not `get_information` → `high` | Unverifiable access tickets mustn't trigger the most expensive escalation, and access questions aren't disruptions (D1, 2026-12-08) |

Trade-off accepted: a genuinely stranded customer whose booking can't be verified relies on the AI suggestion for `urgent`. R7 guarantees `high`, and the next action asks for the booking reference first. The evaluation reports urgent recall for this scenario separately.

## Next-action decision table

**DECIDED ([ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md), D2; rows approved with D1):** the next action is chosen by this deterministic table, not by the LLM. The LLM contributes the labels it reads from; the business services contribute the facts.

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
- **Verified:** booking `verified`.

A **booking-related category** is any of `booking`, `cancellation`, `refund`, `payment`, `arrival_access`, `vehicle_return`.

### Rows

Rows are evaluated in order; **the first match wins**. Inputs are the AI's category and subcategory, the booking's fact status, and whether R1 or R6 fired. Sentiment and intent are not inputs. Each action carries a reason, which the backend returns with it.

| # | Condition | Action | Reason shown to the agent |
|---|---|---|---|
| 1 | Subcategory `spam` or `feedback` | `no_action_needed` | Nothing to resolve |
| 2 | R6 fired | `escalate_to_team_lead` | Legal or chargeback threat (the matched phrase) |
| 3 | Subcategory `vehicle_damage`, `vehicle_break_in` or `vehicle_theft` | `forward_to_claims` | Damage, break-in or theft goes to claims |
| 4 | Blocking subcategory and booking **missing reference** | `request_booking_reference` | Ask for the booking reference first; once the booking is verified, contact the operator |
| 5 | Blocking subcategory and booking **service down** | `check_booking_manually` | The booking service is unavailable; check the booking by hand, then contact the operator. Don't ask the customer again |
| 6 | Blocking subcategory and booking **verified** and **active** (R1 fired) | `contact_car_park_operator` | The customer is blocked during an active booking; the operator can act on site |
| 7 | Blocking subcategory and booking **verified**, not active | `reply_with_information` | The booking isn't active; the booking details and policies answer the question |
| 8 | Subcategory `lost_property` | `contact_car_park_operator` | The operator keeps lost property |
| 9 | Booking-related category and booking **missing reference** | `request_booking_reference` | Needs a verified booking first |
| 10 | Booking-related category and booking **service down** | `check_booking_manually` | The booking service is unavailable; check the booking by hand |
| 11 | Subcategory `double_charge`, `payment_failed`, `wrong_amount`, `refund_request`, `refund_amount_dispute` or `extra_charge_on_return` | `forward_to_finance` | A payment or refund problem goes to finance |
| 12 | Subcategory `unclassifiable` | `request_more_details` | The request is unclear |
| 13 | Anything else | `reply_with_information` | Verified facts and policies are enough to answer |

Rows 4–7 handle every blocking subcategory explicitly, one row per booking situation, before any generic row:
- **Blocked and the booking can't be verified (rows 4 and 5):** the booking comes first. The reference is asked for (row 4), or the booking is checked by hand when the service is down (row 5). The reason tells the agent to contact the operator once the booking is verified. This is the owner's rule, confirmed for D1: a blocked customer never reaches operator contact without a verified booking, and a service outage never makes the agent ask again.
- **Blocked during an active booking (row 6):** contact the operator, because the customer is stuck now.
- **Verified but not active (row 7):** a question ahead of (or long after) the stay is answered from the booking and the policies.

Every blocking subcategory belongs to `arrival_access` or `vehicle_return`, so rows 4–7 cover every booking status for them. Rows 9–10 then catch the remaining booking-related tickets.

**Payment service unavailable:** the table reads only the booking's status. A payment ticket with a verified booking whose payment service is down still goes to finance (row 11). Finance checks payments in its own systems, and the `business_service_unavailable` warning tells the agent the payment is unknown.

**Booking email mismatch:** no row of its own. The `booking_customer_mismatch` warning, shown above the workspace, tells the agent to verify identity before discussing the booking.

### Scenario review (D1)

| # | Scenario | Inputs | Rules fired | Final priority | Row → action | Why |
|---|---|---|---|---|---|---|
| 1 | General booking question: "Is my booking for covered parking?" PF-27741 verified | `booking_details`; booking verified, not blocking | none | AI suggestion (typically `low`) | 13 → `reply_with_information` | The verified booking answers it; nothing is time-critical |
| 2 | Payment issue: "I was charged twice for PF-27741" with two successful charges, consistent data | `double_charge`; payment verified | R4 | `high` | 11 → `forward_to_finance` | Money is wrong, confirmed by records |
| 3 | Ordinary lost property: "I left my sunglasses on the shuttle" | `lost_property` | none | AI suggestion (typically `normal`) | 8 → `contact_car_park_operator` | Not time-critical; the operator keeps lost items |
| 4 | Vehicle theft: "My car is gone from the car park" | `vehicle_theft` | R2 | `urgent` | 3 → `forward_to_claims` | The customer is stranded and the police are involved; claims leads |
| 5 | At the gate, can't enter: PF-48213 verified, active | `entry_refused`; booking active | R1 | `urgent` | 6 → `contact_car_park_operator` | Blocked now during a verified, active booking |
| 6 | Needs the car back now: "I landed an hour ago, my car isn't here", booking verified and active | `vehicle_not_ready`; booking active | R1 | `urgent` | 6 → `contact_car_park_operator` | Blocked at collection; the operator must act |
| 7 | Booking mismatch: "My booking is for P1" but the records say P3 | `booking_details`; claim check `car_park` differs | none | AI suggestion | 13 → `reply_with_information` | Records are the truth; `claim_differs_from_records` tells the agent to explain the difference |
| 8 | Angry complaint, no emergency: "This is a disgrace, your invoice layout is useless!!" | `invoice_request`; `very_negative` | none | AI suggestion (typically `low`) | 13 → `reply_with_information` | Sentiment never raises priority; tone guidance is for the agent |
| 9 | Booking reference missing: "Where is my refund?" | `refund_status`; booking `not_looked_up` | none | AI suggestion (typically `normal`) | 9 → `request_booking_reference` | Can't check a refund without a verified booking; a missing reference isn't proof there's no booking |
| 10 | Verified booking, payment service down: "Was I charged twice?" | `double_charge`; booking verified, payment `unavailable` | none (R4 needs verified payments) | AI suggestion | 11 → `forward_to_finance` | An unavailable payment is unknown, not "one charge"; finance checks it in its own systems |
| 11 | At the gate, reference doesn't exist: "Gate won't open, PF-11111" | `entry_refused`, `report_problem`; booking `not_found` | R7 | `high` (or the AI's `urgent`) | 4 → `request_booking_reference` | Verify the booking first, then contact the operator |
| 12 | At the gate, booking service down | `entry_refused`, `report_problem`; booking `unavailable` | R7 | `high` (or the AI's `urgent`) | 5 → `check_booking_manually` | The customer may have given a correct reference; check by hand, don't ask again |
| 13 | Access question, nobody stranded: "How do I find the car park?" with no reference | `cannot_find_car_park`, `get_information`; booking `not_looked_up` | none (R7 excludes `get_information`) | AI suggestion | 4 → `request_booking_reference` | Needs the booking to give the right directions, but it's not a disruption |

### Rule precedence and conflict resolution

1. **Priorities never conflict:** every fired rule can only raise, and the highest value wins. Two rules firing is reported as two reasons.
2. **Next actions can't conflict:** the first matching row wins, and the order is the precedence:
   1. No-ops (row 1).
   2. Legal threats (row 2).
   3. Safety incidents (row 3).
   4. Blocked customers, by booking situation (rows 4–7).
   5. Lost property (row 8).
   6. Generic missing-booking rows (9–10).
   7. Finance (11), unclear (12), and the default (13).
3. **A disruption is never hidden by a generic missing-information row:** blocked customers are handled in rows 4–7, before the generic rows 9–10.
4. **Unknown is never negative:**
   - A missing booking (`not_looked_up`, `not_found`) means "ask"; an unavailable one means "check by hand". Neither is read as "no booking".
   - An unavailable payment never stops or fires R4.
5. **Sentiment never decides urgency or action.** Intent is read only by R7, to tell a question from a reported disruption.

### Decision-table test cases

Each case becomes a unit test of the decision table. Expected rows assume first-match-wins.

| ID | Subcategory (intent) | Booking status | Rules fired | Expected row | Expected action |
|---|---|---|---|---|---|
| NA-01 | `entry_refused` | `not_found` | R7 | 4 | `request_booking_reference` |
| NA-02 | `shuttle_not_arrived` | `not_looked_up` | R7 | 4 | `request_booking_reference` |
| NA-03 | `vehicle_not_ready` | `not_found` | R7 | 4 | `request_booking_reference` |
| NA-04 | `entry_refused` | `unavailable` | R7 | 5 | `check_booking_manually` |
| NA-05 | `entry_refused` | `verified`, active | R1 | 6 | `contact_car_park_operator` |
| NA-06 | `keys_issue` | `verified`, active | R1 | 6 | `contact_car_park_operator` |
| NA-07 | `cannot_find_car_park` | `verified`, booking days away | none | 7 | `reply_with_information` |
| NA-08 | `lost_property` | any | none | 8 | `contact_car_park_operator` |
| NA-09 | `vehicle_theft` | any | R2 | 3 | `forward_to_claims` |
| NA-10 | `double_charge` | `verified`, two successful charges, consistent | R4 | 11 | `forward_to_finance` |
| NA-11 | `double_charge` | `not_looked_up` | none | 9 | `request_booking_reference` |
| NA-12 | `change_dates` | `not_found` | none | 9 | `request_booking_reference` |
| NA-13 | `refund_status` | `unavailable` | none | 10 | `check_booking_manually` |
| NA-14 | `extra_charge_on_return` | `verified` | none | 11 | `forward_to_finance` |
| NA-15 | `refund_request` | `verified` | R6 | 2 | `escalate_to_team_lead` |
| NA-16 | `general_question` | `not_looked_up` | none | 13 | `reply_with_information` |
| NA-17 | `vehicle_not_ready` | `unavailable` | R7 | 5 | `check_booking_manually` |
| NA-18 | `double_charge` | `unavailable` | none | 10 | `check_booking_manually` |
| NA-19 | `cancel_request` | `unavailable` | none | 10 | `check_booking_manually` |
| NA-20 | `lost_property` | `unavailable` | none | 8 | `contact_car_park_operator` (lost property doesn't depend on the booking) |
| NA-21 | `cannot_find_car_park` (`get_information`) | `not_looked_up` | none (R7 excluded) | 4 | `request_booking_reference` |
| NA-22 | `shuttle_not_arrived` (`get_status`) | `not_looked_up` | R7 | 4 | `request_booking_reference` |
| NA-23 | `double_charge` | `verified`, two charges, inconsistent records | none (R4 needs consistent data) | 11 | `forward_to_finance` |
| NA-24 | `double_charge` | `verified`, payment `unavailable` | none | 11 | `forward_to_finance` |
| NA-25 | `invoice_request` (`very_negative` sentiment) | `verified` | none | 13 | `reply_with_information` |

What the cases show:
- **Unverified versus verified pairs for blocked customers:** NA-01 to NA-03 against NA-05 and NA-06. An unverified booking never reaches operator contact.
- **Service outages:** NA-04, NA-13 and NA-17 to NA-20. The customer is never asked again for a reference they may already have given.
- **NA-21 and NA-22:** an access question isn't escalated, but a status request from a stranded customer is.
- **NA-23 and NA-24:** inconsistent or unknown payment data never confirms a duplicate charge.
- **NA-25:** anger alone changes nothing.

Beyond the decision table, the service-unavailable case is also tested end to end:
- **Backend:** an integration test configures the mock booking service to time out and asserts the response matches [Example 3 of the analyze contract](../api/tickets-analyze.md#example-3-blocked-customer-while-the-booking-service-is-unavailable): `200`, facts `unavailable`, `unknowns` filled, the `business_service_unavailable` warning, R7, and `check_booking_manually`.
- **Workspace:** a component test renders that response and checks the unavailable facts, the warning and the "Check booking manually" label.

Every action in the table appears in the API contract's [next-action enum](../api/tickets-analyze.md#decisionnext_actionaction) with a workspace label. No contract change is needed.

Ticket history isn't stored in the MVP, so repeat contact can't trigger an escalation yet.
