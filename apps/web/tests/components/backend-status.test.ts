import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mountSuspended, registerEndpoint } from '@nuxt/test-utils/runtime'
import { clearNuxtData } from '#imports'
import BackendStatus from '~/components/app/BackendStatus.vue'
import ReplayModeBanner from '~/components/app/ReplayModeBanner.vue'

function backendReturns(body: Record<string, unknown>) {
  registerEndpoint('/api/v1/health', () => body)
}

function backendFails() {
  registerEndpoint('/api/v1/health', () => {
    throw new Error('backend down')
  })
}

beforeEach(() => {
  clearNuxtData('backend-health')
})

describe('BackendStatus', () => {
  it('shows online with the backend version', async () => {
    backendReturns({ status: 'ok', version: '0.1.0', llm_provider: 'openai' })
    const wrapper = await mountSuspended(BackendStatus)
    await vi.waitFor(() => expect(wrapper.text()).toContain('Backend online'))
    expect(wrapper.text()).toContain('v0.1.0')
  })

  it('shows unreachable with a retry button when the health check fails', async () => {
    backendFails()
    const wrapper = await mountSuspended(BackendStatus)
    await vi.waitFor(() => expect(wrapper.text()).toContain('Backend unreachable'))
    expect(wrapper.find('button').text()).toBe('Retry')
  })
})

describe('ReplayModeBanner', () => {
  it('appears in replay mode', async () => {
    backendReturns({ status: 'ok', version: '0.1.0', llm_provider: 'replay' })
    const wrapper = await mountSuspended(ReplayModeBanner)
    await vi.waitFor(() => expect(wrapper.text()).toContain('Replay mode'))
  })

  it('stays hidden with a live provider', async () => {
    backendReturns({ status: 'ok', version: '0.1.0', llm_provider: 'openai' })
    const wrapper = await mountSuspended(ReplayModeBanner)
    await new Promise(resolve => setTimeout(resolve, 50))
    expect(wrapper.text()).not.toContain('Replay mode')
  })
})
