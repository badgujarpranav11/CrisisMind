/**
 * Authentication client service for managing responder session tokens.
 */

const AUTH_TOKEN_KEY = 'crisismind_auth_token'
const AUTH_USER_KEY = 'crisismind_auth_user'
const API_BASE = 'http://127.0.0.1:8000'

export async function login(username, password) {
  const response = await fetch(`${API_BASE}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}))
    throw new Error(errorData.detail || 'Login failed. Invalid username or password.')
  }

  const data = await response.json()
  localStorage.setItem(AUTH_TOKEN_KEY, data.access_token)
  localStorage.setItem(AUTH_USER_KEY, JSON.stringify(data.user))
  return data
}

export function logout() {
  const token = getToken()
  if (token) {
    fetch(`${API_BASE}/auth/logout`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    }).catch(() => {})
  }
  localStorage.removeItem(AUTH_TOKEN_KEY)
  localStorage.removeItem(AUTH_USER_KEY)
}

export function getToken() {
  return localStorage.getItem(AUTH_TOKEN_KEY)
}

export function getCurrentUser() {
  try {
    const raw = localStorage.getItem(AUTH_USER_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export function isAuthenticated() {
  return Boolean(getToken())
}

export function getAuthHeaders() {
  const token = getToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}
