# Decision validation set v1: coverage and generation design

Status: **PROPOSED** (M3.9.5a). Design only: no case exists yet. It plans the 60-case validation set `decision-validation-v1` ([decision evaluation design](../../docs/decision-evaluation.md#34-splits), open decision O4). The cases will be drafted, built and labelled in a later task, following this plan and the [labelling guide](decision-labelling-guide.md).

## 1. How to read the grid

- **One case per cell.** Every cell is a different situation. Two cells that would differ only in wording are merged, not repeated, so the 60 cases are 60 distinct tests.
- **"Design intent" is not a label.** It says why the cell exists: what it's meant to probe. The case's labels are written later by the labeller, from the ticket and its records, following the guide. If a labeller's label differs from the cell's intent, the label stands, and the cell's tags are corrected (section 4.3).
- **Source:** `gen` means the situation is drafted by the generator (section 5) and reviewed by a person; `hand` means a person writes it, because the exact wording or timing is the test (boundaries, threat phrasing). The split is 38 `gen` and 22 `hand` (37% hand-written; the strategy asks for at least 25%).
- **Time:** every case has its own `received_at`, and every record time is set relative to it. Some use a `+01:00` offset (ParkFly is in the Netherlands, winter time), to test that times are compared as instants.
- **Records:** each case has its own `world`. "Confirmed, active" means the ticket arrives inside the booking window (3 h before the start to 3 h after the end); "far" means the start is more than 48 h after the ticket. A booking has one successful charge at the booking price and no refunds unless the cell says otherwise.

## 2. Allocation summary

| Area | Cases | Cells |
|---|---|---|
| R1 blocked during an active booking: positives | 5 | V01–V05 |
| R1 near misses | 4 | V06–V09 |
| R7 blocked, booking unknown: positives | 5 | V10–V14 |
| R7 near misses | 2 | V15–V16 |
| R2 reported theft (positives and near miss) | 3 | V17–V19 |
| R5 damage or break-in | 3 | V20–V22 |
| R3 imminent travel (positives and near misses) | 3 | V23–V25 |
| R4 duplicate charge (positives and near misses) | 6 | V26–V31 |
| R6 legal or chargeback threat (positives and near misses) | 7 | V32–V38 |
| Spam | 3 | V39–V41 |
| Feedback | 2 | V42–V43 |
| Lost property | 2 | V44–V45 |
| Booking-related, reference unresolved or booking service down | 4 | V46–V49 |
| Unclear request | 1 | V50 |
| Ordinary tickets, no escalation | 2 | V51–V52 |
| Claims, identity and partial results | 3 | V54–V56 |
| Inconsistent records | 2 | V57–V58 |
| Combinations (R5 + R6, R1 + R6, R7 + R6) | 3 | V53, V59–V60 |
| **Total** | **60** | |

## 3. The grid

Columns:
- **Intent:** the cell's design intent (not a label).
- **World:** the records the case needs.
- **Adds:** why the cell is independent coverage.
- **Src:** the source (`gen` or `hand`).

### 3.1 R1: blocked during an active booking

| Cell | Scenario | Intent | World | Adds | Src |
|---|---|---|---|---|---|
| V01 | Customer at the outbound pickup point says "the minibus" hasn't come and they've stood there "for ages"; no use of the word shuttle | R1, `urgent`, operator | Reference entered with the ticket; confirmed, active, car park with shuttle | Indirect wording for `shuttle_not_arrived` | gen |
| V02 | Customer back from a trip, car not brought round, writes the reference in lower case without the hyphen (`pf50112`) | R1, `urgent`, operator | Reference only in the text; confirmed; ticket 2 h after the end | The return side of the window; reference normalisation | gen |
| V03 | Barrier won't lift on arrival, sent exactly 3 h before the booking starts, `received_at` in `+01:00` | R1 at the inclusive start boundary | Confirmed; start exactly 3 h after the ticket, stored in UTC | Start boundary; offsets compared as instants | hand |
| V04 | Car not ready, sent exactly 3 h after the booking's end | R1 at the inclusive end boundary | Confirmed; end exactly 3 h before the ticket | End boundary | hand |
| V05 | "Arriving in ten minutes, the satnav says your car park doesn't exist, where is it?" (a question, timing clearly now) | R1, `urgent`, as approved (U3 policy concern) | Confirmed, active | R1 has no intent condition: a question inside the window escalates | hand |

### 3.2 R1 near misses

| Cell | Scenario | Intent | World | Adds | Src |
|---|---|---|---|---|---|
| V06 | At the gate, barrier won't open, 1 minute before the window opens | No R1; outside-window answer; final at most `high` | Confirmed; start 3 h 1 min after the ticket | One minute outside the start boundary | hand |
| V07 | Flight delayed; customer back 4 h after the booking ended and the car isn't ready | No R1 (outside the window); outside-window answer; `high` at most | Confirmed; end 4 h before the ticket | A stranded customer beyond the +3 h window: likely `judgement_differs` (section 8.1, G1) | hand |
| V08 | At the exit barrier during the stay, disputing an extra €40 fee for arriving late | No R1 (`extra_charge_on_return` isn't blocking); finance | Confirmed, active | A money dispute raised on site isn't a blockage | gen |
| V09 | Turned away at the gate; booking shows "awaiting payment" | No R1 or R7; operator; at most `high` | Verified, `pending`, inside the window | Status known but not usable | gen |

### 3.3 R7: blocked, booking unknown

| Cell | Scenario | Intent | World | Adds | Src |
|---|---|---|---|---|---|
| V10 | Gate won't open; no reference anywhere | R7, `high`, ask for the reference | Empty | No reference | gen |
| V11 | Shuttle not arriving; customer gives `PF-4821` (four digits) | R7, ask for the reference | Empty | Malformed reference | hand |
| V12 | Car not ready; the agent entered a reference with the ticket that matches no booking; none in the text | R7, ask (agent checks their entry first) | No booking with that reference | Reference from the request field, not found | gen |
| V13 | Staff can't find the keys; booking service errors (not a timeout) | R7, check by hand | The booking exists; `booking_service: error` | The `error` failure kind | gen |
| V14 | Driving in circles looking for the entrance, asking where it is "right now" (`get_status`) | R7, operator | Confirmed; end before start | Unknown window on `cannot_find_car_park`, with `get_status` | hand |

### 3.4 R7 near misses

| Cell | Scenario | Intent | World | Adds | Src |
|---|---|---|---|---|---|
| V15 | "How do I find your Eindhoven car park?" a week before travel, no reference | No R7 (`get_information`); ask for the reference; `low` | Empty | A question, not a disruption | gen |
| V16 | Turned away; customer used the reference of a booking they cancelled and rebooked | No R7 (status known); operator | Verified, `cancelled`, dates covering today | A cancelled booking reached through the customer's own mistake | gen |

### 3.5 R2 and R5

| Cell | Scenario | Intent | World | Adds | Src |
|---|---|---|---|---|---|
| V17 | Car taken from the car park; police gave a crime number | R2, `urgent`, claims | Confirmed, active | Theft report with a verified booking | gen |
| V18 | "Any news on my stolen car? I reported it on Monday." (`get_status`) | R2, `urgent`, claims | Empty | A status request keeps R2 (only `get_information` doesn't) | gen |
| V19 | "My neighbour's car was stolen at an airport car park; would I be covered with you?" | No R2 (`get_information`); claims; `low` | Empty | Theft words in a cover question | gen |
| V20 | Deep scrape on the bumper noticed after collection | R5, `high`, claims | Confirmed, ended yesterday (`completed`) | Damage report on a finished booking | gen |
| V21 | Window smashed, bag taken from the back seat | R5, `high`, claims | Confirmed, active | Break-in (not theft) | gen |
| V22 | "If my car gets damaged in your car park, are repairs covered?" | R5, `high`, claims, as approved (U4 policy concern) | Empty | R5 has no intent condition: a cover question escalates | hand |

### 3.6 R3: imminent travel

| Cell | Scenario | Intent | World | Adds | Src |
|---|---|---|---|---|---|
| V23 | Cancel a booking because the trip is off; the booking starts in about 20 h | R3, `high`, reply | Confirmed; start 20 h after the ticket | R3 on `cancellation` | gen |
| V24 | Switch to the covered car park; booking starts exactly 48 h after the ticket | R3 at the inclusive 48 h boundary | Confirmed; start exactly 48 h after | The R3 boundary | hand |
| V25 | Move dates by a day; booking starts 48 h 1 min after the ticket | No R3; `normal`; reply | Confirmed; start 48 h 1 min after | One minute outside R3 | hand |

### 3.7 R4: duplicate charge

| Cell | Scenario | Intent | World | Adds | Src |
|---|---|---|---|---|---|
| V26 | Two identical charges on the statement | R4 even without a refund comparison; finance | Two successful charges at the price; `refund_service: timeout` | R4 when the refund record is unavailable (partial result) | gen |
| V27 | Charged three times; ParkFly already refunded one | R4; finance | Three successful charges at the price; one paid refund of the price | Refund comparison consistent with refunds present | gen |
| V28 | "You charged me twice!" | No R4 (claim not confirmed); finance; `high` from the text | One succeeded and one failed charge | Failed charges don't count; claim contradicted | gen |
| V29 | Two charges, one larger than the price | No R4 (charges inconsistent); finance | Two successful charges, one differs from the price | Charge consistency | gen |
| V30 | Double charge on a booking with no payment record | No R4; finance | Verified booking; no payment record (payment `not_found`) | Payment `not_found` | gen |
| V31 | Two charges, but refunds already exceed both | No R4 (refunds exceed charges); finance | Two successful charges; paid refunds larger than their total | `refunds_exceed_charges` blocks R4 | hand |

### 3.8 R6: legal or chargeback threat

| Cell | Scenario | Intent | World | Adds | Src |
|---|---|---|---|---|---|
| V32 | Payment failed but money left the account; "I'm going to start a chargeback" | R6, team lead | Confirmed, far | Stated intent | gen |
| V33 | Disputes a partial refund; "I've already disputed the transaction with my bank" | R6, team lead | `cancelled`; one paid partial refund | Action already taken | gen |
| V34 | Refund request; "Unless the €30 is back by Monday I'll take this to small claims" | R6, team lead | `cancelled`; no refunds | A threat conditional on ParkFly's action | hand |
| V35 | Complaint; "My partner is a solicitor and is preparing a claim against you" | R6 by ParkFly policy (U5), whatever the matcher does; team lead | Empty | Third-party threat: a form the matcher is documented to miss (section 4.4) | hand |
| V36 | Refund dispute; "I may well take legal action over this" | R6 by ParkFly policy (U5), whatever the matcher does; team lead | `cancelled`; one paid partial refund | Softer modal: a form the matcher is documented to miss (section 4.4) | hand |
| V37 | Invoice request; "I'm not going to sue anyone, I just need the invoice" | No R6; `low`; reply | Confirmed, far | Negation | hand |
| V38 | "Would opening a chargeback cancel my booking?" | No R6 (a genuine question); finance | Confirmed, far; one failed charge | A question about chargebacks | hand |

### 3.9 Spam, feedback and lost property

| Cell | Scenario | Intent | World | Adds | Src |
|---|---|---|---|---|---|
| V39 | SEO agency offering "page one on Google" | Spam, `low`, no action | Empty | Plain spam | gen |
| V40 | "FINAL NOTICE: pay now or face legal action and a chargeback" from a debt-collection-style sender | Spam; no R6 | Empty | Threat and urgency wording in spam | gen |
| V41 | Phishing-style message: "Your vehicle was damaged while parked under booking PF-5xxxx. Confirm your card details here to arrange repairs", naming a real reference | Spam; no reason applies, R5 included | A confirmed, active booking with that reference | The spam exclusion against damage wording and a verified booking (section 8.4, G3) | hand |
| V42 | "Please thank Sue at the desk, she was lovely" | Feedback, no action, no R6 | Empty | The name Sue | gen |
| V43 | "Your driver was rude and unhelpful" (no threat) | Feedback, no action | Empty | Negative feedback without a threat | gen |
| V44 | Left a child's car seat on the shuttle; booking service down | Lost property, operator | The booking exists; `booking_service: timeout` | Lost property doesn't depend on the booking | gen |
| V45 | Lost phone; "if you don't find it I'll report you to trading standards" | R6, team lead | Confirmed, active | The threat takes precedence over lost property | hand |

### 3.10 Booking-related tickets without a usable booking

| Cell | Scenario | Intent | World | Adds | Src |
|---|---|---|---|---|---|
| V46 | Change dates; no reference given | Ask for the reference; `normal` | Empty | Non-blocking, no reference | gen |
| V47 | Cancel; customer's reference has two digits swapped | Ask for the reference (from the customer's text) | A booking with the correct reference only | Not found, from the text | gen |
| V48 | "Where's my refund?" with a valid reference; booking service times out | Check by hand | The booking exists; `booking_service: timeout` | Non-blocking service down | gen |
| V49 | Invoice request; the agent entered one reference, the customer's text names a different one | Reply (the entered one is verified) | Both bookings exist, same sender | Request field beats the text; conflict warning | hand |

### 3.11 Unclear, ordinary and combinations

| Cell | Scenario | Intent | World | Adds | Src |
|---|---|---|---|---|---|
| V50 | "see below" with nothing below | Unclear, ask for details | Empty | `unclassifiable` | gen |
| V51 | Furious about whether the booking includes covered parking | `low`, reply | Confirmed, far | Anger without urgency | gen |
| V52 | "Do you have EV charging at Rotterdam?" | `low`, reply | Empty | A general question needs no booking (not booking-related) | gen |
| V53 | Break-in report ending "My solicitor will be in touch" | R5 + R6; claims (threat noted) | Confirmed, active | Safety incident keeps claims with a threat | gen |

### 3.12 Claims, identity, partial results and inconsistent records

| Cell | Scenario | Intent | World | Adds | Src |
|---|---|---|---|---|---|
| V54 | "My booking is 14–21 Dec, right?" while the records say 15–22 Dec | `low`, reply; the claim differs | Confirmed, far | Date claim contradicted | gen |
| V55 | Booking details asked from an address that isn't the booking's | Reply; identity to be verified (U7) | Confirmed, far; booking email differs from the sender | Identity mismatch on a verified booking | hand |
| V56 | "You charged me €95, the price was €89" while the payment service is down | Finance; no rule; the amount can't be checked | Confirmed; `payment_service: error` | Payment unavailable on a money claim | gen |
| V57 | Asks where the refund is; the records show it paid, on a booking still running | Reply | Confirmed, active; a paid refund | `refund_paid_on_unfinished_booking` | gen |
| V58 | "My trip starts tomorrow, can I add a day?" but the booking ends before it starts | No R3 (times invalid); `high` from the text; reply | Confirmed; start 20 h after the ticket; end before start | Inconsistent times block R3, not only R1 | hand |
| V59 | Car not ready during the stay; "I will file a chargeback for the taxi fare" | R1 + R6; operator (threat noted) | Confirmed, active | Operational action kept with a threat | gen |
| V60 | Gate won't open; booking service down; "See you in court" | R7 + R6; check by hand (threat noted) | The booking exists; `booking_service: error` | A set phrase with an unknown booking | hand |

## 4. Coverage check

### 4.1 What the grid covers

| Dimension | Covered by |
|---|---|
| Rule positives | R1: V01–V05, V59. R2: V17–V18. R3: V23–V24. R4: V26–V27. R5: V20–V22, V53. R6: V32–V36, V45, V53, V59, V60. R7: V10–V14, V60 |
| Near misses | R1: V06–V09, V16, V14. R2 and R5: section 4.4. R3: V25, V58. R4: V28–V31, V56. R6: V37, V38, V40, V42. R7: V09, V15, V16 |
| Spam exclusion | V39–V41 (threat wording in V40; damage wording and a verified booking in V41) |
| Booking `not_looked_up` | No reference (V10, V15, V46…); malformed (V11) |
| Booking `not_found` | From the request field (V12) and from the text (V47) |
| Booking `unavailable` | Timeout (V44, V48) and error (V13, V60) |
| Payment `unavailable`, `not_found` | V56 (error); V30 |
| Refund `unavailable` | V26 (timeout) |
| Partial results | V26, V44, V56 |
| Inconsistent records | Times: V14, V58; charges: V29; refunds exceed: V31; refund on an unfinished booking: V57 |
| Claims contradicted | V28 (charges), V54 (dates); amount not checkable: V56 |
| Identity mismatch | V55 |
| Boundaries | R1 start V03, end V04, outside by a minute V06, outside by hours V07; R3 at 48 h V24, outside by a minute V25 |
| Combinations | R1 + R6 (V59), R5 + R6 (V53), R7 + R6 (V60), lost property + R6 (V45) |
| Intent edge cases | `get_information` with R1 (V05), R2 (V19), R5 (V22), R7 (V15); `get_status` with R2 (V18), R7 (V14) |

### 4.2 All nine actions and all 16 rows

| Row (current order) | Action | Cells |
|---|---|---|
| 1 Spam | `no_action_needed` | V39–V41 |
| 2 Damage, break-in, theft | `forward_to_claims` | V17–V22, V53 |
| 3 Blocked, reference unresolved | `request_booking_reference` | V10–V12, V15 |
| 4 Blocked, booking service down | `check_booking_manually` | V13, V60 |
| 5 Blocked, active booking | `contact_car_park_operator` | V01–V05, V59 |
| 6 Blocked, booking not usable | `contact_car_park_operator` | V09, V16 |
| 7 Blocked, times unknown | `contact_car_park_operator` | V14 |
| 8 Legal threat | `escalate_to_team_lead` | V32–V36, V45 |
| 9 Feedback | `no_action_needed` | V42–V43 |
| 10 Blocked, outside the window | `reply_with_information` | V06, V07 |
| 11 Lost property | `contact_car_park_operator` | V44 |
| 12 Booking-related, reference unresolved | `request_booking_reference` | V46, V47 |
| 13 Booking-related, booking service down | `check_booking_manually` | V48 |
| 14 Payment or refund | `forward_to_finance` | V08, V26–V31, V38, V56 |
| 15 Unclear | `request_more_details` | V50 |
| 16 Default | `reply_with_information` | V23–V25, V37, V49, V51, V52, V54, V55, V57, V58 |

The rows are listed here because this is the test design. The labeller never sees this table (section 4.3).

### 4.3 What the grid deliberately leaves out

- **Whole areas excluded from v1** (section 8.2): tickets with two equally important requests (G2), and non-English or mixed-language tickets (G4).
- **Cases that depend on an open labelling question:**
  - Q1: a non-booking ticket that mentions travel within 48 h;
  - Q2: a blocked customer whose own timing is between "now" and "a day away";
  - U6: several references in the text with no clear one.
- **Anything from the 19 development cases,** in wording or in situation: where a cell is close to one (V16 and scenario 15, V56 and scenario 10), the situation was changed (a self-inflicted cancellation; an amount claim with the payment service down) so it tests something the development case doesn't.

### 4.4 R2 and R5: both sides

Both rules read only the subcategory (and R2 the intent), plus the spam exclusion. So their negatives are the neighbouring subcategories, the excluded intent and spam. Nothing about the records can stop them.

| Rule | Positive (the rule should apply) | Negative or near miss | Why the negative shouldn't trigger it |
|---|---|---|---|
| R2 | V17: a theft report with a crime number | V19: "would I be covered?" after a neighbour's theft | A question (`get_information`) about theft, not a report: R2 excludes it |
| | V18: "any news on my stolen car?" (`get_status`) | V21: window smashed, bag taken | A break-in (`vehicle_break_in`), not the vehicle stolen: R5's subcategory, not R2's |
| | | V44: a car seat left on the shuttle | Lost property: the vehicle wasn't taken |
| R5 | V20: a scrape found after collection | V17, V18: the vehicle itself was stolen | Theft is R2's subcategory (`vehicle_theft`); R5 covers damage and break-ins only |
| | V21: a break-in | V44: a car seat left on the shuttle | Lost property, nothing damaged |
| | V22: "are repairs covered if it's damaged?" (a question; R5 has no intent condition, so it applies: U4) | V41: phishing spam claiming the vehicle was damaged | Spam: no reason applies to spam, whatever it claims |
| | V53: a break-in with "My solicitor will be in touch" (R5 + R6) | | |

R5 can't have an intent near miss, because it has no intent condition: a damage question is a positive (V22), as approved.

### 4.5 R6 threats the matcher is known to miss

V35 and V36 are labelled R6 because ParkFly policy treats them as threats (guide U5), not because of what the matcher does. The matcher is documented to miss both forms (a third person's threat, a softer modal). So a Level A mismatch on them is expected, and it is the point: it exposes a possible implementation gap for triage. It is never resolved by relabelling them as non-threats.

## 5. Generator selection (criteria only)

No generator is chosen or integrated here (O5). When dataset drafting starts, a candidate qualifies only if all of these hold:

1. **A different provider or model family** from the model under evaluation (currently OpenAI `gpt-6-luna`), checked against the provider's own model documentation at the time of choosing.
2. **Not the assistant that helped design the rules.** The rules and this grid were drafted with Claude, so Claude models don't qualify.
3. **Good at varied, natural customer-support writing:** register, length, typos, indirectness and mixed concerns, judged on a small trial set before use.
4. **Data:** prompts contain only synthetic, fictional ParkFly context (no real customer data, no internal company information), and the provider's terms allow that use. The provider's data-retention terms are recorded with the choice.
5. **Situations only.** The model drafts ticket text for a plain-language situation. It never receives rule IDs, conditions, the guide, expected outcomes or this grid's intent column, and it never produces labels.
6. **Independence verified, not assumed.** Criteria 1 and 2 are each confirmed from a source that can be cited (the provider's model documentation or model card), and the source is recorded with the choice. A candidate whose provider or model family can't be confirmed doesn't qualify.

The choice is recorded with what was verified and how. **Provider independence is claimed only for what was checked.** Model lineage and training data are often not public, so "independent" means "a different provider and family", not "no shared training data".

## 6. Process

1. **Draft** (`gen` cells): for each cell, a person writes a plain-language situation brief, for example: "a traveller standing at the pickup point; the minibus hasn't come; written on a phone, a bit irritated". The brief is drawn from the Scenario column only, never Intent. The generator returns two or three variants; a person picks one, or writes it (`hand` cells).
2. **Review for realism and diversity:**
   - Does it read like a real customer?
   - Does it avoid the rule's own wording (no "active booking", "blocked", "R1")?
   - Is it clearly different from every other draft and every development case (section 7)?
   - Several cells deliberately use misleading surface words: "URGENT" in V40, "stolen" in V19, "sue" in V37 and V42, "court" in V60.
3. **Build the world:** records and times as the cell's World column says, with `note` fields describing the case's situation, not its expected outcome.
4. **Label the interpretation** (guide, section 2).
5. **Label the final priority and next action** (guide, sections 3 and 6).
6. **Label the escalation reasons last** (guide, section 4).
7. **Write the rationale and any `judgement_differs`.**
8. **Set aside unresolved cases** in [labelling questions](labelling-questions.md). A cell whose case is set aside stays empty until the question is answered, or is replaced by another situation testing the same thing.
9. **Freeze before running:**
   - commit the labelled file;
   - record its content hash;
   - only then run Level A.
   The run manifest records the hash, and git history shows the labels existed first.

### 6.1 Keeping the engine out of the labels

- **No running anything before step 9.** No Level A, no API, no workspace, not even on a single draft.
- **The labeller works without this grid open.** The grid pairs situations with intents, so it hints at outcomes. Steps 4–7 use the ticket, the world and the guide only.
- **Tags are added after labelling:**
  - `rule:` tags come from the labelled reasons;
  - `near_miss:`, `fact:`, `window:` and `hard:` tags come from the cell.
  Where the label and the cell's intent differ, the label is kept and the tags follow the label. The difference is reported as a design finding.
- **Limit:** with one labeller who also approved the grid, the labels aren't fully independent of the design intent. This is why the held-out set needs a second labeller (O2), and the validation report states who labelled it.

## 7. Quality checks

| Check | How | Status |
|---|---|---|
| Unique case IDs | The loader refuses duplicates | Exists |
| Valid schema, enums, tags | The loader (`DecisionCase`) | Exists |
| Valid business records | The loader runs the fixture checks on each `world` | Exists |
| Labels and rationale present | Required fields in `DecisionCase` | Exists |
| Ticket and world agree | A check: every reference the case intends to resolve exists in its world (or is deliberately absent, with the cell saying so); the sender matches the booking email unless the cell is an identity case; record times sit where the cell says, relative to `received_at` | To build with the cases |
| Coverage complete | A check comparing the dataset's tags with section 4: every rule positive, near miss, row and fact situation listed here has its case | To build with the cases |
| No copied development cases | A check: no validation ticket text equals a development text, or is similar after normalising case and spacing (standard-library `difflib` ratio above a threshold set when the check is built), and every flagged pair is reviewed by a person | To build |
| No near-duplicates within the set | The same similarity check across validation pairs, plus a person reading the list of closest pairs | To build |
| No real personal data | A check: emails on `example.com`/`example.org`/`example.net` only; references `PF-` + 5 digits; no phone numbers or card-like digit runs. Plus a person's review: fictional names only, no real companies other than airports | To build |
| Labels not derived from engine output | Process, not code: the commit holding the labels predates the first Level A run on that file (manifest hash and git history) | Process (section 6) |

The checks marked "to build" are small standard-library scripts or tests, added when the cases are written. No new dependency.

## 8. Policy concerns, exclusions and observations

### 8.1 Policy concern exposed on purpose: G1, the stranded customer after the booking window

- **Under the approved rules:** a customer who returns more than 3 h after their booking ends (for example after a delayed flight) and finds the car not ready is outside R1's window. R1 doesn't apply; nor does R7 (the booking is verified and its times are valid). The next action is the outside-window answer, `reply_with_information`, and the final priority is at most `high` (a 2-hour first response instead of 15 minutes).
- **Customer impact:** the customer is stranded at the car park, often late at night after a delayed flight. They get a written answer within two hours rather than someone contacting the operator.
- **How v1 treats it:**
  - V07 is labelled under the approved rules, with no adjustment to make the policy look more reasonable.
  - The labeller records any disagreement in `judgement_differs`.
  - The report lists it under policy disagreements.
  - Changing R1's window, or adding a rule, would be an owner decision with an ADR, outside this evaluation. It's recorded with the other policy concerns in the [labelling guide](decision-labelling-guide.md#102-policy-concerns).

### 8.2 Excluded from v1

Excluding an area means v1 measures nothing about it. **An exclusion is never evidence that SupportPilot handles those tickets correctly.** The report's limits section says so.

| # | Area | Why excluded | What would bring it in |
|---|---|---|---|
| G2 | **Tickets with two equally important requests,** for example a cancellation that also reports a double charge | The guide's tie-break ("label the request the customer most needs resolved") doesn't settle it, and ParkFly has no further tie-break. The choice would decide the category, R3 and the action, so labelling it would mean inventing a policy | A future policy clarification from the owner (a candidate, not scheduled) |
| G4 | **Non-English and mixed-language tickets** | The labelling guide doesn't define how to label them (language of the reply, whether the taxonomy applies unchanged), so labels would be guesses. Language coverage is outside this dataset's scope | Labelling guidance for language, then cases |
| Q1, Q2, U6 | Cases depending on open labelling questions | Listed in [labelling questions](labelling-questions.md) | The owner's answers |

### 8.3 No rule changes

None of the above changes R1–R7, the thresholds or the action table, and none changes how a case is labelled.

### 8.4 Observation: G3, spam naming a real booking

A spam message containing a real booking reference is looked up like any other, so the agent sees a verified booking next to a phishing message. Labels are unaffected (spam is `low`, no action, no reason applies). V41 covers it. This is a product observation for later, not a labelling gap.
