import { useEffect, useState } from 'react'
import './App.css'
import './components/CrisisMap.css'
import AIAnalysisCard from './components/AIAnalysisCard.jsx'
import AlertBadge from './components/AlertBadge.jsx'
import AlertModal from './components/AlertModal.jsx'
import AlertsPage from './components/AlertsPage.jsx'
import ImageUpload from './components/ImageUpload.jsx'
import IncidentHistory from './components/IncidentHistory.jsx'
import MapView from './components/MapView.jsx'
import ResourceRecommendationCard from './components/ResourceRecommendationCard.jsx'
import SimulationPanel from './components/SimulationPanel.jsx'
import VisionAnalysisCard from './components/VisionAnalysisCard.jsx'
import WeatherWidget from './components/WeatherWidget.jsx'
import { dismissAlert as dismissFirestoreAlert, saveEmergencyReport } from './services/firestoreService.js'

const API_URL = 'http://127.0.0.1:8000/analyze-report'
const IMAGE_API_URL = 'http://127.0.0.1:8000/analyze-report-with-image'
const INCIDENTS_API_URL = 'http://127.0.0.1:8000/incidents'

const factorLabels = {
  severity: 'Severity',
  people_at_risk: 'People at risk',
  urgency: 'Urgency',
  vulnerable_people: 'Vulnerable people',
  accessibility: 'Road / access',
}

const _factorMaxScores = {
  severity: 30,
  people_at_risk: 25,
  urgency: 20,
  vulnerable_people: 15,
  accessibility: 10,
}

function formatPeopleAtRisk(nlpAnalysis) {
  if (nlpAnalysis.people_at_risk === null) {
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
}

function App() {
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

  useEffect(() => {
    async function loadInitialData() {
      try {
        const incidentsRes = await fetch(INCIDENTS_API_URL)
        if (incidentsRes.ok) {
          const incidentsData = await incidentsRes.json()
          if (Array.isArray(incidentsData.incidents)) {
            setIncidents(incidentsData.incidents)
            if (incidentsData.incidents.length > 0) {
              setSelectedIncidentId(incidentsData.incidents[0].id)
            }
          }
        }
      } catch (loadError) {
        console.warn('Unable to load stored incidents or resources:', loadError)
      }
    }

    loadInitialData()
  }, [])

  const criticalIncidentCount = incidents.filter((incident) => incident.severity === 'Critical').length
  const unreadAlertCount = alerts.filter((alert) => !alert.read).length
  const dashboardStats = [
    { label: 'Critical Incidents', value: String(criticalIncidentCount).padStart(2, '0'), tone: 'critical', source: 'SQLite database' },
    { label: 'People at Risk', value: '127', tone: 'warning', source: 'Demo data' },
    { label: 'Active Incidents', value: String(incidents.length).padStart(2, '0'), tone: 'info', source: 'SQLite database' },
    { label: 'Shelters', value: '06', tone: 'safe', source: 'Demo data' },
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
      const response = imageFile
        ? await fetch(IMAGE_API_URL, {
          method: 'POST',
          body: (() => {
            const formData = new FormData()
            formData.append('location', location.trim())
            formData.append('description', description.trim())
            formData.append('image', imageFile)
            return formData
          })(),
        })
        : await fetch(API_URL, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ location: location.trim(), description: description.trim() }),
        })

      const data = await response.json()
      if (!response.ok) {
        const errorMsg = typeof data.detail === 'string'
          ? data.detail
          : (data.detail?.[0]?.msg || 'The report could not be analyzed.')
        throw new Error(errorMsg)
      }

      const incident = {
        id: data.incident_id || data.id || globalThis.crypto?.randomUUID?.() || `${Date.now()}-${incidents.length}`,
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
        status: data.status || 'active',
        created_at: data.created_at,
      }

      try {
        await saveEmergencyReport(incident)
        setHistoryRefreshToken((currentToken) => currentToken + 1)
      } catch (firestoreSaveError) {
        console.error('Unable to save report to Firestore:', firestoreSaveError)
        setFirestoreError(firestoreSaveError.message || 'The emergency report could not be saved to Firestore.')
      }

      setAnalysis(data)
      setIncidents((currentIncidents) => [incident, ...currentIncidents.filter((i) => i.id !== incident.id)])
      setSelectedIncidentId(incident.id)

      if (data.emergency_alert) {
        const alert = { ...data.emergency_alert, read: false }
        setAlerts((currentAlerts) => [alert, ...currentAlerts.filter((item) => item.alert_id !== alert.alert_id)])
        if (alert.severity === 'CRITICAL') setActiveAlert(alert)
      }
    } catch (requestError) {
      const message = requestError instanceof TypeError
        ? 'Unable to reach the CrisisMind API. Confirm the backend is running on port 8000.'
        : requestError.message
      setError(message)
    } finally {
      setIsLoading(false)
    }
  }

  function handleDismissAlert(alertId) {
    setAlerts((currentAlerts) => currentAlerts.map((alert) => (
      String(alert.alert_id || alert.id) === String(alertId) ? { ...alert, read: true } : alert
    )))
    setActiveAlert((currentAlert) => (
      String(currentAlert?.alert_id || currentAlert?.id) === String(alertId) ? null : currentAlert
    ))
    dismissFirestoreAlert(alertId).catch((dismissError) => {
      console.warn('Unable to mark Firestore alert as acknowledged:', dismissError)
    })
  }

  return (
    <main className={`app-shell ${activeAlert?.severity === 'CRITICAL' ? 'emergency-mode' : ''}`}>
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">✦</span>
          <div>
            <p className="brand-name">CRISIS MIND</p>
            <p className="brand-tagline">AI-Powered Emergency Intelligence</p>
          </div>
        </div>
        <div className="system-actions">
          <div className="system-status"><span aria-hidden="true" /> SYSTEM ONLINE</div>
          <AlertBadge unreadCount={unreadAlertCount} onOpen={() => setIsAlertsOpen(true)} />
        </div>
      </header>

      <AlertModal alert={activeAlert} onDismiss={handleDismissAlert} />

      <section className="intro" aria-labelledby="dashboard-title">
        <p className="eyebrow">URBAN FLOOD RESPONSE · DEMO DASHBOARD</p>
        <h1 id="dashboard-title">Respond with clarity when every minute counts.</h1>
        <p>Submit a flood emergency report for a fast, transparent mock crisis assessment.</p>
      </section>

      <section className="stat-grid" aria-label="Demo incident statistics">
        {dashboardStats.map((stat) => (
          <article className="stat-card" key={stat.label}>
            <span className={`stat-dot ${stat.tone}`} aria-hidden="true" />
            <p>{stat.label}</p>
            <strong>{stat.value}</strong>
            <small>{stat.source}</small>
          </article>
        ))}
      </section>

      <section className="workspace">
        <form className="report-card" onSubmit={handleSubmit}>
          <div className="section-heading">
            <p className="eyebrow">NEW INCIDENT</p>
            <h2>Emergency Report</h2>
            <p>Describe the on-the-ground flood situation as clearly as possible.</p>
          </div>

          <label htmlFor="location">Location</label>
          <input
            id="location"
            name="location"
            value={location}
            onChange={(event) => setLocation(event.target.value)}
            placeholder="e.g. Sector 5"
            autoComplete="off"
          />

          <label htmlFor="description">Emergency Description</label>
          <textarea
            id="description"
            name="description"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="e.g. Heavy rainfall has caused flooding and elderly people are trapped."
            rows="6"
          />

          <ImageUpload onFileChange={setImageFile} onVisionAnalysis={setVisionAnalysis} />

          {error && <p className="message error" role="alert">{error}</p>}
          {firestoreError && <p className="message error" role="alert">{firestoreError}</p>}
          <button type="submit" disabled={isLoading}>
            {isLoading ? 'ANALYZING EMERGENCY…' : 'ANALYZE EMERGENCY'}
            <span aria-hidden="true">→</span>
          </button>
        </form>

        <section className="analysis-card" aria-live="polite" aria-labelledby="analysis-title">
          <div className="section-heading">
            <p className="eyebrow">CRISIS MIND OUTPUT</p>
            <h2 id="analysis-title">Crisis Analysis</h2>
          </div>

          {!analysis && !isLoading && !error && (
            <div className="empty-state">
              <span aria-hidden="true">⌁</span>
              <p>Submit an emergency report to see CrisisMind analysis.</p>
            </div>
          )}

          {isLoading && <div className="empty-state"><span className="loader" aria-hidden="true" /><p>Analyzing report details…</p></div>}

          {!analysis && visionAnalysis && <VisionAnalysisCard analysis={visionAnalysis} />}

          {analysis && (
            <div className="analysis-result">
              <div className={`score-panel ${analysis.severity.toLowerCase()}`}>
                <span>CRISIS SCORE</span>
                <strong>{analysis.crisis_score}<small>/100</small></strong>
                <b>{analysis.severity.toUpperCase()}</b>
              </div>
              <dl>
                <div><dt>Location</dt><dd>{analysis.location}</dd></div>
                <div><dt>Disaster</dt><dd>{analysis.disaster}</dd></div>
                <div><dt>Severity</dt><dd>{analysis.severity}</dd></div>
              </dl>
              <AIAnalysisCard intelligence={analysis.ai_analysis} />
              <VisionAnalysisCard analysis={visionAnalysis} />
              <WeatherWidget weather={analysis.weather} />
              <ResourceRecommendationCard recommendation={analysis.resource_recommendation} riskLevel={analysis.risk_level} isEmergency={activeAlert?.severity === 'CRITICAL'} />
              <div className="detail-section nlp-analysis">
                <div className="nlp-heading">
                  <h3>AI / NLP Incident Analysis</h3>
                  <span>Prototype NLP Analysis</span>
                </div>
                <div className="nlp-grid">
                  <div><span>Disaster</span><strong>{analysis.analysis.disaster_type}</strong></div>
                  <div><span>People at Risk</span><strong>{formatPeopleAtRisk(analysis.analysis)}</strong></div>
                  <div><span>Vulnerable Groups</span><strong>{analysis.analysis.vulnerable_people.join(', ') || 'None reported'}</strong></div>
                  <div><span>Urgency</span><strong>{analysis.analysis.urgency}</strong></div>
                  <div><span>Road Status</span><strong>{analysis.analysis.road_status}</strong></div>
                  <div><span>Water Condition</span><strong>{analysis.analysis.water_condition}</strong></div>
                </div>
              </div>
              <div className="detail-section vision-analysis">
                <div className="nlp-heading">
                  <h3>Prototype Computer Vision Analysis</h3>
                  <span>Demo only</span>
                </div>
                <div className="nlp-grid">
                  <div><span>Image Analyzed</span><strong>{analysis.image_analysis.image_analyzed ? 'Yes' : 'No'}</strong></div>
                  <div><span>Flood Detected</span><strong>{analysis.image_analysis.flood_detected}</strong></div>
                  <div><span>Water Level</span><strong>{analysis.image_analysis.water_level}</strong></div>
                  <div><span>Road Visibility</span><strong>{analysis.image_analysis.road_visibility}</strong></div>
                  <div><span>Building Exposure</span><strong>{analysis.image_analysis.building_exposure}</strong></div>
                  <div><span>Visual Risk</span><strong>{analysis.image_analysis.visual_risk}</strong></div>
                  <div><span>Confidence</span><strong>{Math.round(analysis.image_analysis.confidence * 100)}%</strong></div>
                  <div><span>Score Adjustment</span><strong>{analysis.visual_adjustment ? `+${analysis.visual_adjustment}` : 'None'}</strong></div>
                </div>
                <p className="vision-note">{analysis.image_analysis.note}</p>
              </div>
              <div className="detail-section">
                <h3>Risk Factors</h3>
                <div className="factor-grid">
                  {Object.entries(analysis.factors).map(([factor, score]) => (
                    <div className="factor-item" key={factor}>
                      <span>{factorLabels[factor]}</span>
                      <strong>{score}</strong>
                    </div>
                  ))}
                </div>
              </div>
              <div className="detail-section why-score">
                <h3>Why this score?</h3>
                <ul>
                  {analysis.explanation.map((reason) => <li key={reason}>{reason}</li>)}
                </ul>
              </div>
              <div className="detail-section response-section">
                <div className="response-heading">
                  <h3>Recommended Response</h3>
                  <span>Simulated demo data</span>
                </div>
                <p className="resource-summary">{analysis.resource_summary}</p>
                <div className="resource-list">
                  {analysis.recommended_resources.map((resource, index) => (
                    <article className={`resource-card ${index === 0 ? 'top-priority' : ''}`} key={resource.resource_id}>
                      {index === 0 && <p className="priority-label">TOP PRIORITY</p>}
                      <div className="resource-card-title">
                        <span className="resource-icon" aria-hidden="true">{resourceIcons[resource.resource_type] || 'R'}</span>
                        <div><h4>{resource.resource_name}</h4><p>{resource.resource_type}</p></div>
                        <span className="resource-status">{resource.status}</span>
                      </div>
                      <p className="resource-distance">{resource.distance_label}: {resource.distance_km} km</p>
                      <p className="resource-reason"><b>Why:</b> {resource.reason}</p>
                    </article>
                  ))}
                </div>
              </div>
              <dl>
                <div className="recommendation"><dt>Recommendation</dt><dd>{analysis.recommendation}</dd></div>
              </dl>
            </div>
          )}
        </section>
      </section>

      <SimulationPanel
        incidents={incidents}
        activeIncidentId={selectedIncidentId}
        onSelectIncident={setSelectedIncidentId}
      />

      <section className="incident-workspace">
        <MapView
          incidents={incidents}
          selectedIncidentId={selectedIncidentId}
          onSelectIncident={setSelectedIncidentId}
        />

        <section className="incident-list-card" aria-labelledby="incidents-title">
          <div className="section-heading">
            <p className="eyebrow">LIVE REPORT DATA</p>
            <h2 id="incidents-title">Active Incidents</h2>
            <p>Submitted reports with geocoded locations.</p>
          </div>

          {incidents.length === 0 ? (
            <p className="incident-list-empty">No incidents yet. Geocoded reports will appear here and on the live map.</p>
          ) : (
            <div className="incident-list">
              {incidents.map((incident) => (
                <button
                  className={`incident-list-item ${incident.id === selectedIncidentId ? 'selected' : ''}`}
                  key={incident.id}
                  type="button"
                  onClick={() => setSelectedIncidentId(incident.id)}
                >
                  <span className="incident-list-top">
                    <strong>{incident.location}</strong>
                    <span className={`severity-chip ${incident.severity.toLowerCase()}`}>{incident.severity}</span>
                  </span>
                  <span className="incident-list-meta">
                    <span>{incident.disaster}</span>
                    <span>Score: {incident.crisis_score}/100</span>
                  </span>
                </button>
              ))}
            </div>
          )}
        </section>
      </section>

      <IncidentHistory refreshToken={historyRefreshToken} />
      {isAlertsOpen && (
        <AlertsPage
          alerts={alerts}
          refreshToken={historyRefreshToken}
          onDismiss={handleDismissAlert}
          onClose={() => setIsAlertsOpen(false)}
        />
      )}
    </main>
  )
}

export default App
