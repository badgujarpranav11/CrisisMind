import { useEffect, useState } from 'react'
import { getIncidentHistory } from '../services/firestoreService.js'
import { isFirebaseConfigured } from '../firebase.js'
import './IncidentHistory.css'

function formatTimestamp(timestamp) {
  if (!timestamp) return 'Saving timestamp…'

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(timestamp))
}

function IncidentHistory({ refreshToken }) {
  const [history, setHistory] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let isCurrent = true

    async function loadHistory() {
      setIsLoading(true)
      try {
        const incidents = await getIncidentHistory()
        if (isCurrent) {
          setHistory(incidents)
          setError('')
        }
      } catch (loadError) {
        if (isCurrent) setError(loadError.message || 'Unable to load Firestore incident history.')
      } finally {
        if (isCurrent) setIsLoading(false)
      }
    }

    loadHistory()
    return () => { isCurrent = false }
  }, [refreshToken])

  return (
    <section className="incident-history-card" aria-labelledby="history-title">
      <div className="section-heading">
        <p className="eyebrow">{isFirebaseConfigured ? 'FIRESTORE' : 'LOCAL DATABASE'}</p>
        <h2 id="history-title">Incident History</h2>
        <p>{isFirebaseConfigured ? 'Emergency reports securely saved to Firestore.' : 'Emergency reports securely saved to SQLite database.'}</p>
      </div>

      {isLoading && <p className="history-empty">Loading incident history…</p>}
      {!isLoading && error && isFirebaseConfigured && <p className="message error">{error}</p>}
      {!isLoading && (!error || !isFirebaseConfigured) && history.length === 0 && (
        <p className="history-empty">No incident reports yet.</p>
      )}
      {!isLoading && !error && history.length > 0 && (
        <div className="history-list">
          {history.map((incident) => (
            <article className="history-item" key={incident.id}>
              <div className="history-item-top">
                <strong>{incident.location || 'Unknown location'}</strong>
                <span className={`severity-chip ${String(incident.severity || 'moderate').toLowerCase()}`}>
                  {incident.severity || 'Moderate'}
                </span>
              </div>
              <p>{incident.description || 'No description provided.'}</p>
              <div className="history-meta">
                <span>Score: {incident.crisis_score ?? '—'}/100</span>
                <span>{incident.status || 'active'}</span>
                <time dateTime={incident.timestamp || undefined}>{formatTimestamp(incident.timestamp)}</time>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}

export default IncidentHistory
