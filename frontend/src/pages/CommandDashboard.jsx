import { useEffect, useState, useMemo, useCallback } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import AIAnalysisCard from '../components/AIAnalysisCard.jsx'
import AlertBadge from '../components/AlertBadge.jsx'
import AlertModal from '../components/AlertModal.jsx'
import AlertsPage from '../components/AlertsPage.jsx'
import ImageUpload from '../components/ImageUpload.jsx'
import IncidentHistory from '../components/IncidentHistory.jsx'
import MapView from '../components/MapView.jsx'
import ResourceRecommendationCard from '../components/ResourceRecommendationCard.jsx'
import SimulationPanel from '../components/SimulationPanel.jsx'
import VisionAnalysisCard from '../components/VisionAnalysisCard.jsx'
import WeatherWidget from '../components/WeatherWidget.jsx'
import DuplicateDetectionPanel from '../components/DuplicateDetectionPanel.jsx'
import VolunteerManagementPanel from '../components/VolunteerManagementPanel.jsx'
import AdminVoiceAssistant from '../components/AdminVoiceAssistant.jsx'
import { getCurrentUser, logout } from '../services/authService.js'
import { fetchClusters, fetchIncidents, submitEmergencyReport, updateIncidentStatus } from '../services/apiService.js'
import { dismissAlert as dismissFirestoreAlert, saveEmergencyReport } from '../services/firestoreService.js'
import { useEmergencySocket } from '../hooks/useEmergencySocket.js'
import './CommandDashboard.css'
import '../components/CrisisMap.css'

const disasterIcons = {
  Flood: '🌊',
  Fire: '🔥',
  Earthquake: '🏚️',
  Cyclone: '🌀',
}

const factorLabels = {
  severity: 'Severity',
  people_at_risk: 'People at risk',
  urgency: 'Urgency',
  vulnerable_people: 'Vulnerable people',
  accessibility: 'Hazard / Access',
  visual_adjustment: 'Visual Signal',
  sos_beacon: 'SOS Panic Beacon',
  operational_cap: 'Ceiling Calibration',
}

function formatPeopleAtRisk(nlpAnalysis) {
  if (!nlpAnalysis || nlpAnalysis.people_at_risk === null) {
    return 'Not reported'
  }
  const unit = nlpAnalysis.people_at_risk_unit || 'people'
  const estimate = nlpAnalysis.people_at_risk_estimated ? ' (estimated)' : ''
  return `${nlpAnalysis.people_at_risk} ${unit}${estimate}`
}

const resourceIcons = {
  'Rescue Boat': '🚤',
  'Rescue Team': '🛟',
  'Medical Team': '⚕',
  Ambulance: '✚',
  'Road Clearance Team': '⚠',
  'Emergency Supply Vehicle': '▣',
  'Shelter Support Team': '⌂',
  'Fire Brigade': '🚒',
  'HazMat Team': '☣',
  'USAR Team': '🏗️',
  'Canine Unit': '🐕',
  'Structural Assessment Team': '📐',
  'Tree Clearance Crew': '🪓',
  'Emergency Power Unit': '⚡',
  'Evacuation Transport': '🚌',
}

export default function CommandDashboard() {
  const [location, setLocation] = useState('')
  const [description, setDescription] = useState('')
  const [analysis, setAnalysis] = useState(null)
  const [error, setError] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [incidents, setIncidents] = useState([])
  const [selectedIncidentId, setSelectedIncidentId] = useState(null)
  const [imageFile, setImageFile] = useState(null)
  const [visionAnalysis, setVisionAnalysis] = useState(null)
  const [firestoreError, setFirestoreError] = useState('')
  const [historyRefreshToken, setHistoryRefreshToken] = useState(0)
  const [alerts, setAlerts] = useState([])
  const [activeAlert, setActiveAlert] = useState(null)
  const [isAlertsOpen, setIsAlertsOpen] = useState(false)

  // Filters state
  const [severityFilter, setSeverityFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [disasterFilter, setDisasterFilter] = useState('all')
  const [sosOnlyFilter, setSosOnlyFilter] = useState(false)
  const [intakeDisaster, setIntakeDisaster] = useState('Auto-Detect')
  const [searchQuery, setSearchQuery] = useState('')
  const [statusUpdating, setStatusUpdating] = useState(false)
  const [liveToast, setLiveToast] = useState(null)
  const [clusters, setClusters] = useState([])

  const navigate = useNavigate()
  const user = getCurrentUser()

  useEffect(() => {
    if (!liveToast) return
    const timer = setTimeout(() => setLiveToast(null), 6000)
    return () => clearTimeout(timer)
  }, [liveToast])

  const refreshClusters = useCallback(async () => {
    try {
      const data = await fetchClusters()
      if (Array.isArray(data.clusters)) {
        setClusters(data.clusters)
      }
    } catch (err) {
      console.warn('Unable to load incident clusters:', err)
    }
  }, [])

  const handleWebSocketEvent = useCallback((event) => {
    if (event.type === 'INCIDENT_CREATED') {
      const inc = event.data
      const formatted = {
        id: inc.incident_id || inc.id,
        incident_id: inc.incident_id || inc.id,
        location: inc.location,
        latitude: inc.latitude,
        longitude: inc.longitude,
        coordinates_available: inc.coordinates_available,
        disaster: inc.disaster,
        crisis_score: inc.crisis_score,
        severity: inc.severity,
        status: inc.status || 'reported',
        description: inc.description,
        analysis: inc.analysis || {},
        factors: inc.factors || {},
        explanation: inc.explanation || [],
        recommendation: inc.recommendation,
        recommended_resources: inc.recommended_resources || [],
        resource_recommendation: inc.resource_recommendation,
        resource_summary: inc.resource_summary,
        weather: inc.weather,
        ai_analysis: inc.ai_analysis,
        image_analysis: inc.image_analysis,
        is_sos: Boolean(inc.is_sos),
        report_type: inc.report_type || (inc.is_sos ? 'sos' : 'standard'),
        created_at: inc.created_at,
      }

      setIncidents((prev) => [formatted, ...prev.filter((i) => i.id !== formatted.id)])
      refreshClusters()
      setLiveToast({
        id: event.event_id,
        type: 'INCIDENT_CREATED',
        title: inc.is_sos
          ? `🚨 LIVE SOS BEACON ACTIVATED (${inc.disaster || 'Emergency'})`
          : `🚨 Live Alert: New ${inc.severity || 'Critical'} Incident`,
        location: inc.location || 'Unknown location',
        description: inc.description || 'Emergency assistance requested.',
      })
    } else if (event.type === 'INCIDENT_STATUS_UPDATED') {
      const { incident_id, status } = event.data
      setIncidents((prev) =>
        prev.map((inc) => (Number(inc.id) === Number(incident_id) ? { ...inc, status } : inc))
      )
      setAnalysis((prev) =>
        prev && Number(prev.id || prev.incident_id) === Number(incident_id) ? { ...prev, status } : prev
      )
      refreshClusters()
      setLiveToast({
        id: event.event_id,
        type: 'STATUS_UPDATED',
        title: `Incident #${incident_id} Status Updated`,
        location: `Status: ${String(status).toUpperCase()}`,
        description: `Operational status revised by responder dispatch.`,
      })
    } else if (
      event.type === 'CLUSTER_CREATED' ||
      event.type === 'CLUSTER_UPDATED' ||
      event.type === 'CLUSTER_MEMBER_CONFIRMED' ||
      event.type === 'CLUSTER_MEMBER_UNLINKED'
    ) {
      refreshClusters()
    }
  }, [refreshClusters])

  const handleSnapshotSync = useCallback(async () => {
    try {
      const incidentsData = await fetchIncidents()
      if (Array.isArray(incidentsData.incidents)) {
        setIncidents(incidentsData.incidents)
      }
      refreshClusters()
    } catch (loadError) {
      console.warn('Unable to synchronize incident snapshot:', loadError)
    }
  }, [refreshClusters])

  const { connectionStatus, reconnect } = useEmergencySocket({
    onEvent: handleWebSocketEvent,
    onSnapshotSync: handleSnapshotSync,
  })

  useEffect(() => {
    async function loadData() {
      try {
        const incidentsData = await fetchIncidents()
        if (Array.isArray(incidentsData.incidents)) {
          setIncidents(incidentsData.incidents)
          if (incidentsData.incidents.length > 0) {
            setSelectedIncidentId(incidentsData.incidents[0].id)
          }
        }
        refreshClusters()
      } catch (loadError) {
        console.warn('Unable to load stored incidents:', loadError)
      }
    }

    loadData()
  }, [historyRefreshToken, refreshClusters])

  const filteredIncidents = useMemo(() => {
    return incidents.filter((incident) => {
      if (sosOnlyFilter && !incident.is_sos) {
        return false
      }
      if (severityFilter !== 'all' && String(incident.severity || '').toLowerCase() !== severityFilter.toLowerCase()) {
        return false
      }
      if (statusFilter !== 'all' && String(incident.status || 'reported').toLowerCase() !== statusFilter.toLowerCase()) {
        return false
      }
      if (disasterFilter !== 'all' && String(incident.disaster || 'Flood').toLowerCase() !== disasterFilter.toLowerCase()) {
        return false
      }
      if (searchQuery.trim()) {
        const query = searchQuery.toLowerCase()
        const loc = String(incident.location || '').toLowerCase()
        const desc = String(incident.description || '').toLowerCase()
        return loc.includes(query) || desc.includes(query)
      }
      return true
    })
  }, [incidents, severityFilter, statusFilter, disasterFilter, sosOnlyFilter, searchQuery])

  const selectedIncident = incidents.find((inc) => String(inc.id) === String(selectedIncidentId))

  const criticalIncidentCount = incidents.filter((incident) => incident.severity === 'Critical').length
  const sosIncidentCount = incidents.filter((incident) => incident.is_sos).length
  const unreadAlertCount = alerts.filter((alert) => !alert.read).length
  const dashboardStats = [
    { label: 'Critical Incidents', value: String(criticalIncidentCount).padStart(2, '0'), tone: 'critical', source: 'Live Database' },
    { label: 'People at Risk', value: '127', tone: 'warning', source: 'Current Estimate' },
    { label: 'Active Incidents', value: String(incidents.length).padStart(2, '0'), tone: 'info', source: 'SQLite database' },
    { label: 'Rescue Shelters', value: '06', tone: 'safe', source: 'Regional Assets' },
  ]

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setAnalysis(null)
    setFirestoreError('')

    if (!location.trim() || !description.trim()) {
      setError('Please provide both the location and emergency description.')
      return
    }

    setIsLoading(true)
    try {
      const data = await submitEmergencyReport(location.trim(), description.trim(), imageFile, intakeDisaster)

      const incident = {
        id: data.incident_id || data.id || Date.now(),
        location: data.location,
        latitude: data.latitude,
        longitude: data.longitude,
        coordinates_available: data.coordinates_available,
        disaster: data.disaster,
        crisis_score: data.crisis_score,
        severity: data.severity,
        factors: data.factors,
        explanation: data.explanation,
        recommendation: data.recommendation,
        analysis: data.analysis,
        recommended_resources: data.recommended_resources,
        resource_recommendation: data.resource_recommendation,
        weather: data.weather,
        emergency_alert: data.emergency_alert,
        image_analysis: data.image_analysis,
        ai_analysis: data.ai_analysis,
        description: data.description || description.trim(),
        status: data.status || 'reported',
        tracking_token: data.tracking_token || '',
        created_at: data.created_at,
      }

      try {
        await saveEmergencyReport(incident)
        setHistoryRefreshToken((currentToken) => currentToken + 1)
      } catch (saveErr) {
        setFirestoreError(saveErr.message || 'Error syncing incident.')
      }

      setAnalysis(data)
      if (data.image_analysis) {
        setVisionAnalysis(data.image_analysis)
      }
      setIncidents((currentIncidents) => [incident, ...currentIncidents.filter((i) => i.id !== incident.id)])
      setSelectedIncidentId(incident.id)

      if (data.emergency_alert) {
        const alert = { ...data.emergency_alert, read: false }
        setAlerts((currentAlerts) => [alert, ...currentAlerts.filter((item) => item.alert_id !== alert.alert_id)])
        if (alert.severity === 'CRITICAL') setActiveAlert(alert)
      }
    } catch (requestError) {
      setError(requestError.message || 'Unable to submit incident.')
    } finally {
      setIsLoading(false)
    }
  }

  async function handleStatusChange(newStatus) {
    if (!selectedIncidentId) return
    setStatusUpdating(true)
    try {
      await updateIncidentStatus(selectedIncidentId, newStatus)
      setIncidents((prev) =>
        prev.map((inc) => (String(inc.id) === String(selectedIncidentId) ? { ...inc, status: newStatus } : inc)),
      )
    } catch (err) {
      alert(`Unable to update status: ${err.message}`)
    } finally {
      setStatusUpdating(false)
    }
  }

  function handleDismissAlert(alertId) {
    setAlerts((currentAlerts) =>
      currentAlerts.map((alert) => (String(alert.alert_id || alert.id) === String(alertId) ? { ...alert, read: true } : alert)),
    )
    setActiveAlert((currentAlert) => (String(currentAlert?.alert_id || currentAlert?.id) === String(alertId) ? null : currentAlert))
    dismissFirestoreAlert(alertId).catch(() => {})
  }

  function handleLogout() {
    logout()
    navigate('/')
  }

  return (
    <div className={`command-dashboard-shell ${activeAlert?.severity === 'CRITICAL' ? 'emergency-mode' : ''}`}>
      <header className="command-topbar">
        <div className="brand-group">
          <Link to="/" className="topbar-logo">
            <span className="brand-mark" aria-hidden="true">✦</span>
            <div>
              <p className="brand-name">CRISIS MIND</p>
              <p className="brand-tagline">COMMAND CENTER · TACTICAL DISPATCH</p>
            </div>
          </Link>
        </div>

        <div className="command-actions">
          <Link to="/report" className="link-public-portal">
            Public Citizen Portal ↗
          </Link>
          <div className={`ws-status-badge ${connectionStatus.toLowerCase()}`} title={`WebSocket: ${connectionStatus}`}>
            <span className="ws-dot" aria-hidden="true" />
            <span>
              {connectionStatus === 'CONNECTED'
                ? 'LIVE RADAR ACTIVE'
                : connectionStatus === 'RECONNECTING'
                ? 'RECONNECTING…'
                : connectionStatus}
            </span>
            {connectionStatus !== 'CONNECTED' && (
              <button type="button" onClick={reconnect} className="ws-reconnect-btn" title="Reconnect live stream">
                ↺
              </button>
            )}
          </div>
          <AlertBadge unreadCount={unreadAlertCount} onOpen={() => setIsAlertsOpen(true)} />

          <div className="user-profile-badge">
            <span className="user-avatar" aria-hidden="true">👤</span>
            <div className="user-text-info">
              <span className="user-name">{user?.full_name || 'Commander'}</span>
              <span className="user-role-label">{user?.role?.toUpperCase() || 'RESPONDER'}</span>
            </div>
            <button type="button" className="btn-logout-small" onClick={handleLogout} title="Sign Out">
              Sign Out
            </button>
          </div>
        </div>
      </header>

      {(!navigator.onLine || connectionStatus === 'DISCONNECTED') && (
        <div className="offline-command-banner" role="alert">
          <span className="offline-banner-icon">⚠️</span>
          <div className="offline-banner-text">
            <strong>OFFLINE / DISPATCH RADAR PAUSED:</strong> Live emergency telemetry and WebSocket streams are disconnected. Showing last verified local cache. Tactical dispatches and status changes require an active connection.
          </div>
          {connectionStatus !== 'CONNECTED' && (
            <button type="button" onClick={reconnect} className="btn-banner-reconnect">
              Reconnect Radar
            </button>
          )}
        </div>
      )}

      {liveToast && (
        <div className="live-toast-banner" role="alert">
          <span className="toast-icon" aria-hidden="true">📡</span>
          <div className="toast-body">
            <strong>{liveToast.title}</strong>
            <p>{liveToast.location} — {liveToast.description}</p>
          </div>
          <button
            type="button"
            onClick={() => setLiveToast(null)}
            className="toast-close"
            aria-label="Dismiss alert"
          >
            ✕
          </button>
        </div>
      )}

      <AlertModal alert={activeAlert} onDismiss={handleDismissAlert} />

      <main className="dashboard-main-content">
        <section className="dashboard-intro">
          <div className="intro-title-block">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem' }}>
              <div>
                <p className="eyebrow">URBAN FLOOD & EMERGENCY RESPONSE RADAR</p>
                <h1>Emergency Incident Command Center</h1>
              </div>
              <span className="badge-simulation-notice" role="status">
                ACADEMIC DECISION SUPPORT PROTOTYPE
              </span>
            </div>
            <p>Real-time AI triage classification, situational awareness, and proximity resource dispatch.</p>
          </div>
        </section>

        <section className="stat-grid" aria-label="Incident summary counters">
          {dashboardStats.map((stat) => (
            <article className="stat-card" key={stat.label}>
              <span className={`stat-dot ${stat.tone}`} aria-hidden="true" />
              <p>{stat.label}</p>
              <strong>{stat.value}</strong>
              <small>{stat.source}</small>
            </article>
          ))}
        </section>

        {/* Operational Filter Bar */}
        <section className="command-filter-toolbar" aria-label="Incident filters">
          <div className="filter-group">
            <label htmlFor="filter-priority">Priority Filter:</label>
            <select
              id="filter-priority"
              className="filter-select"
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
            >
              <option value="all">All Priorities</option>
              <option value="Critical">🔴 Critical</option>
              <option value="High">🟠 High</option>
              <option value="Moderate">🟡 Moderate</option>
              <option value="Low">🟢 Low</option>
            </select>
          </div>

          <div className="filter-group">
            <label htmlFor="filter-disaster">Disaster Type:</label>
            <select
              id="filter-disaster"
              className="filter-select"
              value={disasterFilter}
              onChange={(e) => setDisasterFilter(e.target.value)}
            >
              <option value="all">All Disasters</option>
              <option value="Flood">🌊 Flood</option>
              <option value="Fire">🔥 Fire</option>
              <option value="Earthquake">🏚️ Earthquake</option>
              <option value="Cyclone">🌀 Cyclone</option>
            </select>
          </div>

          <div className="filter-group">
            <label htmlFor="filter-status">Status Filter:</label>
            <select
              id="filter-status"
              className="filter-select"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="all">All Statuses</option>
              <option value="reported">Reported</option>
              <option value="responding">Responding</option>
              <option value="resolved">Resolved</option>
              <option value="verified">Verified</option>
            </select>
          </div>

          <div className="filter-group search-filter">
            <label htmlFor="filter-search">Search Location / Keyword:</label>
            <input
              id="filter-search"
              type="text"
              className="filter-input"
              placeholder="Search reports..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>

          <div className="filter-group">
            <button
              type="button"
              className={`filter-sos-btn ${sosOnlyFilter ? 'active' : ''}`}
              onClick={() => setSosOnlyFilter((prev) => !prev)}
              title="Filter to simulated GPS SOS beacons only"
            >
              🚨 SOS Beacons ({sosIncidentCount})
            </button>
          </div>

          <div className="filter-summary">
            Showing <strong>{filteredIncidents.length}</strong> of {incidents.length} incidents
          </div>
        </section>

        {/* Status Action Toolbar for Active Selected Incident */}
        {selectedIncident && (
          <section className="selected-incident-status-bar">
            <div className="status-bar-info">
              <span className="status-label-badge">ACTIVE INCIDENT #{selectedIncident.id}</span>
              {selectedIncident.is_sos && (
                <span className="sos-beacon-live-badge">
                  🚨 SIMULATED SOS
                </span>
              )}
              <strong>{selectedIncident.location}</strong>
              <span className={`incident-current-status ${String(selectedIncident.status || 'reported').toLowerCase()}`}>
                STATUS: {String(selectedIncident.status || 'reported').toUpperCase()}
              </span>
            </div>
            <div className="status-action-buttons">
              <button
                type="button"
                className="status-btn responding"
                disabled={statusUpdating || selectedIncident.status === 'responding'}
                onClick={() => handleStatusChange('responding')}
              >
                Mark as Responding
              </button>
              <button
                type="button"
                className="status-btn resolved"
                disabled={statusUpdating || selectedIncident.status === 'resolved'}
                onClick={() => handleStatusChange('resolved')}
              >
                Mark as Resolved
              </button>
              <button
                type="button"
                className="status-btn verified"
                disabled={statusUpdating || selectedIncident.status === 'verified'}
                onClick={() => handleStatusChange('verified')}
              >
                Verify Report
              </button>
            </div>
          </section>
        )}

        <div className="workspace">
          {/* Dispatcher Manual Entry Form */}
          <form className="report-card" onSubmit={handleSubmit}>
            <div className="section-heading">
              <p className="eyebrow">DISPATCHER ENTRY</p>
              <h2>Log / Analyze Incident</h2>
              <p>Enter new field emergency report for instant multi-factor assessment.</p>
            </div>

            <label htmlFor="intake-disaster">Disaster Category</label>
            <select
              id="intake-disaster"
              className="form-input"
              style={{ marginBottom: '1rem' }}
              value={intakeDisaster}
              onChange={(e) => setIntakeDisaster(e.target.value)}
              disabled={isLoading}
            >
              <option value="Auto-Detect">Auto-Detect (AI Classification)</option>
              <option value="Flood">🌊 Flood</option>
              <option value="Fire">🔥 Fire</option>
              <option value="Earthquake">🏚️ Earthquake</option>
              <option value="Cyclone">🌀 Cyclone</option>
            </select>

            <label htmlFor="location">Location</label>
            <input
              id="location"
              name="location"
              type="text"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="e.g. Connaught Place, New Delhi"
              disabled={isLoading}
              required
            />

            <label htmlFor="description">Situation Description</label>
            <textarea
              id="description"
              name="description"
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe situation: water level, number of people trapped, elderly or medical need..."
              disabled={isLoading}
              required
            />

            <ImageUpload
              onFileChange={setImageFile}
              onVisionAnalysis={setVisionAnalysis}
            />

            {error && <p className="message error" role="alert">{error}</p>}
            {firestoreError && <p className="message warning">{firestoreError}</p>}

            <button type="submit" disabled={isLoading}>
              {isLoading ? 'Analyzing with Gemini & NLP…' : 'Analyze & Dispatch'}
            </button>
          </form>

          {/* AI Analysis Result */}
          {analysis && (
            <article className="result-card" aria-labelledby="analysis-heading">
              <div className="section-heading">
                <p className="eyebrow">AI ASSESSMENT</p>
                <h2 id="analysis-heading">Emergency Triage Intelligence</h2>
              </div>

              <div className="score-hero">
                <div>
                  <p className="score-label">CRISIS PRIORITY SCORE</p>
                  <p className="score-value">{analysis.crisis_score}<span className="score-max">/100</span></p>
                </div>
                <div className="severity-badge-wrapper">
                  <span className={`severity-badge ${analysis.severity.toLowerCase()}`}>
                    {analysis.severity} Priority
                  </span>
                  {analysis.priority_rank && (
                    <span className="priority-rank-chip">Rank #{analysis.priority_rank}</span>
                  )}
                </div>
              </div>

              <div className="metrics-grid">
                <div>
                  <small>Disaster Type</small>
                  <strong>{disasterIcons[analysis.disaster] || '⚠️'} {analysis.disaster || 'Flood'}</strong>
                </div>
                <div>
                  <small>People at Risk</small>
                  <strong>{formatPeopleAtRisk(analysis.analysis)}</strong>
                </div>
                <div>
                  <small>Urgency</small>
                  <strong>{analysis.analysis?.urgency || 'Moderate'}</strong>
                </div>
                <div>
                  <small>Status</small>
                  <strong className="status-val-chip">{analysis.status || 'Reported'}</strong>
                </div>
              </div>

              <div className="factor-breakdown">
                <p className="breakdown-title">Explainable Factor Breakdown</p>
                {Object.entries(analysis.factors || {}).map(([key, val]) => (
                  <div className="factor-row" key={key}>
                    <span className="factor-label">{factorLabels[key] || key}</span>
                    <span className="factor-score">{val > 0 ? `+${val}` : val} pts</span>
                  </div>
                ))}
              </div>

              {analysis.explanation?.length > 0 && (
                <div className="explanation-block">
                  <p className="breakdown-title">Assessment Reasoning</p>
                  <ul>
                    {analysis.explanation.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
            </article>
          )}

          {/* Gemini AI Detailed Card */}
          {analysis?.ai_analysis && (
            <AIAnalysisCard
              aiAnalysis={analysis.ai_analysis}
              severity={analysis.severity}
              disaster={analysis.disaster}
            />
          )}

          {/* Gemini Vision Card */}
          {visionAnalysis && (
            <VisionAnalysisCard visionAnalysis={visionAnalysis} />
          )}

          {/* Weather Widget */}
          <WeatherWidget weather={analysis?.weather || null} />

          {/* Proximity Resource Recommendation */}
          {analysis?.resource_recommendation && (
            <ResourceRecommendationCard
              recommendation={analysis.resource_recommendation}
              resourceIcons={resourceIcons}
            />
          )}

          {/* Spatiotemporal Duplicate Detection & Incident Clusters */}
          <DuplicateDetectionPanel
            clusters={clusters}
            onSelectIncident={(id) => setSelectedIncidentId(id)}
            onRefreshClusters={refreshClusters}
          />

          {/* Leaflet Incident Map */}
          <MapView
            incidents={filteredIncidents}
            clusters={clusters}
            activeIncidentId={selectedIncidentId}
            onSelectIncident={(id) => setSelectedIncidentId(id)}
          />

          {/* Volunteer and Field Responder Coordination Panel */}
          <VolunteerManagementPanel
            incidents={incidents}
            activeIncidentId={selectedIncidentId}
          />

          {/* What-If Simulation Panel */}
          <SimulationPanel
            incidents={incidents}
            activeIncidentId={selectedIncidentId}
            onSelectIncident={(id) => setSelectedIncidentId(id)}
          />

          {/* Incident History List */}
          <IncidentHistory
            refreshToken={historyRefreshToken}
            incidentsList={filteredIncidents}
            onSelectIncident={(id) => setSelectedIncidentId(id)}
          />
        </div>
      </main>

      {isAlertsOpen && (
        <AlertsPage
          alerts={alerts}
          refreshToken={historyRefreshToken}
          onDismiss={handleDismissAlert}
          onClose={() => setIsAlertsOpen(false)}
        />
      )}

      {/* Multilingual Read-Only Admin Voice Assistant */}
      <AdminVoiceAssistant />
    </div>
  )
}
