export interface TrailItem {
  label: string
  to?: string
}

/**
 * Where the agent is, for the sticky toolbar's breadcrumbs. Each page calls it once with its
 * trail (a getter, so it can follow loaded data); the last item is the current page.
 * Shared state so the layout's toolbar can render it; SSR-safe through `useState`.
 */
export function usePageTrail(trail?: () => TrailItem[]) {
  const state = useState<TrailItem[]>('page-trail', () => [])
  if (trail) {
    watchEffect(() => {
      state.value = trail()
    })
  }
  return state
}
