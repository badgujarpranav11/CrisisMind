import { useEffect, useMemo, useState } from 'react'
import { getAlertHistory } from '../services/firestoreService.js'
import { isFirebaseConfigured } from '../firebase.js'
import './AlertsPage.css'

function formatTimestamp(timestamp) {
  if (!timestamp) return 'Just now'
  const date = new Date(timestamp)
  return Number.isNaN(date.getTime()) ? 'Just now' : new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}

function AlertsPage({ alerts, refreshToken, onDismiss, onClose }) {
  const [storedAlerts, setStoredAlerts] = useState([])
  const [loadError, setLoadError] = useState('')

  useEffect(() => {
    let current = true
    getAlertHistory().then((history) => {
      if (current) { setStoredAlerts(history); setLoadError('') }
    }).catch((error) => {
      if (current) setLoadError(error.message || 'Unable to load alert history.')
    })
    return () => { current = false }
  }, [refreshToken])

  const allAlerts = useMemo(() => {
    const byId = new Map()
    for (const alert of [...alerts, ...storedAlerts]) byId.set(alert.alert_id || alert.id, alert)
    return [...byId.values()].sort((a, b) => String(b.timestamp || '').localeCompare(String(a.timestamp || '')))
  }, [alerts, storedAlerts])

  return (
    <section className="alerts-page" aria-labelledby="alerts-page-title">
      <div className="alerts-page-heading"><div><p className="eyebrow">EMERGENCY OPERATIONS</p><h2 id="alerts-page-title">Recent Alerts</h2></div><button type="button" onClick={onClose}>CLOSE</button></div>
      {loadError && !alerts.length && isFirebaseConfigured && <p className="message error">{loadError}</p>}
      {!allAlerts.length && <p className="alerts-empty">No emergency alerts have been triggered.</p>}
      <div className="alerts-list">
        {allAlerts.map((alert) => (
          <article className={`alert-history-item ${String(alert.severity || 'LOW').toLowerCase()}`} key={alert.alert_id || alert.id}>
            <span className="alert-history-icon" aria-hidden="true">{alert.icon || '⚠'}</span>
            <div><div className="alert-history-title"><strong>{alert.severity || 'LOW'} ALERT</strong>{alert.read && <span>ACKNOWLEDGED</span>}</div><p>{alert.message || 'Emergency alert triggered.'}</p><small>{formatTimestamp(alert.timestamp)}</small></div>
            {!alert.read && <button type="button" onClick={() => onDismiss?.(alert.alert_id || alert.id)}>DISMISS</button>}
          </article>
        ))}
      </div>
    </section>
  )
}

export default AlertsPage
