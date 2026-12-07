/**
 * Test data only: Example 1 of docs/api/tickets-analyze.md (synthetic). Never used by the app.
 */
import type { AnalysisWarning, AnalyzeTicketRequest, InterpretationSection } from '~~/types/aliases'

export const exampleTicket: AnalyzeTicketRequest = {
  external_id: 'T-10293',
  channel: 'email',
  subject: 'Shuttle not here!!',
  body: 'Hi, I\'m at the P3 car park at Amsterdam airport and the shuttle hasn\'t come for 40 minutes. '
    + 'My flight leaves at 10:15. Booking PF-48213. Please help!',
  customer_email: 'sam.devries@example.com',
  received_at: '2026-12-06T07:42:00Z',
  booking_reference: null,
}

export const exampleInterpretation: InterpretationSection = {
  source: 'llm',
  summary: 'Customer reports waiting 40 minutes for the shuttle at the P3 car park, with a flight at 10:15, and asks for help.',
  category: 'arrival_access',
  subcategory: 'shuttle_not_arrived',
  intent: 'report_problem',
  sentiment: 'negative',
  priority_suggestion: {
    level: 'urgent',
    reason: 'Customer is at the car park waiting for the shuttle with a flight soon.',
  },
  entities: {
    booking_reference: 'PF-48213',
    airport: 'Amsterdam',
    car_park: 'P3',
    flight_time: '10:15',
    flight_number: null,
    licence_plate: null,
    dates: [],
    amounts: [],
  },
}

export const exampleWarning: AnalysisWarning = {
  code: 'invalid_entity_dropped',
  message: 'Extracted booking_reference \'PF-4821\' is not in a valid format and was dropped.',
}
