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
