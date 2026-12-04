/**
 * Centralized Application Configuration & Runtime Endpoint Resolution.
 *
 * Supports:
 * - Dynamic environment-based API resolution via VITE_API_BASE_URL.
 * - Same-origin reverse-proxy deployments (e.g. Nginx proxying /api to backend).
 * - Automatic protocol switching (http/https -> ws/wss) for WebSocket connections.
 * - Fallback to 127.0.0.1:8000 for local standalone development.
 */

const rawApiBase = import.meta.env.VITE_API_BASE_URL

// If VITE_API_BASE_URL is explicitly defined, use it (trimmed of trailing slash).
// If empty string or undefined in production behind a reverse proxy, use current origin or relative path.
export const API_BASE = rawApiBase !== undefined && rawApiBase !== ''
  ? rawApiBase.replace(/\/+$/, '')
  : (typeof window !== 'undefined' && window.location.port === '5173'
      ? `http://${window.location.hostname}:8000`
      : (typeof window !== 'undefined'
          ? window.location.origin
          : 'http://127.0.0.1:8000'))

/**
 * Build a full API endpoint URL from a relative path.
 * @param {string} path - Relative endpoint path (e.g. '/incidents' or '/api/v3/monitoring/health')
 * @returns {string} Fully-qualified or root-relative URL
 */
export function getApiUrl(path) {
  const cleanPath = path.startsWith('/') ? path : `/${path}`
  return `${API_BASE}${cleanPath}`
}

/**
 * Dynamically resolve the WebSocket endpoint for real-time telemetry and incident updates.
 * @param {string} path - WebSocket route path (e.g. '/ws/incidents' or '/ws')
 * @returns {string} Fully-qualified WebSocket URL (ws:// or wss://)
 */
export function getWebSocketUrl(path = '/ws/incidents') {
  const rawWsUrl = import.meta.env.VITE_WS_URL
  const cleanPath = path.startsWith('/') ? path : `/${path}`

  if (rawWsUrl) {
    return `${rawWsUrl.replace(/\/+$/, '')}${cleanPath}`
  }

  // Derive from API_BASE if it contains a host
  if (API_BASE.startsWith('http://') || API_BASE.startsWith('https://')) {
    const isSsl = API_BASE.startsWith('https://')
    const host = API_BASE.replace(/^https?:\/\//, '')
    return `${isSsl ? 'wss:' : 'ws:'}//${host}${cleanPath}`
  }

  // Same-origin fallback
  if (typeof window !== 'undefined') {
    const isSsl = window.location.protocol === 'https:'
    return `${isSsl ? 'wss:' : 'ws:'}//${window.location.host}${cleanPath}`
  }

  return `ws://127.0.0.1:8000${cleanPath}`
}
