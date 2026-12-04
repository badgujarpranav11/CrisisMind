import {
  collection,
  doc,
  getDocs,
  limit,
  orderBy,
  query,
  serverTimestamp,
  updateDoc,
  writeBatch,
} from 'firebase/firestore'
import { db, isFirebaseConfigured } from '../firebase.js'
import { getApiUrl } from '../config.js'

export const FIRESTORE_COLLECTIONS = {
  incidents: 'incidents',
  alerts: 'alerts',
  resources: 'resources',
}

const FIREBASE_CONFIGURATION_MESSAGE = 'Firestore is not configured. Add the VITE_FIREBASE_* values to frontend/.env.local.'

function firestoreDb() {
  if (!isFirebaseConfigured || !db) {
    throw new Error(FIREBASE_CONFIGURATION_MESSAGE)
  }

  return db
}

function normalizeResource(resource) {
  return {
    name: resource.resource_name || resource.name || 'Unnamed resource',
    type: resource.resource_type || resource.type || 'Unspecified',
    latitude: resource.latitude ?? null,
    longitude: resource.longitude ?? null,
    status: resource.status || 'available',
    distance_km: resource.distance_km ?? null,
    distance_label: resource.distance_label || null,
    updated_at: serverTimestamp(),
  }
}

/**
 * Persist one analyzed report and its related alert/resources in a single batch.
 * Firestore creates the incidents, alerts, and resources collections on first write.
 */
export async function saveEmergencyReport(report) {
  if (!isFirebaseConfigured || !db) {
    // Firebase is not configured; the incident is already securely saved to SQLite by the backend.
    return null
  }

  const database = firestoreDb()
  const incidentRef = doc(collection(database, FIRESTORE_COLLECTIONS.incidents))
  const configuredAlertId = String(report.emergency_alert?.alert_id || '').trim()
  const alertRef = configuredAlertId
    ? doc(database, FIRESTORE_COLLECTIONS.alerts, configuredAlertId)
    : doc(collection(database, FIRESTORE_COLLECTIONS.alerts))
  const batch = writeBatch(database)
  const status = report.status || 'active'

  batch.set(incidentRef, {
    location: report.location || '',
    description: report.description || '',
    severity: report.severity || 'Moderate',
    crisis_score: report.crisis_score ?? 0,
    latitude: report.latitude ?? null,
    longitude: report.longitude ?? null,
    resource_recommendation: report.resource_recommendation || null,
    weather: report.weather || null,
    timestamp: serverTimestamp(),
    status,
  })

  const alert = report.emergency_alert || {}
  batch.set(alertRef, {
    ...alert,
    alert_id: configuredAlertId || alertRef.id,
    incident_id: incidentRef.id,
    location: report.location || '',
    severity: report.severity || 'Moderate',
    crisis_score: report.crisis_score ?? 0,
    resource_recommendation: report.resource_recommendation || null,
    weather: report.weather || null,
    read: Boolean(alert.read),
    status,
    timestamp: serverTimestamp(),
  })

  for (const resource of report.recommended_resources || []) {
    const resourceId = String(resource.resource_id || resource.id || '').trim()
    const resourceRef = resourceId
      ? doc(database, FIRESTORE_COLLECTIONS.resources, resourceId)
      : doc(collection(database, FIRESTORE_COLLECTIONS.resources))
    batch.set(resourceRef, normalizeResource(resource), { merge: true })
  }

  await batch.commit()
  return incidentRef.id
}

export async function getIncidentHistory(maxResults = 50) {
  if (!isFirebaseConfigured || !db) {
    // When Firestore is not configured, load incidents from backend SQLite database
    try {
      const response = await fetch(getApiUrl('/incidents'), { credentials: 'include' })
      if (response.ok) {
        const data = await response.json()
        const items = Array.isArray(data.incidents) ? data.incidents : []
        return items.slice(0, maxResults).map((inc) => ({
          ...inc,
          timestamp: inc.created_at || inc.timestamp || null,
        }))
      }
    } catch {
      return []
    }
    return []
  }

  const database = firestoreDb()
  const historyQuery = query(
    collection(database, FIRESTORE_COLLECTIONS.incidents),
    orderBy('timestamp', 'desc'),
    limit(maxResults),
  )
  const snapshot = await getDocs(historyQuery)

  return snapshot.docs.map((incident) => {
    const data = incident.data()
    return {
      id: incident.id,
      ...data,
      timestamp: data.timestamp?.toDate?.().toISOString() || null,
    }
  })
}

export async function getAlertHistory(maxResults = 50) {
  if (!isFirebaseConfigured || !db) {
    return []
  }

  const database = firestoreDb()
  const alertsQuery = query(
    collection(database, FIRESTORE_COLLECTIONS.alerts),
    orderBy('timestamp', 'desc'),
    limit(maxResults),
  )
  const snapshot = await getDocs(alertsQuery)
  return snapshot.docs.map((alert) => {
    const data = alert.data()
    return {
      id: alert.id,
      ...data,
      timestamp: data.timestamp?.toDate?.().toISOString() || data.timestamp || null,
    }
  })
}

export async function dismissAlert(alertId) {
  if (!isFirebaseConfigured || !db) {
    return
  }

  const database = firestoreDb()
  if (!alertId) return
  await updateDoc(doc(database, FIRESTORE_COLLECTIONS.alerts, String(alertId)), {
    read: true,
    dismissed_at: serverTimestamp(),
  })
}

export { FIREBASE_CONFIGURATION_MESSAGE }
