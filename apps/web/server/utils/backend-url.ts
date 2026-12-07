/**
 * Builds the backend URL for a proxied request. The path (including any query string)
 * is forwarded unchanged, so the workspace and the backend use the same `/api/v1/...` paths.
 */
export function backendUrl(baseUrl: string, path: string): string {
  return new URL(path, baseUrl.endsWith('/') ? baseUrl : `${baseUrl}/`).toString()
}
