import { useEffect, useState } from 'react'
import { getIncidentHistory } from '../services/firestoreService.js'
import { isFirebaseConfigured } from '../firebase.js'
import './IncidentHistory.css'

function formatTimestamp(timestamp) {
  if (!timestamp) return 'Just now'

  const date = new Date(timestamp)
  return Number.isNaN(date.getTime())
    ? 'Just now'
    : new Intl.DateTimeFormat(undefined, {
      dateStyle: 'medium',
      timeStyle: 'short',
    }).format(date)
}

function IncidentHistory({ refreshToken, incidentsList, onSelectIncident }) {
  const [history, setHistory] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let isCurrent = true

    if (Array.isArray(incidentsList)) {
      setHistory(incidentsList)
      setIsLoading(false)
      setError('')
      return () => { isCurrent = false }
    }

    async function loadHistory() {
      setIsLoading(true)
      try {
        const incidents = await getIncidentHistory()
        if (isCurrent) {
          setHistory(incidents)
          setError('')
        }
      } catch (loadError) {
        if (isCurrent && isFirebaseConfigured) {
          setError(loadError.message || 'Unable to load incident history.')
        }
      } finally {
        if (isCurrent) setIsLoading(false)
      }
    }

    loadHistory()
    return () => { isCurrent = false }
  }, [refreshToken, incidentsList])

  return (
    <section className="incident-history-card" aria-labelledby="history-title">
      <div className="section-heading">
        <p className="eyebrow">{isFirebaseConfigured ? 'FIRESTORE' : 'INCIDENT DATABASE'}</p>
        <h2 id="history-title">Incident History</h2>
        <p>
          {isFirebaseConfigured
            ? 'Emergency reports securely synchronized with Cloud Firestore.'
            : 'Live emergency incident reports stored in SQLite database.'}
        </p>
      </div>

      {isLoading && <p className="history-empty">Loading incident history…</p>}
      {!isLoading && error && isFirebaseConfigured && <p className="message error">{error}</p>}
      {!isLoading && history.length === 0 && (
        <p className="history-empty">No emergency incidents found matching current filters.</p>
      )}
      {!isLoading && history.length > 0 && (
        <div className="history-list">
          {history.map((incident) => (
            <article
              className="history-item"
              key={incident.id}
              onClick={() => onSelectIncident?.(incident.id)}
              style={{ cursor: onSelectIncident ? 'pointer' : 'default' }}
            >
              <div className="history-item-top">
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
                  <strong>{incident.location || 'Unknown location'}</strong>
                  {incident.is_sos && (
                    <span className="sos-incident-tag">🚨 SOS</span>
                  )}
                </div>
                <span className={`severity-chip ${String(incident.severity || 'moderate').toLowerCase()}`}>
                  {incident.severity || 'Moderate'}
                </span>
              </div>
              <p>{incident.description || 'No description provided.'}</p>
              <div className="history-meta">
                <span>Score: {incident.crisis_score ?? '—'}/100</span>
                <span className={`status-badge status-${String(incident.status || 'reported').toLowerCase()}`}>
                  {incident.status || 'reported'}
                </span>
                <time dateTime={incident.timestamp || incident.created_at || undefined}>
                  {formatTimestamp(incident.timestamp || incident.created_at)}
                </time>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}

export default IncidentHistory
