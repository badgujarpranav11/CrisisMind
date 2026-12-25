/**
 * Centralized API client service for CrisisMind backend operations.
 */

import { getAuthHeaders, getCsrfToken, getToken, markSessionExpired } from './authService.js'

import { API_BASE } from '../config.js'

async function throwApiError(response, fallbackMessage) {
  const errPayload = await response.json().catch(() => ({}))
  let message = errPayload.detail || fallbackMessage
  if (response.status === 401) {
    markSessionExpired()
    message = 'Session expired or authentication required. Please sign in with an authorized responder account.'
  } else if (response.status === 403) {
    message = errPayload.detail || 'Access restricted: responder or admin role is required.'
  }
  const error = new Error(message)
  error.status = response.status
  throw error
}

const _nativeFetch = typeof window !== 'undefined' ? window.fetch.bind(window) : globalThis.fetch

const fetch = (input, init = {}) => {
  const opts = { ...init }
  opts.credentials = opts.credentials || 'include'
  const method = (opts.method || 'GET').toUpperCase()
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    const csrfToken = getCsrfToken()
    if (csrfToken) {
      if (opts.headers instanceof Headers) {
        opts.headers.set('X-CSRF-Token', csrfToken)
      } else if (Array.isArray(opts.headers)) {
        opts.headers.push(['X-CSRF-Token', csrfToken])
      } else {
        opts.headers = {
          ...opts.headers,
          'X-CSRF-Token': csrfToken,
        }
      }
    }
  }
  return _nativeFetch(input, opts)
}

export async function submitEmergencyReport(
  location,
  description,
  imageFile = null,
  disasterType = 'Auto-Detect',
  idempotencyKey = null,
) {
  if (imageFile) {
    const formData = new FormData()
    formData.append('location', location)
    formData.append('description', description)
    formData.append('disaster_type', disasterType)
    if (idempotencyKey) {
      formData.append('idempotency_key', idempotencyKey)
    }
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

  const payload = { location, description, disaster_type: disasterType }
  if (idempotencyKey) {
    payload.idempotency_key = idempotencyKey
  }

  const response = await fetch(`${API_BASE}/analyze-report`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Unable to submit emergency report.')
  }
  return response.json()
}

export async function extractVoiceIntelligence(transcript, language = 'en-IN') {
  const response = await fetch(`${API_BASE}/api/v3/voice/extract`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ transcript, language }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Unable to extract structured emergency intelligence from voice.')
  }
  return response.json()
}

export async function queryAdminVoiceAssistant(query, language = 'en-IN', { timeoutMs = 15000 } = {}) {
  const cleanQuery = (query || '').trim()
  if (!cleanQuery || cleanQuery.length < 3) {
    throw new Error('Query is too short. Please speak or type at least 3 characters.')
  }

  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    throw new Error('Network offline: Internet connection is currently unavailable. Please check your connection and retry.')
  }

  const controller = typeof AbortController !== 'undefined' ? new AbortController() : null
  const timeoutId = controller ? setTimeout(() => controller.abort(), timeoutMs) : null

  try {
    const response = await fetch(`${API_BASE}/api/v3/voice/admin-query`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ query: cleanQuery, language }),
      signal: controller ? controller.signal : undefined,
    })

    if (!response.ok) {
      const err = await response.json().catch(() => ({}))
      if (response.status === 401) {
        throw new Error('Authentication expired or invalid. Please log in again with an authorized responder/admin account.')
      }
      if (response.status === 403) {
        throw new Error('Access restricted: Authorized emergency responders and commanders only.')
      }
      if (response.status === 429) {
        throw new Error(err.detail || 'Voice query rate limit reached (30 requests/minute). Please wait a moment before trying again.')
      }
      if (response.status === 422) {
        throw new Error(err.detail || 'Invalid voice query format or unprocessable transcript.')
      }
      throw new Error(err.detail || `Server returned error (${response.status}). Please try again.`)
    }

    return await response.json()
  } catch (error) {
    if (error.name === 'AbortError') {
      throw new Error('Request timed out: The CrisisMind backend server did not respond within 15 seconds. Please check server status.')
    }
    if (error instanceof TypeError && (error.message.includes('fetch') || error.message.includes('NetworkError') || error.message.includes('Failed to fetch'))) {
      throw new Error('Backend server is unreachable. Please verify that the CrisisMind backend is running on http://127.0.0.1:8000.')
    }
    throw error
  } finally {
    if (timeoutId) clearTimeout(timeoutId)
  }
}

export async function submitEmergencySOS(
  location,
  description = 'Simulated Emergency Panic Beacon Activated.',
  disasterType = 'Auto-Detect',
  coords = null,
  idempotencyKey = null,
) {
  const payload = {
    location,
    description,
    disaster_type: disasterType,
    latitude: coords?.latitude ?? null,
    longitude: coords?.longitude ?? null,
  }
  if (idempotencyKey) {
    payload.idempotency_key = idempotencyKey
  }

  const response = await fetch(`${API_BASE}/analyze-sos`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Unable to transmit simulated SOS beacon.')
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

export async function fetchIncidents(severity = '', status = '', isSos = null) {
  const params = new URLSearchParams()
  if (severity && severity !== 'all') params.append('severity', severity)
  if (status && status !== 'all') params.append('status', status)
  if (isSos !== null && isSos !== undefined) params.append('is_sos', String(isSos))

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

export async function fetchClusters(status = '') {
  const params = new URLSearchParams()
  if (status && status !== 'all') params.append('status', status)
  const url = `${API_BASE}/clusters${params.toString() ? `?${params.toString()}` : ''}`
  const response = await fetch(url, {
    headers: { ...getAuthHeaders() },
  })
  if (!response.ok) {
    throw new Error('Failed to load incident clusters.')
  }
  return response.json()
}

export async function fetchClusterDetails(clusterId) {
  const response = await fetch(`${API_BASE}/clusters/${clusterId}`, {
    headers: { ...getAuthHeaders() },
  })
  if (!response.ok) {
    throw new Error(`Failed to load details for Cluster #${clusterId}.`)
  }
  return response.json()
}

export async function confirmClusterMember(clusterId, incidentId, notes = '') {
  const response = await fetch(`${API_BASE}/clusters/${clusterId}/confirm/${incidentId}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ notes }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to confirm cluster member.')
  }
  return response.json()
}

export async function unlinkClusterMember(clusterId, incidentId, notes = '') {
  const response = await fetch(`${API_BASE}/clusters/${clusterId}/unlink/${incidentId}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ notes }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to unlink cluster member.')
  }
  return response.json()
}

export async function fetchDuplicateCandidates(incidentId, radiusMeters = 500, timeWindowMins = 30) {
  const params = new URLSearchParams({
    radius_meters: radiusMeters,
    time_window_mins: timeWindowMins,
  })
  const response = await fetch(`${API_BASE}/clusters/candidates/${incidentId}?${params.toString()}`, {
    headers: { ...getAuthHeaders() },
  })
  if (!response.ok) {
    throw new Error(`Failed to fetch duplicate candidates for Incident #${incidentId}.`)
  }
  return response.json()
}

// ---------------------------------------------------------------------------
// Phase 6: Volunteer and Field Responder Coordination API Endpoints
// ---------------------------------------------------------------------------

export async function registerVolunteer(registrationData) {
  const response = await fetch(`${API_BASE}/volunteers/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(registrationData),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Volunteer registration failed. Please check your inputs.')
  }
  return response.json()
}

export async function fetchMyVolunteerProfile() {
  const response = await fetch(`${API_BASE}/volunteers/me`, {
    headers: { ...getAuthHeaders() },
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to load volunteer profile.')
  }
  return response.json()
}

export async function updateMyVolunteerAvailability(availability) {
  const response = await fetch(`${API_BASE}/volunteers/me/availability`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ availability }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to update availability status.')
  }
  return response.json()
}

export async function fetchMyAssignments() {
  const response = await fetch(`${API_BASE}/volunteers/me/assignments`, {
    headers: { ...getAuthHeaders() },
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to load assigned tasks.')
  }
  return response.json()
}

export async function updateMyAssignmentStatus(assignmentId, newStatus, notes = '') {
  const response = await fetch(`${API_BASE}/volunteers/me/assignments/${assignmentId}/status`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ status: newStatus, notes }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || `Failed to update task to '${newStatus}'.`)
  }
  return response.json()
}

export async function fetchVolunteers(status = '', availability = '', skill = '', serviceArea = '') {
  const params = new URLSearchParams()
  if (status && status !== 'all') params.append('status', status)
  if (availability && availability !== 'all') params.append('availability', availability)
  if (skill) params.append('skill', skill)
  if (serviceArea) params.append('service_area', serviceArea)

  const url = `${API_BASE}/volunteers${params.toString() ? `?${params.toString()}` : ''}`
  const response = await fetch(url, {
    headers: { ...getAuthHeaders() },
  })
  if (!response.ok) {
    throw new Error('Failed to load volunteer roster.')
  }
  return response.json()
}

export async function fetchVolunteerStats() {
  const response = await fetch(`${API_BASE}/volunteers/stats`)
  if (!response.ok) {
    throw new Error('Failed to load volunteer statistics.')
  }
  return response.json()
}

export async function fetchVolunteerServiceAreas() {
  const response = await fetch(`${API_BASE}/volunteers/service-areas`)
  if (!response.ok) {
    throw new Error('Failed to load volunteer service hubs.')
  }
  return response.json()
}

export async function updateVolunteerStatus(volunteerId, status, notes = '') {
  const response = await fetch(`${API_BASE}/volunteers/${volunteerId}/status`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ status, notes }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || `Failed to update volunteer status to '${status}'.`)
  }
  return response.json()
}

export async function fetchVolunteerMatches(incidentId) {
  const response = await fetch(`${API_BASE}/volunteers/match/${incidentId}`, {
    headers: { ...getAuthHeaders() },
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to match volunteers for incident.')
  }
  return response.json()
}

export async function assignVolunteerTask(payload) {
  const response = await fetch(`${API_BASE}/volunteers/assignments`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to dispatch volunteer task assignment.')
  }
  return response.json()
}

export async function fetchAllAssignments(incidentId = null, volunteerId = null, status = '') {
  const params = new URLSearchParams()
  if (incidentId) params.append('incident_id', incidentId)
  if (volunteerId) params.append('volunteer_id', volunteerId)
  if (status && status !== 'all') params.append('status', status)

  const url = `${API_BASE}/volunteers/assignments/all${params.toString() ? `?${params.toString()}` : ''}`
  const response = await fetch(url, {
    headers: { ...getAuthHeaders() },
  })
  if (!response.ok) {
    throw new Error('Failed to load assignment tracking history.')
  }
  return response.json()
}

export async function cancelVolunteerAssignment(assignmentId, notes = '') {
  const response = await fetch(`${API_BASE}/volunteers/assignments/${assignmentId}/cancel`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ notes }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to cancel task assignment.')
  }
  return response.json()
}

export async function fetchPredictionZones() {
  const response = await fetch(`${API_BASE}/api/v2/prediction/zones`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to load synthetic demonstration zones.')
  }
  return response.json()
}

export async function simulateDisasterRisk(params) {
  const response = await fetch(`${API_BASE}/api/v2/prediction/simulate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify(params),
  })
  if (!response.ok) {
    await throwApiError(response, 'Failed to run disaster risk simulation.')
  }
  return response.json()
}

export async function fetchCityTopology() {
  const response = await fetch(`${API_BASE}/api/v2/digital-twin/city`)
  if (!response.ok) {
    await throwApiError(response, 'Failed to load Digital Twin city topology.')
  }
  return response.json()
}

export async function simulateDigitalTwin(params) {
  const response = await fetch(`${API_BASE}/api/v2/digital-twin/simulate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify(params),
  })
  if (!response.ok) {
    await throwApiError(response, 'Failed to execute Digital Twin simulation.')
  }
  return response.json()
}

export async function fetchSavedScenarios() {
  const response = await fetch(`${API_BASE}/api/v2/digital-twin/scenarios`)
  if (!response.ok) {
    await throwApiError(response, 'Failed to fetch saved scenarios.')
  }
  return response.json()
}

export async function saveDigitalTwinScenario(payload) {
  const response = await fetch(`${API_BASE}/api/v2/digital-twin/scenarios`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    await throwApiError(response, 'Failed to save Digital Twin scenario.')
  }
  return response.json()
}

export async function fetchScenarioById(scenarioId) {
  const response = await fetch(`${API_BASE}/api/v2/digital-twin/scenarios/${scenarioId}`)
  if (!response.ok) {
    await throwApiError(response, 'Failed to fetch scenario details.')
  }
  return response.json()
}

export async function fetchOptimizationSummary() {
  const response = await fetch(`${API_BASE}/api/v2/resources/optimization-summary`)
  if (!response.ok) {
    await throwApiError(response, 'Failed to fetch optimization summary.')
  }
  return response.json()
}

export async function optimizeEmergencyResources(params) {
  const response = await fetch(`${API_BASE}/api/v2/resources/optimize`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify(params),
  })
  if (!response.ok) {
    await throwApiError(response, 'Failed to run resource optimization.')
  }
  return response.json()
}

export async function fetchSatelliteInfo() {
  const response = await fetch(`${API_BASE}/api/v2/satellite/info`)
  if (!response.ok) {
    await throwApiError(response, 'Failed to fetch satellite module info.')
  }
  return response.json()
}

export async function analyzeSatelliteImage(file, sensitivity = 1.0) {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('sensitivity', String(sensitivity))

  const response = await fetch(`${API_BASE}/api/v2/satellite/analyze`, {
    method: 'POST',
    headers: {
      ...getAuthHeaders(),
    },
    body: formData,
  })
  if (!response.ok) {
    await throwApiError(response, 'Failed to analyze satellite image.')
  }
  return response.json()
}

export async function fetchExplainabilitySummary() {
  const response = await fetch(`${API_BASE}/api/v2/explainability/summary`)
  if (!response.ok) {
    await throwApiError(response, 'Failed to fetch explainability summary.')
  }
  return response.json()
}

export async function analyzeExplainability(payload) {
  const response = await fetch(`${API_BASE}/api/v2/explainability/analyze`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    await throwApiError(response, 'Failed to analyze explainability.')
  }
  return response.json()
}

// ==========================================
// Phase 7: Smart Analytics 2.0 API Calls
// ==========================================

export async function fetchAnalyticsSummary(scenarioId = null) {
  const url = scenarioId
    ? `${API_BASE}/api/v2/analytics/summary?scenario_id=${scenarioId}`
    : `${API_BASE}/api/v2/analytics/summary`
  const response = await fetch(url)
  if (!response.ok) {
    await throwApiError(response, 'Failed to fetch analytics summary.')
  }
  return response.json()
}

export async function fetchAnalyticsScenarios(limit = 50) {
  const response = await fetch(`${API_BASE}/api/v2/analytics/scenarios?limit=${limit}`)
  if (!response.ok) {
    await throwApiError(response, 'Failed to fetch saved scenarios.')
  }
  return response.json()
}

export async function fetchAnalyticsZones(scenarioId = null, zoneId = null) {
  const params = new URLSearchParams()
  if (scenarioId) params.append('scenario_id', scenarioId)
  if (zoneId) params.append('zone_id', zoneId)
  const qs = params.toString() ? `?${params.toString()}` : ''
  const response = await fetch(`${API_BASE}/api/v2/analytics/zones${qs}`, {
    headers: {
      ...getAuthHeaders(),
    },
  })
  if (!response.ok) {
    await throwApiError(response, 'Failed to fetch zone analytics.')
  }
  return response.json()
}

export async function fetchAnalyticsResources(scenarioId = null, zoneId = null) {
  const params = new URLSearchParams()
  if (scenarioId) params.append('scenario_id', scenarioId)
  if (zoneId) params.append('zone_id', zoneId)
  const qs = params.toString() ? `?${params.toString()}` : ''
  const response = await fetch(`${API_BASE}/api/v2/analytics/resources${qs}`, {
    headers: {
      ...getAuthHeaders(),
    },
  })
  if (!response.ok) {
    await throwApiError(response, 'Failed to fetch resource analytics.')
  }
  return response.json()
}

export async function compareAnalyticsScenarios(scenarioId1, scenarioId2) {
  const response = await fetch(
    `${API_BASE}/api/v2/analytics/compare?scenario_id_1=${scenarioId1}&scenario_id_2=${scenarioId2}`,
    {
      headers: {
        ...getAuthHeaders(),
      },
    }
  )
  if (!response.ok) {
    await throwApiError(response, 'Failed to compare scenarios.')
  }
  return response.json()
}

export function getAnalyticsExportUrl(scenarioId = null, zoneId = null) {
  const params = new URLSearchParams()
  if (scenarioId) params.append('scenario_id', scenarioId)
  if (zoneId) params.append('zone_id', zoneId)
  const token = getToken()
  if (token) params.append('token', token)
  const qs = params.toString() ? `?${params.toString()}` : ''
  return `${API_BASE}/api/v2/analytics/export${qs}`
}

export async function downloadAnalyticsCsv(scenarioId = null, zoneId = null) {
  const url = getAnalyticsExportUrl(scenarioId, zoneId)
  const response = await fetch(url, {
    headers: {
      ...getAuthHeaders(),
    },
  })
  if (!response.ok) {
    await throwApiError(response, 'Failed to export analytics CSV report.')
  }
  const blob = await response.blob()
  const blobUrl = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = blobUrl
  link.download = 'crisismind_analytics_export.csv'
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(blobUrl)
}

// ==========================================
// Phase 2: Weather Intelligence 3.0 API Calls
// ==========================================

export async function fetchCurrentWeather({ latitude = null, longitude = null, zoneId = null, forceRefresh = false } = {}) {
  const params = new URLSearchParams()
  if (latitude !== null && latitude !== undefined) params.append('latitude', String(latitude))
  if (longitude !== null && longitude !== undefined) params.append('longitude', String(longitude))
  if (zoneId) params.append('zone_id', zoneId)
  if (forceRefresh) params.append('force_refresh', 'true')

  const qs = params.toString() ? `?${params.toString()}` : ''
  const response = await fetch(`${API_BASE}/api/v3/weather/current${qs}`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch current weather conditions.')
  }
  return response.json()
}

export async function fetchWeatherForecast({ latitude = null, longitude = null, zoneId = null, hours = 24 } = {}) {
  const params = new URLSearchParams()
  if (latitude !== null && latitude !== undefined) params.append('latitude', String(latitude))
  if (longitude !== null && longitude !== undefined) params.append('longitude', String(longitude))
  if (zoneId) params.append('zone_id', zoneId)
  if (hours) params.append('hours', String(hours))

  const qs = params.toString() ? `?${params.toString()}` : ''
  const response = await fetch(`${API_BASE}/api/v3/weather/forecast${qs}`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch weather forecast.')
  }
  return response.json()
}

export async function fetchWeatherStatus() {
  const response = await fetch(`${API_BASE}/api/v3/weather/status`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch weather service status.')
  }
  return response.json()
}

export async function fetchDigitalTwinZoneWeather() {
  const response = await fetch(`${API_BASE}/api/v2/digital-twin/weather`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch Digital Twin zone weather.')
  }
  return response.json()
}

// ============================================================================

// ============================================================================
// Phase 3: Geospatial Intelligence & Real-World Mapping APIs
// ============================================================================

export async function fetchNearbyIncidents({ latitude, longitude, radiusKm = 10, limit = 100 } = {}) {
  const params = new URLSearchParams()
  if (latitude !== null && latitude !== undefined) params.append('latitude', String(latitude))
  if (longitude !== null && longitude !== undefined) params.append('longitude', String(longitude))
  if (radiusKm !== null && radiusKm !== undefined) params.append('radius_km', String(radiusKm))
  if (limit) params.append('limit', String(limit))

  const qs = params.toString() ? ('?' + params.toString()) : ''
  const response = await fetch(API_BASE + '/api/v3/geospatial/incidents/nearby' + qs, {
    headers: getAuthHeaders(),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch nearby incidents.')
  }
  return response.json()
}

export async function calculateGeoDistance(lat1, lon1, lat2, lon2) {
  const params = new URLSearchParams({
    lat1: String(lat1),
    lon1: String(lon1),
    lat2: String(lat2),
    lon2: String(lon2),
  })
  const response = await fetch(API_BASE + '/api/v3/geospatial/distance?' + params.toString())
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to calculate geographic distance.')
  }
  return response.json()
}

export async function analyzeGeoClusters(points, radiusKm = 2.0) {
  const response = await fetch(API_BASE + '/api/v3/geospatial/clusters', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ points, radius_km: radiusKm }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to analyze geographic clusters.')
  }
  return response.json()
}

export async function fetchGeoContext({ latitude, longitude, radiusKm = 3.0, forceRefresh = false, includeWeather = true } = {}) {
  const params = new URLSearchParams()
  if (latitude !== null && latitude !== undefined) params.append('latitude', String(latitude))
  if (longitude !== null && longitude !== undefined) params.append('longitude', String(longitude))
  if (radiusKm) params.append('radius_km', String(radiusKm))
  if (forceRefresh) params.append('force_refresh', 'true')
  if (!includeWeather) params.append('include_weather', 'false')

  const qs = params.toString() ? ('?' + params.toString()) : ''
  const response = await fetch(API_BASE + '/api/v3/geospatial/context' + qs)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch geographic context.')
  }
  return response.json()
}

export async function fetchGeoStatus() {
  const response = await fetch(API_BASE + '/api/v3/geospatial/status')
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch geospatial service status.')
  }
  return response.json()
}

// ============================================================================
// Phase 4: Evaluated AI/ML Prediction Engine APIs
// ============================================================================

export async function runMLPrediction(features) {
  const response = await fetch(API_BASE + '/api/v3/ml/predict', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(features),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to execute ML flood risk prediction.')
  }
  return response.json()
}

export async function fetchMLModelInfo() {
  const response = await fetch(API_BASE + '/api/v3/ml/model-info')
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch ML model information.')
  }
  return response.json()
}

export async function fetchMLEvaluation() {
  const response = await fetch(API_BASE + '/api/v3/ml/evaluation')
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch ML model evaluation metrics.')
  }
  return response.json()
}

export async function fetchMLStatus() {
  const response = await fetch(API_BASE + '/api/v3/ml/status')
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch ML service status.')
  }
  return response.json()
}

export async function triggerMLRetrain({ nSamples = 3000, seed = 42 } = {}) {
  const response = await fetch(API_BASE + '/api/v3/ml/retrain', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ n_samples: nSamples, seed }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to trigger ML pipeline retraining.')
  }
  return response.json()
}



// ==============================================================================
// PHASE 5: HUMAN-REVIEWED EMERGENCY COORDINATION API OPERATIONS
// ==============================================================================

export async function fetchCoordinationReviews({
  status,
  disaster,
  severity,
  page = 1,
  limit = 50,
} = {}) {
  const params = new URLSearchParams()
  if (status && status !== 'all') params.append('status', status)
  if (disaster && disaster !== 'all') params.append('disaster', disaster)
  if (severity && severity !== 'all') params.append('severity', severity)
  if (page) params.append('page', String(page))
  if (limit) params.append('limit', String(limit))

  const qs = params.toString() ? `?${params.toString()}` : ''
  const response = await fetch(`${API_BASE}/api/v3/coordination/reviews${qs}`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch incident reviews.')
  }
  return response.json()
}

export async function fetchCoordinationReviewDetail(reviewId) {
  const response = await fetch(`${API_BASE}/api/v3/coordination/reviews/${reviewId}`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || `Failed to fetch incident review #${reviewId}.`)
  }
  return response.json()
}

export async function updateCoordinationReviewStatus(reviewId, status, comments = '') {
  const response = await fetch(`${API_BASE}/api/v3/coordination/reviews/${reviewId}/status`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ status, comments }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to update review status.')
  }
  return response.json()
}

export async function addCoordinationReviewComment(reviewId, comment) {
  const response = await fetch(`${API_BASE}/api/v3/coordination/reviews/${reviewId}/comments`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ comment }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to record review comment.')
  }
  return response.json()
}

export async function fetchCoordinationAssignments({ incidentId, status } = {}) {
  const params = new URLSearchParams()
  if (incidentId) params.append('incident_id', String(incidentId))
  if (status && status !== 'all') params.append('status', status)

  const qs = params.toString() ? `?${params.toString()}` : ''
  const response = await fetch(`${API_BASE}/api/v3/coordination/assignments${qs}`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch simulated assignments.')
  }
  return response.json()
}

export async function createCoordinationAssignment({
  incidentId,
  reviewId,
  resourceId = null,
  volunteerId = null,
  category = 'General Response',
  status = 'Proposed',
  notes = '',
}) {
  const response = await fetch(`${API_BASE}/api/v3/coordination/assignments`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({
      incident_id: incidentId,
      review_id: reviewId,
      resource_id: resourceId || null,
      volunteer_id: volunteerId ? Number(volunteerId) : null,
      category,
      status,
      notes,
    }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to create simulated assignment.')
  }
  return response.json()
}

export async function updateCoordinationAssignmentStatus(assignmentId, status, notes = '') {
  const response = await fetch(`${API_BASE}/api/v3/coordination/assignments/${assignmentId}/status`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify({ status, notes }),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to update assignment status.')
  }
  return response.json()
}

export async function fetchCoordinationActivity({ incidentId, page = 1, limit = 50 } = {}) {
  const params = new URLSearchParams()
  if (incidentId) params.append('incident_id', String(incidentId))
  if (page) params.append('page', String(page))
  if (limit) params.append('limit', String(limit))

  const qs = params.toString() ? `?${params.toString()}` : ''
  const response = await fetch(`${API_BASE}/api/v3/coordination/activity${qs}`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch coordination activity log.')
  }
  return response.json()
}

export async function fetchCoordinationTelemetry() {
  const response = await fetch(`${API_BASE}/api/v3/coordination/telemetry`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch coordination telemetry.')
  }
  return response.json()
}


// -----------------------------------------------------------------------------
// Phase 7: Monitoring & Operational Telemetry Client APIs
// -----------------------------------------------------------------------------

export async function fetchMonitoringHealth() {
  const response = await fetch(`${API_BASE}/api/v3/monitoring/health`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch monitoring health.')
  }
  return response.json()
}

export async function fetchMonitoringReadiness() {
  const response = await fetch(`${API_BASE}/api/v3/monitoring/readiness`)
  const data = await response.json().catch(() => ({}))
  return { ...data, statusCode: response.status }
}

export async function fetchMonitoringDependencies() {
  const response = await fetch(`${API_BASE}/api/v3/monitoring/dependencies`)
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch monitoring dependencies.')
  }
  return response.json()
}

export async function fetchMonitoringMetrics() {
  const response = await fetch(`${API_BASE}/api/v3/monitoring/metrics`, {
    headers: { ...getAuthHeaders() },
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.detail || 'Failed to fetch operational metrics.')
  }
  return response.json()
}
