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

/** Where a piece of information comes from; drives the trust label shown next to it. */
export type InformationSource = 'ticket' | 'llm' | 'business_api' | 'policy_retrieval' | 'rules'
