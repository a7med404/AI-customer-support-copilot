# Ticket taxonomy

Status: proposed, awaiting approval. This is the single source for the labels SupportPilot predicts and the evaluation dataset uses. Code enums are generated from, or checked against, this document.

A ticket gets five labels:

| Label | Answers | Produced by | Evaluated as |
|---|---|---|---|
| Category | What is the ticket about? | LLM | Macro-F1 (target ≥ 0.85) |
| Subcategory | Which specific issue within the category? | LLM, must belong to the category | Accuracy (reported, no target yet) |
| Intent | What does the customer want done? | LLM | Macro-F1 (reported) |
| Sentiment | How does the customer feel? | LLM | Macro-F1 (reported) |
| Priority | How quickly must it be handled? | LLM suggestion, then deterministic rules | Urgent recall (target ≥ 0.95) |

Category and intent are deliberately separate. "My refund still hasn't arrived, I want to cancel my next booking" is category `refund`, intent `cancel`. Combining them would multiply labels and make each one harder to predict and evaluate.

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
| | `theft_or_loss` | "My car was broken into at the car park." |
| `general` | `general_question` | "Do you offer parking at Eindhoven?" |
| | `account_access` | "I can't log in to see my bookings." |
| | `feedback` | "Great service, the shuttle driver was very helpful." |
| `other` | `unclassifiable` | Unclear, empty or unrelated to ParkFly |
| | `spam` | Advertising or automated messages |

9 categories, 25 subcategories. `other` exists so the model has a correct answer for tickets that don't fit, instead of being forced into a wrong category.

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
| `very_negative` | Angry, threatening (for example legal action, chargeback, public review) |

Four levels, not more: finer scales are hard to label consistently, which makes the evaluation noisy. `very_negative` is kept separate because it feeds an escalation rule.

## Priority

| Priority | Definition | First-response target (fictional ParkFly policy) |
|---|---|---|
| `urgent` | The customer is blocked right now or within hours, at or travelling to the car park or airport, or there is a safety or theft issue | 15 minutes |
| `high` | Money is wrong (double charge, disputed refund), vehicle damage, travel within 48 hours, or legal or chargeback threats | 2 hours |
| `normal` | A request that needs action but isn't time-critical | 24 hours |
| `low` | Information, feedback, invoices, spam | 72 hours |

### Escalation rules

The LLM suggests a priority from the text. These deterministic rules then run on the labels, the extracted entities and the **verified facts**. Rules can only raise priority. The final priority is the highest of the AI suggestion and every rule that fires.

| Rule | Condition | Raises to | Uses verified facts? |
|---|---|---|---|
| `R1_active_booking_blocked` | Category `arrival_access` or `vehicle_return`, and the booking is active now or starts or ends within 6 hours | `urgent` | Yes: booking times |
| `R2_theft` | Subcategory `theft_or_loss` | `urgent` | No |
| `R3_imminent_travel` | Booking starts within 48 hours, and category is `booking` or `cancellation` | `high` | Yes: booking start |
| `R4_duplicate_charge_confirmed` | Payment lookup shows more than one successful charge for the booking | `high` | Yes: payments |
| `R5_damage` | Subcategory `vehicle_damage` | `high` | No |
| `R6_very_negative` | Sentiment `very_negative` | `high` | No |
| `R7_text_urgency_without_booking` | Category `arrival_access` or `vehicle_return`, but the booking could not be verified | `urgent` | Yes: verification failed |

R7 exists because an unverifiable booking must not lower urgency: someone stuck at a gate who typed the booking reference wrong is still stuck.

Rule thresholds (6 hours, 48 hours) are starting values to tune against the evaluation set.

## Recommended next actions

A fixed list, so recommendations can be evaluated and never turn into actions SupportPilot takes itself. How they're chosen is in [ADR 0007](../adr/0007-single-llm-call-deterministic-decisions.md).

| Action | When |
|---|---|
| `request_booking_reference` | No booking reference found, or none could be verified |
| `request_more_details` | The issue is unclear or key details are missing |
| `reply_with_information` | Verified facts and policy are enough to answer |
| `contact_car_park_operator` | Arrival, shuttle, vehicle-return or key issues that need the operator |
| `forward_to_finance` | Payment problems, refund requests and refund disputes |
| `forward_to_claims` | Damage, theft or loss |
| `escalate_to_team_lead` | Legal or chargeback threats (ticket history isn't stored in the MVP, so repeat contact can't be detected yet) |
| `no_action_needed` | Feedback and spam |
