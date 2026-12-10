import { describe, expect, it } from 'vitest'
import { mountSuspended } from '@nuxt/test-utils/runtime'
import DecisionPanel from '~/components/decision/DecisionPanel.vue'
import type { DecisionSection } from '~~/types/aliases'
import { scenarios } from '../fixtures/investigations'

// Scenario 14 of the taxonomy: blocked during an active booking, and a potential threat.
const scenario14: DecisionSection = {
  source: 'rules',
  priority: {
    final: 'urgent',
    ai_suggestion: 'urgent',
    rules_fired: [
      {
        rule_id: 'R1_active_booking_blocked',
        raised_to: 'urgent',
        reason: 'The customer reports entry_refused, and booking PF-48213 is verified, confirmed and active.',
      },
      {
        rule_id: 'R6_legal_or_chargeback_threat',
        raised_to: 'high',
        reason: 'Potential legal or chargeback threat in the ticket: "I will sue you."',
      },
    ],
  },
  next_action: {
    action: 'contact_car_park_operator',
    rule_id: 'blocked_active_booking',
    reason: 'The customer is blocked during an active booking; the operator can act on site. '
      + 'Potential legal or chargeback threat also detected ("I will sue you."): inform the team lead.',
  },
}

const mount = (decision: DecisionSection | null | undefined, rulesVersion: string | null = '1') =>
  mountSuspended(DecisionPanel, { props: { decision, rulesVersion } })

describe('DecisionPanel', () => {
  it('leads with the recommended action and the backend\'s reason', async () => {
    const wrapper = await mount(scenario14)
    expect(wrapper.find('h3').text()).toBe('Contact car park operator')
    expect(wrapper.text()).toContain('inform the team lead.')
  })

  it('shows the final priority, labelled as final once', async () => {
    const text = (await mount(scenario14)).text()
    expect(text).toContain('Urgent')
    expect(text.match(/Final/g)).toHaveLength(1) // the sign's caption; no duplicate for screen readers
  })

  it('lists every fired rule with its name, level and reason', async () => {
    const wrapper = await mount(scenario14)
    const rules = wrapper.findAll('ul[aria-label="Escalation rules that applied"] li')
    expect(rules.map(rule => rule.text())).toEqual([
      expect.stringContaining('Active booking, customer blocked'),
      expect.stringContaining('Possible legal or chargeback threat'),
    ])
    expect(rules[1]!.text()).toContain('Raises priority to High')
    expect(rules[1]!.text()).toContain('"I will sue you."')
  })

  it('says when no escalation rule applied', async () => {
    const wrapper = await mount(scenarios.noReference.decision!)
    expect(wrapper.text()).toContain('No escalation rule applied.')
  })

  it('shows the AI suggestion only when it differs from the final priority', async () => {
    expect((await mount(scenario14)).text()).not.toContain('AI suggested')

    const capped = { ...scenario14, priority: { final: 'high', ai_suggestion: 'urgent', rules_fired: [] } } as DecisionSection
    const text = (await mount(capped)).text()
    expect(text).toContain('AI suggested: Urgent.')
    expect(text).toContain('The final priority reflects the AI suggestion and applicable escalation rules.')
  })

  it('keeps the matched row and the rules version in a closed disclosure', async () => {
    const wrapper = await mount(scenario14)
    const details = wrapper.find('details')
    expect(details.attributes('open')).toBeUndefined()
    expect(details.text()).toContain('Blocked customer, active booking')
    expect(details.text()).toContain('blocked_active_booking')
    expect(details.text()).toContain('Rules version')
  })

  it('copes with an older response without a row ID or rules version', async () => {
    const older = { ...scenario14, next_action: { ...scenario14.next_action, rule_id: null } }
    const details = (await mount(older, null)).find('details')
    expect(details.text().match(/Not given/g)).toHaveLength(2)
  })

  it('says when an analysis has no recommendation', async () => {
    const text = (await mount(undefined)).text()
    expect(text).toContain('No recommendation is available for this analysis.')
    expect(text).not.toContain('Analyse the ticket again') // there's no re-analysis control
  })

  it('keeps the agent responsible, with no buttons', async () => {
    for (const decision of [scenario14, undefined]) {
      const wrapper = await mount(decision)
      expect(wrapper.text()).toContain('Review the facts below; you decide. Nothing is sent or changed automatically.')
      expect(wrapper.findAll('button')).toHaveLength(0)
    }
  })

  it('renders reasons and quoted customer text as text, not HTML', async () => {
    const hostile = {
      ...scenario14,
      next_action: { ...scenario14.next_action, reason: '<img src=x onerror=alert(1)>' },
      priority: {
        ...scenario14.priority,
        rules_fired: [{ ...scenario14.priority.rules_fired[1]!, reason: 'Threat: "<b>sue</b>"' }],
      },
    } as DecisionSection
    const wrapper = await mount(hostile)
    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.find('b').exists()).toBe(false)
    expect(wrapper.text()).toContain('<img src=x onerror=alert(1)>')
  })

  it('sits under the Rules sign plate', async () => {
    expect((await mount(scenario14)).text()).toContain('Rules')
  })
})
