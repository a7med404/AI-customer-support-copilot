import type { NuxtApp } from '#app'

/**
 * `getCachedData` for pages that must show the backend's current state: use the data the
 * server just rendered while the page hydrates (so server and browser render the same thing),
 * and fetch again on every later visit (so returning to a page never shows stale tickets).
 */
export function freshAfterHydration(key: string, nuxtApp: NuxtApp) {
  return nuxtApp.isHydrating ? nuxtApp.payload.data[key] : undefined
}
