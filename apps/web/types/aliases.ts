/**
 * Short names for the generated API types (types/api.d.ts, regenerated with `pnpm api:types`).
 * Add aliases here; never hand-write a type the backend's OpenAPI schema already defines.
 */
import type { components } from './api'

type Schemas = components['schemas']

export type AnalyzeTicketRequest = Schemas['AnalyzeTicketRequest']
export type AnalyzeTicketResponse = Schemas['AnalyzeTicketResponse']
export type InterpretationSection = Schemas['InterpretationSection']
export type Entities = Schemas['Entities']
export type AnalysisWarning = Schemas['AnalysisWarning']
export type AnalysisMeta = Schemas['AnalysisMeta']
export type ErrorResponse = Schemas['ErrorResponse']
export type HealthResponse = Schemas['HealthResponse']
export type TicketResponse = Schemas['TicketResponse']
export type InboxResponse = Schemas['InboxResponse']
export type InboxTicket = Schemas['InboxTicket']
export type InboxPriority = Schemas['InboxPriority']
export type TicketStatus = Schemas['TicketStatus']

export type Category = Schemas['Category']
export type Subcategory = Schemas['Subcategory']
export type Intent = Schemas['Intent']
export type Sentiment = Schemas['Sentiment']
export type Priority = Schemas['Priority']
export type Channel = Schemas['Channel']
export type DateRole = Schemas['DateRole']
export type WarningCode = Schemas['WarningCode']

// Investigation (docs/api/tickets-analyze.md, docs/architecture/investigation.md)
export type VerifiedFacts = Schemas['VerifiedFacts']
export type BookingReferenceUsed = Schemas['BookingReferenceUsed']
export type BookingFact = Schemas['Fact_BookingData_']
export type PaymentFact = Schemas['Fact_PaymentData_']
export type RefundFact = Schemas['Fact_RefundData_']
export type BookingData = Schemas['BookingData']
export type PaymentData = Schemas['PaymentData']
export type Charge = Schemas['Charge']
export type RefundRecord = Schemas['RefundRecord']
export type Money = Schemas['Money']
export type ClaimChecksSection = Schemas['ClaimChecksSection']
export type ClaimCheck = Schemas['ClaimCheck']
export type PoliciesSection = Schemas['PoliciesSection']
export type PolicyPassage = Schemas['PolicyPassageSection']
export type FactStatus = Schemas['FactStatus']
export type FactReason = Schemas['FactReason']
export type FactSource = Schemas['FactSource']
export type ReferenceOrigin = Schemas['ReferenceOrigin']
export type ClaimField = Schemas['ClaimField']
export type ClaimOutcome = Schemas['ClaimOutcome']
export type PolicyStatus = Schemas['PolicyStatus']
export type BookingStatus = Schemas['BookingStatus']
export type PaymentStatus = Schemas['PaymentStatus']
export type ChargeStatus = Schemas['ChargeStatus']
export type PaymentMethod = Schemas['PaymentMethod']
export type RefundStatus = Schemas['RefundStatus']

/** Where a piece of information comes from; drives the trust label shown next to it. */
export type InformationSource = 'ticket' | 'llm' | 'business_api' | 'policy_retrieval' | 'rules'

// Decision (docs/api/tickets-analyze.md#decision): deterministic rules, no LLM
export type DecisionSection = Schemas['DecisionSection']
export type DecisionPrioritySection = Schemas['DecisionPrioritySection']
export type RuleFiredSection = Schemas['RuleFiredSection']
export type NextActionSection = Schemas['NextActionSection']
export type NextAction = Schemas['NextAction']
export type RuleId = Schemas['RuleId']
export type NextActionRuleId = Schemas['NextActionRuleId']
