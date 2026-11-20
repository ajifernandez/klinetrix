// Central API base URL utility
// Uses relative paths (/api/v1) by default so it works behind Nginx proxy in Docker.
// Falls back to localhost:8000 only when explicitly configured via env var for local dev.

export function getApiBase(): string {
  // If explicitly set (local dev with separate backend), use the env value
  if (process.env.NEXT_PUBLIC_API_BASE) {
    return process.env.NEXT_PUBLIC_API_BASE
  }
  // Default: relative path, works behind Nginx proxy in Docker/Dockge
  return '/api/v1'
}

// Get the correct auth token based on the current route.
// Each role stores its token under a different key after login.
export function getToken(): string | null {
  if (typeof window === 'undefined') return null
  const path = window.location.pathname

  // Check multiple keys for backwards compatibility
  const primaryKeys: string[] = []
  const fallbackKeys: string[] = []

  if (path.startsWith('/superadmin')) {
    primaryKeys.push('superadmin_token')
    fallbackKeys.push('access_token')
  } else if (path.startsWith('/admin')) {
    primaryKeys.push('admin_token')
    fallbackKeys.push('access_token')
  } else if (path.startsWith('/doctor')) {
    primaryKeys.push('doctor_token')
    fallbackKeys.push('access_token')
  } else if (path.startsWith('/it')) {
    primaryKeys.push('it_token')
    fallbackKeys.push('admin_token', 'access_token')
  } else {
    // Default fallback keys
    primaryKeys.push('default_token')
    fallbackKeys.push('access_token')
  }

  for (const key of primaryKeys) {
    const token = localStorage.getItem(key)
    if (token) return token
  }
  // Always check impersonation token — when impersonating, this is the active token
  const impersonationToken = localStorage.getItem('impersonation_token')
  if (impersonationToken) return impersonationToken
  for (const key of fallbackKeys) {
    const token = localStorage.getItem(key)
    if (token) return token
  }
  return null
}
