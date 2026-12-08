import type { components } from '~~/types/api'

export type BackendHealth = components['schemas']['HealthResponse']
export type BackendStatus = 'checking' | 'online' | 'offline'

export const HEALTH_REFRESH_INTERVAL_MS = 30_000

/**
 * Backend health from `GET /api/v1/health`, fetched in the browser through the Nuxt proxy,
 * so it reflects whether the workspace can actually reach the backend.
 */
export function useBackendHealth() {
  const { data, error, refresh } = useFetch<BackendHealth>('/api/v1/health', {
    key: 'backend-health',
    server: false,
  })

  const status = computed<BackendStatus>(() => {
    if (error.value) return 'offline'
    if (data.value) return 'online'
    return 'checking'
  })

  return { health: data, status, refresh }
}
