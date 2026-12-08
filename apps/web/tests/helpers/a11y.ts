import type { VueWrapper } from '@vue/test-utils'

/**
 * Texts of the elements a field's `aria-describedby` points to: what a screen reader
 * announces with the field. Tests use it instead of fixed element IDs, which Nuxt UI generates.
 */
export function describedBy(wrapper: Pick<VueWrapper, 'find'>, selector: string): string[] {
  const ids = (wrapper.find(selector).attributes('aria-describedby') ?? '').split(/\s+/).filter(Boolean)
  return ids
    .map(id => wrapper.find(`[id="${id}"]`))
    .filter(element => element.exists())
    .map(element => element.text())
}
