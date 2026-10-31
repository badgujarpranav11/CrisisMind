/**
 * CrisisMind Offline Queue Service (IndexedDB)
 *
 * Provides resilient, privacy-conscious local storage for citizen emergency reports
 * created while disconnected or in low-bandwidth environments.
 *
 * Implements idempotency key generation, draft editing, retry tracking,
 * and comprehensive privacy purge capabilities.
 */

const DB_NAME = 'crisismind_offline_db'
const DB_VERSION = 1
const STORE_NAME = 'incident_drafts'

let dbPromise = null

function getDB() {
  if (!dbPromise) {
    dbPromise = new Promise((resolve, reject) => {
      if (typeof window === 'undefined' || !window.indexedDB) {
        reject(new Error('IndexedDB is not supported in this browser environment.'))
        return
      }

      const request = window.indexedDB.open(DB_NAME, DB_VERSION)

      request.onupgradeneeded = (event) => {
        const db = event.target.result
        if (!db.objectStoreNames.contains(STORE_NAME)) {
          const store = db.createObjectStore(STORE_NAME, { keyPath: 'id' })
          store.createIndex('idempotency_key', 'idempotency_key', { unique: true })
          store.createIndex('status', 'status', { unique: false })
          store.createIndex('created_at', 'created_at', { unique: false })
        }
      }

      request.onsuccess = () => resolve(request.result)
      request.onerror = () => {
        dbPromise = null
        reject(request.error || new Error('Failed to open CrisisMind offline database.'))
      }
    })
  }
  return dbPromise
}

export function generateIdempotencyKey() {
  return `idemp_${Date.now()}_${Math.random().toString(36).substring(2, 10)}`
}

export async function saveOfflineDraft(draftInput) {
  const db = await getDB()
  const draftId = `draft_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`
  const idempotencyKey = draftInput.idempotency_key || generateIdempotencyKey()

  const draftRecord = {
    id: draftId,
    idempotency_key: idempotencyKey,
    location: (draftInput.location || '').trim(),
    description: (draftInput.description || '').trim(),
    disaster_type: draftInput.disaster_type || 'Auto-Detect',
    coordinates: draftInput.coordinates || null,
    image_data: draftInput.image_data || null, // Base64 data URL
    image_name: draftInput.image_name || null,
    is_sos: Boolean(draftInput.is_sos),
    report_type: draftInput.report_type || (draftInput.is_sos ? 'sos' : 'standard'),
    status: 'queued', // queued | submitting | confirmed | failed
    created_at: new Date().toISOString(),
    retry_count: 0,
    last_error: null,
    tracking_token: null,
    server_incident_id: null,
  }

  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite')
    const store = tx.objectStore(STORE_NAME)
    const request = store.add(draftRecord)

    request.onsuccess = () => resolve(draftRecord)
    request.onerror = () => reject(request.error)
  })
}

export async function getAllDrafts() {
  const db = await getDB()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readonly')
    const store = tx.objectStore(STORE_NAME)
    const request = store.getAll()

    request.onsuccess = () => {
      const records = request.result || []
      // Sort newest first
      records.sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
      resolve(records)
    }
    request.onerror = () => reject(request.error)
  })
}

export async function getPendingDrafts() {
  const all = await getAllDrafts()
  return all.filter((d) => d.status === 'queued' || d.status === 'failed')
}

export async function getDraftById(id) {
  const db = await getDB()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readonly')
    const store = tx.objectStore(STORE_NAME)
    const request = store.get(id)

    request.onsuccess = () => resolve(request.result || null)
    request.onerror = () => reject(request.error)
  })
}

export async function updateDraft(id, updates) {
  const db = await getDB()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite')
    const store = tx.objectStore(STORE_NAME)
    const getReq = store.get(id)

    getReq.onsuccess = () => {
      if (!getReq.result) {
        reject(new Error(`Draft with ID ${id} not found.`))
        return
      }
      const updated = { ...getReq.result, ...updates, updated_at: new Date().toISOString() }
      const putReq = store.put(updated)
      putReq.onsuccess = () => resolve(updated)
      putReq.onerror = () => reject(putReq.error)
    }
    getReq.onerror = () => reject(getReq.error)
  })
}

export async function deleteDraft(id) {
  const db = await getDB()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite')
    const store = tx.objectStore(STORE_NAME)
    const request = store.delete(id)

    request.onsuccess = () => resolve(true)
    request.onerror = () => reject(request.error)
  })
}

export async function clearSubmittedDrafts() {
  const db = await getDB()
  const all = await getAllDrafts()
  const confirmed = all.filter((d) => d.status === 'confirmed')

  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite')
    const store = tx.objectStore(STORE_NAME)

    confirmed.forEach((draft) => {
      store.delete(draft.id)
    })

    tx.oncomplete = () => resolve(confirmed.length)
    tx.onerror = () => reject(tx.error)
  })
}

export async function clearAllLocalDrafts() {
  const db = await getDB()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite')
    const store = tx.objectStore(STORE_NAME)
    const request = store.clear()

    request.onsuccess = () => resolve(true)
    request.onerror = () => reject(request.error)
  })
}

