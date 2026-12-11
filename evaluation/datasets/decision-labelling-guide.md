# Decision labelling guide

Status: **APPROVED** (M3.9.4; owner decisions on the open questions 2026-12-11, in [section 10](#10-decided-questions-and-policy-concerns)). It applies to every decision evaluation case: `decision-validation-*` and `decision-test-*` (the [design](../../docs/decision-evaluation.md#4-ground-truth)). The development set, `decision-dev-v1`, predates it; its labels came from the review scenarios.

This guide tells a labeller how to decide, for one synthetic ParkFly ticket and its business records:

- the expected interpretation (category, subcategory, intent, sentiment, AI-suggested priority, booking reference);
- the expected fact statuses (booking, payment, refund);
- the expected final priority and next action;
- which escalation reasons apply;
- a one-line rationale, and any policy disagreement.

Everything here restates ParkFly's written policy: the [ticket taxonomy](../../docs/product/ticket-taxonomy.md) (labels, priority definitions, escalation rules, next actions) and the [investigation design](../../docs/architecture/investigation.md) (fact statuses). Where those sources didn't answer a question, the owner decided it (section 10). A question that still stops a case from being labelled goes into [labelling questions](labelling-questions.md). The guide never adds a rule of its own.

All tickets and records are synthetic ([data and privacy](../../docs/product/data-and-privacy.md)): `@example.com` addresses, `PF-` references, invented names and plates. Never use real customer text.

## 1. Ground-truth principles

1. **A label is what a careful ParkFly support agent should decide under the written ParkFly policy.** It is not what SupportPilot produces. You are writing the answer key, not checking SupportPilot's work.
2. **Label before anything runs.** Save the case with its labels and rationale before the evaluation runs on it. Never change a label because of a result; a wrong label is corrected through the label-change log (design, section 5.3), with the reason.
3. **Use the written policy, never the implementation.** You may read ParkFly's written policy: this guide, the taxonomy's definitions and the plain-language escalation reasons with their required facts. While labelling, never open the implementation code, its tests, the decision-table row IDs, a case's matched row or any engine output or evaluation result.
4. **Two priorities, two questions.**
   - **Expected AI-suggested priority** (`expected.priority`): what a careful reader would suggest **from the ticket text alone**, with no records.
   - **Expected final priority** (`expected.final_priority`): what the ticket should get under the policy once the records are known.
   They often differ. "The gate won't open" reads as `urgent`; if the booking can't be verified, the final priority is `high` (section 4, R7).
5. **Policy disagreement is not a rule gap.**
   - You label what the written policy says.
   - If you think the policy itself is wrong for this case, add `judgement_differs` with what you would do and why. That is a **policy disagreement**, reported to the owner on its own list.
   - A **rule gap** (the policy is right but SupportPilot doesn't do it) is found later, in triage, by comparing your label with the result. You never label a rule gap.
6. **Unknown stays unknown.** Only the case's records are facts. What the customer writes is a claim. A missing record, an unavailable service or inconsistent times are unknown, never "no", never "fine". Don't fill gaps with what is probably true.
7. **Write the rationale with the label.** One line, saying the deciding facts: "Blocked at the gate during a verified, active booking."

## 2. Interpretation labels

Label these from the ticket text only, as a correct interpretation would read it. Use the taxonomy's definitions: [categories and subcategories](../../docs/product/ticket-taxonomy.md#categories-and-subcategories), [intent](../../docs/product/ticket-taxonomy.md#intent), [sentiment](../../docs/product/ticket-taxonomy.md#sentiment), [entities](../../docs/product/ticket-taxonomy.md#entities-canonical-list).

- **Several requests in one ticket:** label the one the customer most needs resolved; it decides the category, subcategory and intent.
- **Intent matters for two escalation reasons.** A question (`get_information`) about theft or about finding the car park doesn't fire R2 or R7. A report (`report_problem`) or a status request (`get_status`: "Where's the shuttle? I've waited 40 minutes") does. Label the intent from what the customer wants, not from the topic.
- **Sentiment never changes priority or action.** Label it for its own sake (`very_negative` = angry or hostile; `negative` = unhappy or frustrated).
- **Booking reference entity:** the reference the customer's request is about, normalised (`pf48213` → `PF-48213`). It must be `PF-` and five digits; a malformed one (`PF-4821`) is `null`. If the text names several valid references, label the one the customer's request is about. If you can't tell which, don't label the case: record it in [labelling questions](labelling-questions.md) until it's clarified. Never guess, and never just take the first one.
- **Other entities** (car park, amounts, dates, plate) as the taxonomy defines them, when the text states them. They matter for claim checks (section 5.7), never for priority or action.

### 2.1 Expected AI-suggested priority (`expected.priority`)

Apply the [priority definitions](../../docs/product/ticket-taxonomy.md#priority) to the text alone:

| Priority | From the text alone |
|---|---|
| `urgent` | The customer says they're blocked right now or within hours at the car park or airport (gate, shuttle, car not returned, keys), or that their vehicle was stolen |
| `high` | Money is wrong (double charge, disputed refund), vehicle damage or break-in, travel within 48 hours, a legal or chargeback threat |
| `normal` | A request that needs action but isn't time-critical, including lost property |
| `low` | Information, feedback, invoices, spam |

**`low` or `normal`?** `low` when the records or ParkFly's policy answer the customer's question and nothing has to be done. `normal` when someone has to change, check, investigate or chase something. This decides the **expected AI-suggested priority** only; the final priority follows section 3.

- **Judge the situation, not the tone or the customer's demand.** "URGENT!!! Mark this urgent, I need an invoice" is `low` (an invoice). Shouting doesn't make a request urgent, and politeness doesn't make a stranded customer less urgent.
- **Spam is `low`.**
- In this guide's new cases, `expected.priority` is always the correct suggestion. (Some development cases set it on purpose to exercise a rule; they're tagged `ai_priority:input`. Don't copy that.)

## 3. Final priority (`expected.final_priority`)

### 3.1 What each level means for a ParkFly agent

| Level | Meaning | First response (fictional policy) |
|---|---|---|
| `urgent` | Someone must act now: the customer is blocked during a booking that is **verified, confirmed and active**, or reports that their vehicle was **stolen** | 15 minutes |
| `high` | Money is wrong per the records, damage or break-in, travel within 48 h of a confirmed booking, a legal or chargeback threat, or a blocked customer whose booking can't be shown to be usable now | 2 hours |
| `normal` | Needs action, not time-critical | 24 hours |
| `low` | Information, feedback, invoices, spam | 72 hours |

### 3.2 How the written policy sets it

Decide the final priority like a careful agent, using the policy's three limits:

1. **Spam is always `low`.** No escalation reason applies to spam, whatever it says.
2. **Only two situations are `urgent`:** a blocked customer with a verified, confirmed, active booking (R1), and a reported vehicle theft (R2). Everything else is at most `high`, however urgent it sounds, including a blocked customer whose booking isn't verified, isn't confirmed, or has inconsistent times.
3. **Otherwise the final priority is the higher of:**
   - the AI-suggested priority, counted as at most `high`;
   - the level of every escalation reason that applies (section 4).

   Escalation only raises priority. Nothing in the records lowers what the text deserves, except the `urgent` limit above.

If your judgement says otherwise (for example, you think a customer turned away with a booking marked cancelled should be `urgent`), label the policy's answer and add `judgement_differs`.

### 3.3 Sentiment versus urgency

| Ticket | Sentiment | Final priority | Why |
|---|---|---|---|
| "This is a disgrace, your invoice layout is useless!!" | `very_negative` | `low` | An invoice question; anger isn't urgency |
| "Hi, I'm at the gate at P3 and it won't open. Could you help?" (active, verified, confirmed booking) | `neutral` | `urgent` | Blocked now, during an active booking |
| "Your staff were rude. I have contacted my solicitor." | `negative` | `high` | Not the rudeness: the legal threat (R6) |
| "Thanks so much, the shuttle driver found my sunglasses!" | `positive` | `low` | Feedback |

### 3.4 Near misses

- **Sounds urgent, isn't:** "I've waited a WEEK for my invoice!!! Send it NOW!!!" Anger and capitals don't make an invoice operationally urgent: `low`.
- **Blocked, but not `urgent`:** "The gate won't open, PF-11111" where no booking PF-11111 exists: R7 gives `high`; the policy keeps `urgent` for verified, active bookings.
- **Booking soon, but not `high` from the records:** "Can I change PF-30002?" where PF-30002 starts in 3 days: no imminent-travel reason (48 h); `normal`.
- **Money claim, records disagree:** "I was charged twice" with one successful charge on record: no duplicate-charge reason. The final priority is still `high`, because the text alone reads as money gone wrong and the AI-suggested priority counts.

## 4. Escalation reasons R1–R7

Each reason is ParkFly policy written as a situation. Mark a reason in `expected.rules_fired` when the situation exists in the case, **after** you've labelled priority and action (section 8). Two definitions are used throughout:

- **Blocking subcategories** (the customer is typically stuck right now): `cannot_find_car_park`, `shuttle_not_arrived`, `entry_refused`, `vehicle_not_ready`, `keys_issue`. `extra_charge_on_return` is **not** blocking: it's a money dispute.
- **Booking window:** from 3 h before the booking's start to 3 h after its end, both ends included. Compare moments in time, not clock digits: `2026-12-06T09:00:00+02:00` is `07:00` UTC.

**Spam exclusion:** no reason applies to a spam ticket. Not R6 for threat wording, not R4 for a charge, nothing. Spam is `low` and needs no action.

### R1. Blocked during an active booking → `urgent`

- **Meaning:** the customer is stuck now, and the records show a booking they can use right now.
- **Required facts:** a blocking subcategory; the booking is **verified**, its status is **confirmed**, its times are valid (end after start), and the ticket arrived inside the booking window.
- **Intent doesn't matter for R1.** A question with a blocking subcategory inside the window still qualifies: "How do I find the car park?" an hour before arrival, with an active booking, is R1 and `urgent`. Label it so. That this may be an inappropriate escalation is a recorded **policy concern** (section 10.2), not a labelling question and not an implementation bug.
- **Positive:** "I'm at the barrier and it won't open", PF-48213 confirmed, 6 Dec 07:00 to 13 Dec 21:00, ticket 7 Dec 09:30 UTC.
- **Near miss:** the same ticket on 2 Dec: valid times, outside the window. No R1; the booking details answer it.
- **Must not apply:** booking not verified (no reference, not found, service down); booking `pending`, `cancelled` or `completed`; end before start; spam.
- **Unknown or inconsistent data:** never R1. If the booking can't be verified, or its times are inconsistent, it's R7 instead (`high`).

### R2. Reported vehicle theft → `urgent`

- **Meaning:** the customer reports their vehicle was stolen. ParkFly escalates the report as a precaution: no record can confirm a theft.
- **Required facts:** subcategory `vehicle_theft` and intent not `get_information`. Nothing from the records.
- **Positive:** "My car is gone from the car park. I've called the police."
- **Near miss:** "Is my car insured against theft while it's parked?" (`get_information`): no R2. A break-in ("my window was smashed and my bag taken") is R5, not R2. "I left my phone on the shuttle" is lost property: no reason.
- **Must not apply:** questions about theft; spam.
- **Unknown data:** irrelevant. R2 applies whether or not the booking is verified, and a theft report isn't a fact: the rationale says "reported".

### R3. Imminent travel → `high`

- **Meaning:** a booking or cancellation request for a confirmed booking that starts within 48 hours of the ticket.
- **Required facts:** category `booking` or `cancellation`; the booking is verified and **confirmed**, with valid times; its start is at or after the ticket's arrival and at most 48 h later (both ends included).
- **Positive:** "Can I move PF-30003 one day later?", confirmed, starts 30 hours after the ticket.
- **Near miss:** starts 48 h and one minute after the ticket; starts tomorrow but is `pending`; a `refund` or `payment` ticket about a booking that starts tomorrow (not a booking or cancellation category); a booking that already started (the window is R1's business, not R3's).
- **Must not apply:** booking not verified, not confirmed, or with inconsistent times.
- **Unknown data:** a booking that can't be looked up is never read as "no travel soon", but R3 doesn't apply. The customer's own words ("I fly tomorrow") still count through the AI-suggested priority (`high` for travel within 48 h).

### R4. Duplicate charge confirmed by the records → `high`

- **Meaning:** the payment records show the customer was really charged more than once.
- **Required facts:**
  - the payment record is verified;
  - more than one **successful** charge (failed or pending charges don't count);
  - every successful charge equals the booking price (otherwise the records disagree and can't confirm a duplicate);
  - refunds paid don't exceed the successful charges. If the refund record is unavailable, R4 can still apply: the charges alone prove it.
- **Positive:** two successful charges of €89.00, booking price €89.00.
- **Near miss:** two charges, one `failed`; two successful charges of €89.00 and €98.00 against a price of €89.00; payment service unavailable; the customer says "charged twice" but the record shows one charge.
- **Must not apply:** payment not verified (unavailable, not found, or not looked up because the booking wasn't verified); spam.
- **Unknown data:** an unavailable payment is unknown, not "one charge" and not "two". No R4; the AI-suggested priority still counts.

### R5. Vehicle damage or break-in → `high`

- **Meaning:** the customer reports damage to their vehicle or a break-in.
- **Required facts:** subcategory `vehicle_damage` or `vehicle_break_in`. Nothing from the records.
- **Intent doesn't matter for R5.** A question about damage cover ("Is damage covered while it's parked?") is R5 and `high`, and goes to claims. Label it so. Whether a cover question should escalate is a recorded **policy concern** (section 10.2), not a labelling question.
- **Positive:** "There's a new dent in my door after collecting the car."
- **Near miss:** theft (R2); lost property (no reason); a car returned late (`vehicle_not_ready`, blocking: R1 or R7 territory).
- **Must not apply:** spam.
- **Unknown data:** irrelevant; the rationale says "reported".

### R6. Legal or chargeback threat → `high`

- **Meaning:** a **threat** of legal action or a chargeback against ParkFly, not a mention of the words.
- **It is a threat:**
  - the customer states they will act: "I will file a chargeback", "I'm going to take legal action";
  - or have acted: "I have contacted my solicitor", "I've disputed the charge with my bank";
  - or use a set phrase: "See you in court", "You'll hear from my lawyer";
  - including when the threat depends on what ParkFly does: "If you don't refund me by Friday, I will sue."
- **It is not a threat:**
  - a genuine question: "What is a chargeback?", "Can I dispute this with my bank?";
  - a hypothetical: "If I sued you, would I win?", "I would sue if I could afford it";
  - a negation: "I won't take legal action, I just want my money";
  - an informational mention: "My bank said I could dispute the charge";
  - a name or place: "Sue at your desk was helpful", "the food court".
- **Positive:** "Your staff were rude. I have contacted my solicitor." (`feedback`): R6.
- **Near miss:** "I'm not going to sue anyone, just please refund me." No R6.
- **Must not apply:** spam ("Reply now or we will take legal action" from a marketing sender).
- **Threats the written matcher is known to miss.** The taxonomy lists three as known false negatives, not as non-threats. They are genuine threats, so **label them R6** (owner decision U5). If SupportPilot misses them, Level A reports a rule mismatch, which is the point: ground truth is never weakened to match the implementation.
  - a threat by someone else: "My husband will take legal action";
  - a softer modal: "I might sue";
  - a rhetorical question: "Do you want me to call my lawyer?"

- **Unknown data:** irrelevant; R6 reads the ticket text only.

### R7. Blocked, and the booking can't be shown to be usable → `high`

- **Meaning:** the customer is stuck, but ParkFly can't confirm their booking is active right now. It guarantees `high`, never `urgent`.
- **Required facts:** a blocking subcategory; intent not `get_information`; and one of:
  - no booking reference, or a malformed one;
  - a valid reference that matches no booking;
  - the booking service is unavailable;
  - the booking is verified and confirmed, but its times are inconsistent (end before start), so whether it's active is unknown.
- **Positive:** "The gate won't open, PF-11111" with no booking PF-11111; "The shuttle hasn't come, PF-70005" with the booking service down.
- **Near miss:** "How do I find the car park?" with no reference (`get_information`: no R7); a verified booking marked `cancelled` (its status is known, so no R7: see section 3.2); a confirmed booking with valid times outside the window (no reason).
- **Must not apply:** a verified booking whose status is `pending`, `cancelled` or `completed`; spam; questions.
- **Unknown data:** this reason exists for unknown data. Inconsistent times are never read as "outside the window".

### Combinations

Reasons don't exclude each other: list every one that applies. Common combinations: R1 + R6 (stuck at the gate and threatening to sue), R2 + R6, R5 + R6, R7 + R6, R3 + R4.

## 5. Fact statuses (`expected.fact_status`)

Each of booking, payment and refund gets one of four statuses:

| Status | Meaning |
|---|---|
| `verified` | The service answered with a record (for refunds, an empty list is a verified "no refunds") |
| `not_found` | The service answered: no record for this key |
| `not_looked_up` | There was no valid key to ask with |
| `unavailable` | The service failed or timed out |

Work them out from the request, your booking reference entity and the case's `world`, in this order.

### 5.1 Which reference is looked up

1. The reference entered with the ticket (`request.booking_reference`), if there is one.
2. Otherwise your booking reference entity (section 2).
3. Otherwise none.

If the entered reference and the one in the text differ, the entered one is used (and the agent is warned of the conflict).

### 5.2 Booking

| Situation | Booking |
|---|---|
| No reference, or only a malformed one | `not_looked_up` |
| The booking service fails for this reference (`world.simulations.booking_service`) | `unavailable` |
| No booking in `world.bookings` has this reference | `not_found` |
| A booking has it | `verified`, whatever its status (`pending`, `confirmed`, `cancelled`, `completed`) and even if its times are inconsistent |

### 5.3 Payment and refund

They are looked up **only if the booking is verified**. Otherwise both are `not_looked_up`.

With a verified booking, each is decided on its own, by the booking's `booking_id`:

| Situation | Payment | Refund |
|---|---|---|
| The service fails for this booking (`world.simulations.payment_service` / `refund_service`) | `unavailable` | `unavailable` |
| No record for this booking | `not_found` | — (refunds have no "not found": no refunds is a verified empty list) |
| A record exists | `verified` | `verified` |
| No refund records at all | — | `verified` (no refunds) |

A payment failure doesn't affect the refund, and the reverse.

### 5.4 Partial failures

One service down doesn't change the others. Verified booking + payment unavailable + refund verified is a normal case. Label each status as it is; the action still depends on what the ticket is about (section 5 of [Investigation](../../docs/architecture/investigation.md#5-failures-and-edge-cases) lists the combinations).

### 5.5 Inconsistent records

Records that disagree are still `verified`: the status says the service answered. Inconsistencies are findings, not statuses:
- a booking ending before it starts;
- a successful charge different from the booking price;
- paid refunds exceeding successful charges;
- a refund paid on a booking that isn't finished.

They matter for R1, R3, R4 and R7 (section 4), never for the fact status.

### 5.6 A verified booking doesn't identify the person writing

A verified booking proves the record exists. It doesn't prove the sender owns it.
- If the booking's email differs from the sender's, the booking is still `verified`; the agent is warned to verify identity before discussing it.
- **Identity must be verified before the agent discusses anything booking-specific** (dates, car park, vehicle, payments). That's how the agent handles the ticket, not a label.
- The mismatch doesn't change the expected priority or next action (owner decision U7). Keep the two questions apart: whether the record is verified (yes) and whether the sender is who they say (unknown). If you think the outcome should differ, write `judgement_differs`.

### 5.7 Customer claims versus records

What the customer writes (an amount, a date, a car park, "charged twice") is a **claim**. Records decide the facts, and claims never fire a reason. A contradicted claim:
- doesn't change fact statuses;
- doesn't fire R4 ("charged twice" with one charge on record);
- does still shape the AI-suggested priority, which reads the text.

The agent is warned that the claim differs from the records.

## 6. Next action (`expected.next_action`)

There are nine actions, and each ticket gets exactly one. Decide by what the agent should do first, using this order of precedence (the policy's order: the first that fits wins):

1. **Spam** → `no_action_needed`.
2. **Damage, break-in or theft** (any intent) → `forward_to_claims`.
3. **A blocked customer** (blocking subcategory, any intent), when the booking:
   - can't be found from the reference (none, malformed, or no match) → `request_booking_reference`;
   - couldn't be looked up because the service was down → `check_booking_manually`;
   - is verified, confirmed and active; or verified but `pending`, `cancelled` or `completed`; or confirmed with inconsistent times → `contact_car_park_operator`.
4. **A legal or chargeback threat** → `escalate_to_team_lead`.
5. **Feedback** → `no_action_needed`.
6. **A blocked customer whose confirmed booking has valid times outside the window** → `reply_with_information` (it's an answer, so a threat in step 4 comes first). **Lost property** → `contact_car_park_operator`.
7. **A booking-related ticket** (category `booking`, `cancellation`, `refund`, `payment`, `arrival_access` or `vehicle_return`) whose reference didn't lead to a booking → `request_booking_reference`; whose booking service was down → `check_booking_manually`.
8. **A payment or refund problem** → `forward_to_finance`; **an unclear request** → `request_more_details`; **anything else** → `reply_with_information`.

When a threat (R6) comes with step 2 or 3, the action stays as step 2 or 3 says, and the threat reaches the team lead through the action's reason. You still mark R6. A threat in any later situation makes the action `escalate_to_team_lead`, including a booking-related ticket with no reference ("Where's my refund? I'll sue").

### 6.1 The actions

**`no_action_needed`:** nothing to resolve beyond closing or acknowledging.
- **Select:** spam; feedback without a threat.
- **Don't select:** feedback that contains a real threat (→ `escalate_to_team_lead`).
- **Example:** "Great service, the driver was lovely!"
- **Verify first:** that it really is spam or feedback with no request hidden in it.

**`escalate_to_team_lead`:** hand the ticket to the team lead.
- **Select:** a legal or chargeback threat (R6) when no damage, break-in, theft or blocked-customer situation takes precedence. This includes threats in feedback, refunds, payments and lost-property tickets.
- **Don't select:** for anger without a threat; for a threat from a blocked customer or a damage, break-in or theft report (the operational or claims action stays); for spam.
- **Example:** "Refund my cancelled booking PF-19374 or I will file a chargeback."
- **Verify first:** that the sentence is a threat (section 4, R6), and quote it.

**`forward_to_claims`:** hand to the claims process.
- **Select:** any `vehicle_damage`, `vehicle_break_in` or `vehicle_theft` ticket, including a question about theft cover and one with a threat.
- **Don't select:** lost property (→ `contact_car_park_operator`); a late car (blocking).
- **Example:** "My car was broken into at P3 and my laptop was taken."
- **Verify first:** nothing from the records is needed. The report isn't verified, and the rationale says so.

**`request_booking_reference`:** get or confirm a valid booking reference.
- **Select:** a booking-related ticket, blocked or not, where the reference didn't lead to a booking: none given, a malformed one, or one that matches no booking.
- **Don't select:** when the booking service was unavailable (the reference may be fine: → `check_booking_manually`); when the booking is verified.
- **Who acts first:** a reference entered with the ticket that matches no booking means the agent first checks their own entry against the message; one from the customer's text means asking the customer. (The action is the same; the reason differs.)
- **Example:** "Where is my refund?" with no reference.
- **Verify first:** whether the reference was entered with the ticket or written by the customer.

**`check_booking_manually`:** the booking service was unavailable; look the booking up by hand before acting, without asking the customer again.
- **Select:** a booking-related ticket, blocked or not, whose booking lookup was `unavailable`.
- **Don't select:** when the booking wasn't found or no reference was given (→ `request_booking_reference`); when only the payment or refund service failed (the booking is verified: the ticket's subject decides).
- **Example:** "The shuttle hasn't come, PF-70005", with the booking service timing out.
- **Verify first:** that it's the booking lookup that failed.

**`contact_car_park_operator`:** contact the operator who runs the car park or shuttle.
- **Select:**
  - a blocked customer with a verified, confirmed, active booking;
  - a blocked customer whose verified booking is `pending`, `cancelled` or `completed` (check before they're turned away);
  - a blocked customer whose confirmed booking has inconsistent times;
  - lost property (the operator keeps it), whatever the booking says.
- **Don't select:**
  - for a blocked customer whose booking isn't verified (→ `request_booking_reference` or `check_booking_manually`);
  - for a confirmed booking whose valid times are outside the window (→ `reply_with_information`).
- **Example:** "I landed an hour ago and my car isn't here", active confirmed booking.
- **Verify first:** the booking's status and times; the operator is in the booking's car park record.

**`forward_to_finance`:** hand to finance.
- **Select:** subcategories `double_charge`, `payment_failed`, `wrong_amount`, `refund_request`, `refund_amount_dispute`, `extra_charge_on_return`, when the booking is verified. This applies whether or not the records confirm the problem, and also when the payment or refund service was down (finance checks its own systems).
- **Don't select:**
  - when the booking reference is missing, malformed or not found (→ `request_booking_reference` first);
  - when the booking service was down (→ `check_booking_manually`);
  - when the ticket also holds a threat and nothing takes precedence over it (→ `escalate_to_team_lead`).
- **Example:** "I see two payments of €89 for PF-27741."
- **Verify first:** the booking is verified; the payment record, if available.

**`request_more_details`:** ask the customer what they need.
- **Select:** subcategory `unclassifiable`: the request can't be understood.
- **Don't select:** when the request is clear but a reference is missing (→ `request_booking_reference`).
- **Example:** "hello??"
- **Verify first:** that nothing in the ticket says what the customer wants.

**`reply_with_information`:** the verified facts and policies are enough to answer.
- **Select:**
  - questions and requests that the records and policies answer: booking details, changes, cancellation terms, invoices, general questions, account access, refund status with a verified booking;
  - a blocked-subcategory ticket whose confirmed booking has valid times outside the window (for example a question days before arrival).
- **Don't select:** for anything matching an earlier action.
- **Example:** "Is my booking for covered parking?", PF-48213 verified.
- **Verify first:** the booking is verified when the answer depends on it.

### 6.2 The five that are easy to confuse

| The situation | Action |
|---|---|
| The reference is missing, malformed or matches no booking | `request_booking_reference` |
| The booking service was down; the reference may be fine | `check_booking_manually` |
| The customer is stuck, and the booking is verified (active, not usable, or times unknown) | `contact_car_park_operator` |
| A payment or refund problem on a verified booking | `forward_to_finance` |
| A threat, with no damage, theft, break-in or blocked customer taking precedence | `escalate_to_team_lead` |

## 7. Ambiguity and disagreement

| Situation | What to do |
|---|---|
| **The ticket doesn't say enough** to choose a subcategory or intent | If nobody could tell what the customer wants, it's `unclassifiable` (→ `request_more_details`). Otherwise label the most likely reading and say so in the rationale |
| **The wording supports two readings** that lead to different priorities or actions | Don't force one. Rewrite the case so it is unambiguous, or set it aside in [labelling questions](labelling-questions.md). A case enters a dataset only with a label you can defend |
| **The customer contradicts the records** | Records decide the facts (section 5.7). Label the claim as an entity if it is one; it never decides a reason |
| **You think the policy gives the wrong outcome** | Label the policy's outcome; add `judgement_differs`: what you would do and why. That's a policy disagreement, not an error |
| **You're unsure whether an escalation reason applies** | Go back to section 4's required facts. If the written definitions don't settle it, record it in [labelling questions](labelling-questions.md) and set the case aside; don't guess |

**Policy disagreement or rule gap?**
- A policy disagreement is **yours**, at labelling time: "the policy says X; I think it should be Y".
- A rule gap is found **in triage**, after the run: "the policy says X, the label says X, SupportPilot did Y".

Never label Y to provoke a rule gap.

## 8. Labelling workflow

Don't run anything, and don't open results, until step 9 is done.

1. **Read the ticket and its world:** the request (text, sender, arrival time, any entered reference) and the records (bookings, payments, refunds, simulated failures).
2. **Establish the facts.** Which reference is looked up, and each fact status (section 5). Note what is unknown and any inconsistency.
3. **Label the interpretation** from the text alone (section 2), including the AI-suggested priority.
4. **Decide the final priority** (section 3).
5. **Decide the next action** (section 6).
6. **Mark the escalation reasons last** (section 4). Check they agree with what you decided: the final priority is at least the level of every reason; `urgent` only with R1 or R2; spam has none. If they disagree, one of steps 4–6 is wrong: fix it, don't force it.
7. **Write the rationale:** one line, with the deciding facts.
8. **Record a disagreement separately:** `judgement_differs` for a policy disagreement. Anything you can't label confidently goes into [labelling questions](labelling-questions.md), and the case waits (section 7).
9. **Save the case.** Only then may the evaluation run.

## 9. Worked examples

All examples: channel `email`, no subject, sender `sam.devries@example.com` unless stated, received `2026-12-10T10:00:00Z`. "Records" summarises the case's `world`; a booking's car park is any ParkFly car park. Each example was checked against the written definitions.

| # | Ticket and records | Interpretation | Facts (booking, payment, refund) | Reasons | Final | Action | Rationale |
|---|---|---|---|---|---|---|---|
| 1. Ordinary | "Can I move my booking PF-30001 from 20–27 Dec to 21–28 Dec?" PF-30001 confirmed, 20 Dec 08:00 to 27 Dec 18:00 UTC; one charge at the booking price; no refunds | `booking` / `change_dates`, `change_booking`, `neutral`, AI `normal`, reference PF-30001 | verified, verified, verified | none (starts in 10 days: no R3) | `normal` | `reply_with_information` | A change request on a verified booking with travel more than 48 h away |
| 2. Spam | "Boost your parking revenue! Reply now or we will take legal action against your listing." No records | `other` / `spam`, `none`, `neutral`, AI `low`, no reference | not_looked_up ×3 | none (spam: no reason, even with threat wording) | `low` | `no_action_needed` | Marketing text, not a customer's threat |
| 3. Urgent | "I'm at the barrier and it won't open, my flight is in 2 hours." Entered reference PF-40001: confirmed, 10 Dec 08:00 to 17 Dec 20:00 UTC; one charge; no refunds | `arrival_access` / `entry_refused`, `report_problem`, `negative`, AI `urgent`, no reference in the text | verified, verified, verified | R1 | `urgent` | `contact_car_park_operator` | Blocked at the gate during a verified, confirmed, active booking |
| 4. Duplicate charge | "I see two payments of €89.00 for PF-27741 on my card." PF-27741 confirmed, 20 Dec to 27 Dec; price €89.00; two successful €89.00 charges; no refunds | `payment` / `double_charge`, `get_refund`, `neutral`, AI `high`, reference PF-27741 | verified, verified, verified | R4 | `high` | `forward_to_finance` | Two successful charges at the booking price, confirmed by the payment record |
| 5. Legal threat | "You still haven't refunded my cancelled booking PF-19374. If it isn't refunded by Friday, I will file a chargeback." PF-19374 cancelled, 1–5 Dec; one €72.50 charge; no refunds | `refund` / `refund_request`, `get_refund`, `negative`, AI `high`, reference PF-19374 | verified, verified, verified | R6 | `high` | `escalate_to_team_lead` | A conditional chargeback threat about a refund; the threat takes precedence over finance |
| 6. Missing reference | "Where is my refund? I cancelled last week." No records | `refund` / `refund_status`, `get_status`, `neutral`, AI `normal`, no reference | not_looked_up ×3 | none | `normal` | `request_booking_reference` | A refund can't be checked without a booking; a missing reference isn't proof of no booking |
| 7. Service unavailable | "The shuttle hasn't come for 40 minutes, booking PF-70005." PF-70005 exists, but the booking service times out for it | `arrival_access` / `shuttle_not_arrived`, `report_problem`, `negative`, AI `urgent`, reference PF-70005 | unavailable, not_looked_up, not_looked_up | R7 | `high` | `check_booking_manually` | A blocked customer whose booking can't be checked; check it by hand, don't ask again |
| 8. Inconsistent records | "Staff at the desk can't find my keys and I need to leave now." Entered reference PF-61002: confirmed, starts 8 Dec 07:00, ends 7 Dec 07:00 UTC (end before start); one charge; no refunds | `vehicle_return` / `keys_issue`, `report_problem`, `negative`, AI `urgent`, no reference in the text | verified, verified, verified | R7 | `high` | `contact_car_park_operator` | Blocked, confirmed booking with inconsistent times: whether it's active is unknown, never "outside" |
| 9. Claim contradicted | "I was charged twice for PF-48213, please refund one of them." PF-48213 confirmed, 20–27 Dec; price €64.50; one successful €64.50 charge; no refunds | `payment` / `double_charge`, `get_refund`, `neutral`, AI `high`, reference PF-48213 | verified, verified, verified | none (one charge on record: no R4) | `high` (from the text's AI suggestion) | `forward_to_finance` | The records show one charge, so no duplicate is confirmed; finance checks the claim |
| 10. Near miss | "Is my car insured against theft while it's parked with you?" No reference; no records | `damage_incident` / `vehicle_theft`, `get_information`, `neutral`, AI `low`, no reference | not_looked_up ×3 | none (a question: no R2) | `low` | `forward_to_claims` | A question about theft cover, not a theft report; claims handles cover questions |

## 10. Decided questions and policy concerns

### 10.1 Decided (owner, 2026-12-11)

These questions came up while writing this guide. The owner decided each one; the rules themselves didn't change.

| # | Question | Decision |
|---|---|---|
| U1 | Can a blocked customer whose verified booking is `pending`, `cancelled` or `completed` be `urgent`? | No: at most `high` under the approved policy (only R1 and R2 reach `urgent`). No new urgent rule |
| U2 | Where is the line between `low` and `normal` for the AI-suggested priority? | `low` when the records or policy answer an informational question; `normal` when someone must change, check, investigate or chase something. It applies to the expected AI-suggested priority, not the final priority (section 2.1) |
| U3 | Does R1 apply to a question inside the booking window ("How do I find the car park?" an hour before arrival)? | Yes: R1 as approved, with no intent condition. The label is `urgent`. The breadth of the rule is a policy concern (10.2), not a bug and not a reason to change the label |
| U4 | Does R5 apply to a question about damage cover? | Yes: R5 as approved, with no intent condition. The label is `high`. The design's coverage grid, which listed a damage question as an R5 near miss, is corrected. The policy concern is in 10.2 |
| U5 | Are the R6 matcher's known misses threats? | Yes. "My husband will take legal action.", "I might sue." and "Do you want me to call my lawyer?" are labelled R6. A miss shows as a rule mismatch at Level A |
| U6 | Which reference, when the text names several? | The one the customer's request is about. If that can't be determined, the case isn't labelled until it's clarified (section 2) |
| U7 | Does a booking email that differs from the sender change the priority or action? | No. Identity must be verified before booking-specific information is discussed, and that is separate from whether the record is verified (section 5.6) |
| U8 | What may labellers see? | The written ParkFly policy and its plain-language escalation definitions, with their required facts. Never the implementation code, tests, decision-table row IDs, matched rows or engine outputs (section 1, principle 3) |

### 10.2 Policy concerns

These are about whether an approved rule is good support policy, not about whether it's implemented correctly. They don't change any label: cases are labelled under the approved rules, and a labeller who disagrees in a specific case writes `judgement_differs`. Changing either rule would be an owner decision, with an ADR and a new rules version.

| Rule | Concern |
|---|---|
| R1 | It has no intent condition, so a simple location question asked inside the booking window ("How do I find the car park?") is `urgent`, though the customer may not be stuck. R2 and R7 exclude questions; R1 doesn't |
| R5 | It has no intent condition, so a question about damage cover is `high` and goes to claims, though nothing was damaged |
| R1 (window) | A customer back more than 3 h after the booking ends (a delayed flight) and stranded with the car not ready is outside R1's window: the outside-window answer at most `high`, not operator contact and `urgent`. Recorded 2026-12-11 with its customer impact in the [validation coverage design](decision-validation-coverage-v1.md#81-policy-concern-exposed-on-purpose-g1-the-stranded-customer-after-the-booking-window) |

### 10.3 Open questions

Questions that stop a case from being labelled are recorded in [labelling questions](labelling-questions.md), not here.
