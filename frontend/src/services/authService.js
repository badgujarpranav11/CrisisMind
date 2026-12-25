/**
 * Authentication client service for managing responder session tokens.
 *
 * SEC-01 Remediation:
 * - Session tokens are stored in HttpOnly, SameSite=Lax cookies managed by the backend.
 * - In-memory user state and reactive subscriber pattern for UI components.
 * - CSRF double-submit token extraction helper.
 * - Zero persistence of JWTs or user payloads in localStorage.
 */

import { API_BASE } from '../config.js'

let _currentUser = null
let _authResolved = false
let _sessionPromise = null
const _listeners = new Set()

function notifyListeners() {
  _listeners.forEach((fn) => {
    try {
      fn(_currentUser)
    } catch {
      // Ignored
    }
  })
}

export function subscribeAuth(listener) {
  _listeners.add(listener)
  return () => _listeners.delete(listener)
}

export function isAuthResolved() {
  return _authResolved
}

export function getCurrentUser() {
  return _currentUser
}

export function isAuthenticated() {
  return Boolean(_currentUser)
}

/**
 * Clears in-memory session state after a 401 Unauthorized response so UI guards
 * can prompt re-authentication cleanly without looping retries.
 */
export function markSessionExpired() {
  if (_currentUser !== null) {
    _currentUser = null
    _authResolved = true
    notifyListeners()
  }
}

/**
 * Returns null under SEC-01 cookie architecture to prevent JavaScript token access.
 * Retained for backwards compatibility with legacy call sites.
 */
export function getToken() {
  return null
}

/**
 * Extracts the CSRF token from the readable 'crisismind_csrf_token' cookie.
 */
export function getCsrfToken() {
  if (typeof document === 'undefined') return null
  const match = document.cookie.match(/(^|;\s*)crisismind_csrf_token=([^;]+)/)
  return match ? decodeURIComponent(match[2]) : null
}

/**
 * Generates authentication headers.
 * Under cookie auth, includes the X-CSRF-Token for state-changing requests.
 */
export function getAuthHeaders() {
  const csrf = getCsrfToken()
  return csrf ? { 'X-CSRF-Token': csrf } : {}
}

/**
 * Validates active session via backend /auth/me using HttpOnly cookies.
 */
export async function checkSession(force = false) {
  if (_authResolved && !force) {
    return _currentUser
  }
  if (_sessionPromise) {
    return _sessionPromise
  }

  _sessionPromise = (async () => {
    try {
      const res = await fetch(`${API_BASE}/auth/me`, {
        method: 'GET',
        credentials: 'include',
      })
      if (res.ok) {
        const data = await res.json()
        _currentUser = data.user || null
      } else {
        _currentUser = null
      }
    } catch {
      _currentUser = null
    } finally {
      _authResolved = true
      _sessionPromise = null
      notifyListeners()
    }
    return _currentUser
  })()

  return _sessionPromise
}

export async function login(username, password) {
  const response = await fetch(`${API_BASE}/auth/login`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}))
    throw new Error(errorData.detail || 'Login failed. Invalid username or password.')
  }

  const data = await response.json()
  _currentUser = data.user || null
  _authResolved = true
  notifyListeners()
  return data
}

export async function logout() {
  const csrf = getCsrfToken()
  const headers = csrf ? { 'X-CSRF-Token': csrf } : {}

  try {
    await fetch(`${API_BASE}/auth/logout`, {
      method: 'POST',
      credentials: 'include',
      headers,
    })
  } catch {
    // Best-effort logout network call
  } finally {
    _currentUser = null
    _authResolved = true
    try {
      localStorage.removeItem('crisismind_auth_token')
      localStorage.removeItem('crisismind_auth_user')
    } catch {
      // Ignored
    }
    notifyListeners()
  }
}
