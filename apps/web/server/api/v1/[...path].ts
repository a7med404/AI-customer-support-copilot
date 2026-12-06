/**
 * Proxies every `/api/v1/**` request to the FastAPI backend (decision D12).
 * The browser only ever talks to the Nuxt server; the backend URL stays server-side.
 * Request and response bodies pass through unchanged.
 */
export default defineEventHandler(async (event) => {
  const { apiBaseUrl } = useRuntimeConfig(event)

  try {
    return await proxyRequest(event, backendUrl(apiBaseUrl, event.path))
  }
  catch {
    // Same error shape as the backend's contract, so the workspace handles one format.
    setResponseStatus(event, 502)
    return {
      error: {
        code: 'backend_unreachable',
        message: 'The SupportPilot backend could not be reached.',
        request_id: crypto.randomUUID(),
      },
    }
  }
})
