/**
 * CrisisMind 3.0 — Offline Queue Service (IndexedDB with In-Memory Fallback)
 *
 * Implements resilient, privacy-conscious local storage for citizen emergency reports
 * created while disconnected or in low-bandwidth environments.
 *
 * Guarantees:
 * - Deterministic schema versioning (v2).
 * - Full IndexedDB persistence across page reloads and browser restarts.
 * - Graceful in-memory fallback if IndexedDB is blocked or unavailable.
 * - Idempotency key generation and duplicate prevention.
 * - Input validation before queuing.
 * - Preservation of failed and conflicted records for human review.
 */

export const QUEUE_STATUS = {
  PENDING: 'Pending',
  SYNCING: 'Syncing',
  SYNCED: 'Synced',
  FAILED: 'Failed',
  NEEDS_REVIEW: 'Needs Review',
}

const DB_NAME = 'crisismind_offline_db'
const DB_VERSION = 2
const STORE_NAME = 'incident_drafts'

let dbPromise = null
let isIndexedDBAvailable = true
const memoryStore = new Map()

// Helper to create a DOMException-like ConstraintError for Node/in-memory environments
export class OfflineQueueConstraintError extends Error {
  constructor(message) {
    super(message)
    this.name = 'ConstraintError'
  }
}

// Normalize legacy status strings to canonical QUEUE_STATUS
export function normalizeQueueStatus(rawStatus) {
  if (!rawStatus) return QUEUE_STATUS.PENDING
  const lower = String(rawStatus).toLowerCase()
  if (lower === 'queued' || lower === 'pending') return QUEUE_STATUS.PENDING
  if (lower === 'submitting' || lower === 'syncing') return QUEUE_STATUS.SYNCING
  if (lower === 'confirmed' || lower === 'synced') return QUEUE_STATUS.SYNCED
  if (lower === 'failed') return QUEUE_STATUS.FAILED
  if (lower === 'needs review' || lower === 'needs_review' || lower === 'conflict') return QUEUE_STATUS.NEEDS_REVIEW
  return QUEUE_STATUS.PENDING
}

function getDB() {
  if (!isIndexedDBAvailable) {
    return Promise.reject(new Error('IndexedDB unavailable, using memory fallback.'))
  }

  if (!dbPromise) {
    dbPromise = new Promise((resolve, reject) => {
      if (typeof window === 'undefined' || !window.indexedDB) {
        isIndexedDBAvailable = false
        reject(new Error('IndexedDB is not supported in this browser environment.'))
        return
      }

      try {
        const request = window.indexedDB.open(DB_NAME, DB_VERSION)

        request.onupgradeneeded = (event) => {
          const db = event.target.result
          let store
          if (!db.objectStoreNames.contains(STORE_NAME)) {
            store = db.createObjectStore(STORE_NAME, { keyPath: 'id' })
          } else {
            store = event.target.transaction.objectStore(STORE_NAME)
          }

          if (!store.indexNames.contains('idempotency_key')) {
            store.createIndex('idempotency_key', 'idempotency_key', { unique: true })
          }
          if (!store.indexNames.contains('status')) {
            store.createIndex('status', 'status', { unique: false })
          }
          if (!store.indexNames.contains('created_at')) {
            store.createIndex('created_at', 'created_at', { unique: false })
          }
        }

        request.onsuccess = () => resolve(request.result)
        request.onerror = () => {
          console.warn('[OfflineQueue] IndexedDB open error, falling back to in-memory store.')
          isIndexedDBAvailable = false
          dbPromise = null
          reject(request.error || new Error('Failed to open CrisisMind offline database.'))
        }
      } catch (err) {
        console.warn('[OfflineQueue] IndexedDB exception, falling back to memory store:', err)
        isIndexedDBAvailable = false
        dbPromise = null
        reject(err)
      }
    })
  }
  return dbPromise
}

export function generateIdempotencyKey() {
  const ts = Date.now()
  const rand = Math.random().toString(36).substring(2, 10)
  return `idemp_${ts}_${rand}`
}

export async function saveOfflineDraft(draftInput) {
  // Input validation
  const location = (draftInput.location || '').trim()
  const description = (draftInput.description || '').trim()
  const isSos = Boolean(draftInput.is_sos)

  if (!isSos && !location) {
    throw new Error('Location is required to save an emergency report.')
  }
  if (!isSos && !description) {
    throw new Error('Description is required to save an emergency report.')
  }

  const draftId = `draft_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`
  const idempotencyKey = (draftInput.idempotency_key || generateIdempotencyKey()).trim()

  const payload = {
    location,
    description: description || (isSos ? 'SOS Beacon Activated' : 'Emergency Report'),
    disaster_type: draftInput.disaster_type || 'Auto-Detect',
    coordinates: draftInput.coordinates || null,
    image_data: draftInput.image_data || null,
    image_name: draftInput.image_name || null,
    is_sos: isSos,
    report_type: draftInput.report_type || (isSos ? 'sos' : 'standard'),
  }

  const draftRecord = {
    id: draftId,
    idempotency_key: idempotencyKey,
    // Top-level payload fields for quick access
    location: payload.location,
    description: payload.description,
    disaster_type: payload.disaster_type,
    coordinates: payload.coordinates,
    image_data: payload.image_data,
    image_name: payload.image_name,
    is_sos: payload.is_sos,
    report_type: payload.report_type,
    // Structured envelope
    report_payload: payload,
    status: QUEUE_STATUS.PENDING,
    created_at: new Date().toISOString(),
    last_attempted_at: null,
    retry_count: 0,
    sync_error: null,
    server_incident_id: null,
    tracking_token: null,
    schema_version: 2,
  }

  try {
    const db = await getDB()
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite')
      const store = tx.objectStore(STORE_NAME)
      const request = store.add(draftRecord)

      request.onsuccess = () => resolve(draftRecord)
      request.onerror = () => reject(request.error)
    })
  } catch (err) {
    // If IndexedDB threw a native ConstraintError (duplicate key), re-throw immediately!
    if (err && (err.name === 'ConstraintError' || (err.message && err.message.includes('Key already exists')))) {
      throw err
    }
    // Memory fallback with strict idempotency_key uniqueness enforcement
    for (const existing of memoryStore.values()) {
      if (existing.idempotency_key && existing.idempotency_key === draftRecord.idempotency_key) {
        throw new OfflineQueueConstraintError(
          `ConstraintError: Key already exists in offline queue: ${draftRecord.idempotency_key}`
        )
      }
    }
    memoryStore.set(draftRecord.id, draftRecord)
    return draftRecord
  }
}

export async function getAllDrafts() {
  try {
    const db = await getDB()
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readonly')
      const store = tx.objectStore(STORE_NAME)
      const request = store.getAll()

      request.onsuccess = () => {
        const records = (request.result || []).map((r) => ({
          ...r,
          status: normalizeQueueStatus(r.status),
        }))
        records.sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
        resolve(records)
      }
      request.onerror = () => reject(request.error)
    })
  } catch {
    const records = Array.from(memoryStore.values()).map((r) => ({
      ...r,
      status: normalizeQueueStatus(r.status),
    }))
    records.sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
    return records
  }
}

export async function getPendingDrafts() {
  const all = await getAllDrafts()
  return all.filter((d) => d.status === QUEUE_STATUS.PENDING || d.status === QUEUE_STATUS.FAILED)
}

export async function getDraftById(id) {
  try {
    const db = await getDB()
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readonly')
      const store = tx.objectStore(STORE_NAME)
      const request = store.get(id)

      request.onsuccess = () => {
        const r = request.result
        if (r) {
          r.status = normalizeQueueStatus(r.status)
        }
        resolve(r || null)
      }
      request.onerror = () => reject(request.error)
    })
  } catch {
    const r = memoryStore.get(id)
    if (r) {
      r.status = normalizeQueueStatus(r.status)
    }
    return r || null
  }
}

export async function getDraftByIdempotencyKey(key) {
  const all = await getAllDrafts()
  return all.find((d) => d.idempotency_key === key) || null
}

export async function updateDraft(id, updates) {
  try {
    const db = await getDB()
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite')
      const store = tx.objectStore(STORE_NAME)
      const getReq = store.get(id)

      getReq.onsuccess = () => {
        if (!getReq.result) {
          reject(new Error(`Draft with ID ${id} not found.`))
          return
        }
        const updated = {
          ...getReq.result,
          ...updates,
          updated_at: new Date().toISOString(),
        }
        if (updates.status) {
          updated.status = normalizeQueueStatus(updates.status)
        }
        const putReq = store.put(updated)
        putReq.onsuccess = () => resolve(updated)
        putReq.onerror = () => reject(putReq.error)
      }
      getReq.onerror = () => reject(getReq.error)
    })
  } catch {
    const existing = memoryStore.get(id)
    if (!existing) {
      throw new Error(`Draft with ID ${id} not found in memory store.`)
    }
    // If update alters idempotency_key, ensure no collision with another draft
    if (updates.idempotency_key && updates.idempotency_key !== existing.idempotency_key) {
      for (const [otherId, otherDraft] of memoryStore.entries()) {
        if (otherId !== id && otherDraft.idempotency_key === updates.idempotency_key) {
          throw new OfflineQueueConstraintError(
            `ConstraintError: Key already exists in offline queue: ${updates.idempotency_key}`
          )
        }
      }
    }
    const updated = {
      ...existing,
      ...updates,
      updated_at: new Date().toISOString(),
    }
    if (updates.status) {
      updated.status = normalizeQueueStatus(updates.status)
    }
    memoryStore.set(id, updated)
    return updated
  }
}

export async function markDraftStatus(id, newStatus, errorMsg = null, serverData = null) {
  const updates = {
    status: normalizeQueueStatus(newStatus),
    last_attempted_at: new Date().toISOString(),
  }
  if (errorMsg !== null) {
    updates.sync_error = errorMsg
  }
  if (serverData) {
    if (serverData.id || serverData.incident_id) {
      updates.server_incident_id = serverData.id || serverData.incident_id
    }
    if (serverData.tracking_token) {
      updates.tracking_token = serverData.tracking_token
    }
  }
  return updateDraft(id, updates)
}

export async function deleteDraft(id) {
  try {
    const db = await getDB()
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite')
      const store = tx.objectStore(STORE_NAME)
      const request = store.delete(id)

      request.onsuccess = () => resolve(true)
      request.onerror = () => reject(request.error)
    })
  } catch {
    memoryStore.delete(id)
    return true
  }
}

export async function clearSyncedDrafts() {
  const all = await getAllDrafts()
  const synced = all.filter((d) => d.status === QUEUE_STATUS.SYNCED)

  for (const draft of synced) {
    await deleteDraft(draft.id)
  }
  return synced.length
}

export const clearSubmittedDrafts = clearSyncedDrafts

export async function clearAllLocalDrafts() {
  try {
    const db = await getDB()
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite')
      const store = tx.objectStore(STORE_NAME)
      const request = store.clear()

      request.onsuccess = () => {
        memoryStore.clear()
        resolve(true)
      }
      request.onerror = () => reject(request.error)
    })
  } catch {
    memoryStore.clear()
    return true
  }
}

export async function getQueueStats() {
  const all = await getAllDrafts()
  const counts = {
    total: all.length,
    pending: 0,
    syncing: 0,
    synced: 0,
    failed: 0,
    needs_review: 0,
  }

  for (const d of all) {
    const st = normalizeQueueStatus(d.status)
    if (st === QUEUE_STATUS.PENDING) counts.pending++
    else if (st === QUEUE_STATUS.SYNCING) counts.syncing++
    else if (st === QUEUE_STATUS.SYNCED) counts.synced++
    else if (st === QUEUE_STATUS.FAILED) counts.failed++
    else if (st === QUEUE_STATUS.NEEDS_REVIEW) counts.needs_review++
  }

  return counts
}
