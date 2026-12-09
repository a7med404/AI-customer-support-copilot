import { beforeEach, describe, expect, it } from 'vitest'
import { mountSuspended, registerEndpoint } from '@nuxt/test-utils/runtime'
import { clearNuxtData } from '#imports'
import DemoIntro from '~/components/inbox/DemoIntro.vue'

function backendRuns(llmProvider: string) {
  registerEndpoint('/api/v1/health', () => ({ status: 'ok', version: '0.1.0', llm_provider: llmProvider }))
}

beforeEach(() => {
  clearNuxtData('demo-intro-health')
})

describe('DemoIntro', () => {
  it('explains the demo when analysis replays recordings', async () => {
    backendRuns('replay')
    const wrapper = await mountSuspended(DemoIntro)

    expect(wrapper.find('h2').text()).toBe('How this demo works')
    expect(wrapper.findAll('ol li').map(li => li.text())).toEqual([
      '1Open a ticket',
      '2Press Analyse ticket',
      '3Read the signs: each section says where its information comes from',
    ])
  })

  it('keys every sign plate with the label the ticket view uses', async () => {
    backendRuns('replay')
    const wrapper = await mountSuspended(DemoIntro)
    const plates = wrapper.findAll('ul[aria-label="Sign key"] li').map(li => li.find('span').text())

    expect(plates).toEqual(Object.values(SOURCE_LABELS))
  })

  it('stays hidden with a live AI model', async () => {
    backendRuns('openai')
    const wrapper = await mountSuspended(DemoIntro)

    expect(wrapper.find('section').exists()).toBe(false)
  })
})
