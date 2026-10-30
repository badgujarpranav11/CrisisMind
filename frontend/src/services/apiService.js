/**
 * Centralized API client service for CrisisMind backend operations.
 */

import { getAuthHeaders } from './authService.js'

const API_BASE = 'http://127.0.0.1:8000'

export async function submitEmergencyReport(location, description, imageFile = null) {
  if (imageFile) {
    const formData = new FormData()
    formData.append('location', location)
    formData.append('description', description)
    formData.append('image', imageFile)

    const response = await fetch(`${API_BASE}/analyze-report-with-image`, {
      method: 'POST',
      body: formData,
    })
    if (!response.ok) {
      const err = await response.json().catch(() => ({}))
      throw new Error(err.detail || 'Unable to submit emergency report with image.')
    }
    return response.json()
  }

  const response = await fetch(`${API_BASE}/analyze-report`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ location, description }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Unable to submit emergency report.')
  }
  return response.json()
}

export async function trackEmergencyReport(trackingToken) {
  const token = trackingToken.trim()
  const response = await fetch(`${API_BASE}/citizen/track/${encodeURIComponent(token)}`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Report not found. Check your tracking ID.')
  }
  return response.json()
}

export async function fetchIncidents(severity = '', status = '') {
  const params = new URLSearchParams()
  if (severity && severity !== 'all') params.append('severity', severity)
  if (status && status !== 'all') params.append('status', status)

  const url = `${API_BASE}/incidents${params.toString() ? `?${params.toString()}` : ''}`
  const response = await fetch(url, {
    headers: {
      ...getAuthHeaders(),
    },
  })
  if (!response.ok) {
    throw new Error('Failed to load incident records.')
  }
  return response.json()
}

export async function fetchResources() {
  const response = await fetch(`${API_BASE}/resources`)
  if (!response.ok) {
    throw new Error('Failed to load emergency resources.')
  }
  return response.json()
}

export async function updateIncidentStatus(incidentId, newStatus) {
  const response = await fetch(`${API_BASE}/incidents/${incidentId}/status`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ status: newStatus }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to update incident status. Ensure you are logged in.')
  }
  return response.json()
}

export async function simulateScenario(scenarioPayload) {
  const response = await fetch(`${API_BASE}/simulate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(scenarioPayload),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Simulation request failed.')
  }
  return response.json()
}

