import { describe, expect, it } from 'vitest'
import { mountSuspended } from '@nuxt/test-utils/runtime'
import InboxPage from '~/pages/index.vue'
import NewTicketPage from '~/pages/tickets/new.vue'

describe('Inbox page', () => {
  it('shows an empty state and never shows made-up tickets', async () => {
    const wrapper = await mountSuspended(InboxPage)
    expect(wrapper.find('h1').text()).toBe('Inbox')
    expect(wrapper.text()).toContain('No tickets to show')
    expect(wrapper.find('a[href="/tickets/new"]').text()).toBe('New ticket')
  })
})

describe('New ticket page', () => {
  it('keeps the submission form', async () => {
    const wrapper = await mountSuspended(NewTicketPage)
    expect(wrapper.find('h1').text()).toBe('New ticket')
    expect(wrapper.find('form').exists()).toBe(true)
  })
})
