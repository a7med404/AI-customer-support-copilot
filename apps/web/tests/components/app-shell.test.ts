import { beforeEach, describe, expect, it } from 'vitest'
import { mountSuspended, registerEndpoint } from '@nuxt/test-utils/runtime'
import { h } from 'vue'
import DefaultLayout from '~/layouts/default.vue'
import AppSidebar from '~/components/app/AppSidebar.vue'

beforeEach(() => {
  registerEndpoint('/api/v1/health', () => ({ status: 'ok', version: '0.1.0', llm_provider: 'replay' }))
})

describe('default layout', () => {
  it('has a skip link to the main content', async () => {
    const wrapper = await mountSuspended(DefaultLayout, { slots: { default: () => h('p', 'Page') } })
    expect(wrapper.find('a[href="#main"]').text()).toBe('Skip to main content')
    expect(wrapper.find('main#main').text()).toContain('Page')
  })

  it('toggles the navigation drawer from the menu button', async () => {
    const wrapper = await mountSuspended(DefaultLayout)
    const button = wrapper.find('button[aria-controls="app-sidebar"]')
    expect(button.attributes('aria-expanded')).toBe('false')

    await button.trigger('click')
    expect(button.attributes('aria-expanded')).toBe('true')
    expect(wrapper.find('#app-sidebar').classes()).toContain('translate-x-0')

    await button.trigger('click')
    expect(button.attributes('aria-expanded')).toBe('false')
  })

  it('closes the navigation drawer with Escape', async () => {
    const wrapper = await mountSuspended(DefaultLayout)
    const button = wrapper.find('button[aria-controls="app-sidebar"]')
    await button.trigger('click')

    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await wrapper.vm.$nextTick()

    expect(button.attributes('aria-expanded')).toBe('false')
  })
})

describe('AppSidebar', () => {
  it('links to the inbox and new ticket pages inside a labelled navigation', async () => {
    const wrapper = await mountSuspended(AppSidebar, { props: { open: true } })
    const nav = wrapper.find('nav[aria-label="Main"]')
    const links = nav.findAll('a').map(link => [link.text(), link.attributes('href')])
    expect(links).toEqual([['Inbox', '/'], ['New ticket', '/tickets/new']])
  })

  it('shows the backend status', async () => {
    const wrapper = await mountSuspended(AppSidebar, { props: { open: false } })
    expect(wrapper.find('[role="status"]').exists()).toBe(true)
  })

  it('asks to close when a link is followed (mobile drawer)', async () => {
    const wrapper = await mountSuspended(AppSidebar, { props: { open: true } })
    await wrapper.find('nav a').trigger('click')
    expect(wrapper.emitted('close')).toBeTruthy()
  })
})
