/**
 * CrisisMind 3.0 — Safe Synchronization Engine (Phase 6)
 *
 * Coordinates offline report synchronization between client IndexedDB and FastAPI backend.
 *
 * Guarantees:
 * - FIFO ordered synchronization.
 * - Concurrency lock preventing overlapping sync loops.
 * - Exponential backoff with randomized jitter.
 * - Non-retriable error differentiation (400/422 marked Needs Review).
 * - Automatic background synchronization upon connectivity restoration.
 * - Manual retry support for single items or full queues.
 */

import {
  QUEUE_STATUS,
  getAllDrafts,
  getDraftById,
  updateDraft,
  markDraftStatus,
} from './offlineQueueService.js'
import { submitEmergencyReport, submitEmergencySOS } from './apiService.js'
import { dataURLtoFile } from '../utils/imageCompressor.js'
import { getApiUrl } from '../config.js'

const SYNC_PROBE_URL = getApiUrl('/api/v3/sync/status')
const HEALTH_URL = getApiUrl('/health')
const PROBE_TIMEOUT_MS = 3500
const MAX_RETRY_COUNT = 5

let isSyncInProgress = false
const syncListeners = new Set()

export function addSyncListener(listener) {
  if (typeof listener === 'function') {
    syncListeners.add(listener)
  }
  return () => syncListeners.delete(listener)
}

function notifySyncListeners(event) {
  for (const listener of syncListeners) {
    try {
      listener(event)
    } catch (e) {
      console.warn('[SyncService] Listener error:', e)
    }
  }
}

export function isSyncing() {
  return isSyncInProgress
}

/**
 * Probe backend reachability with a short timeout.
 */
export async function checkBackendReachable() {
  if (typeof navigator !== 'undefined' && !navigator.onLine) {
    return false
  }

  try {
    const controller = new AbortController()
    const timeoutId = setTimeout(() => controller.abort(), PROBE_TIMEOUT_MS)

    let resp
    try {
      resp = await fetch(SYNC_PROBE_URL, {
        method: 'GET',
        cache: 'no-store',
        signal: controller.signal,
      })
    } catch {
      // Fallback probe to /health
      resp = await fetch(HEALTH_URL, {
        method: 'GET',
        cache: 'no-store',
        signal: controller.signal,
      })
    }
    clearTimeout(timeoutId)
    return Boolean(resp && resp.ok)
  } catch {
    return false
  }
}

/**
 * Calculate exponential backoff with randomized jitter.
 */
export function calculateBackoffMs(retryCount) {
  const baseDelay = 1200
  const maxDelay = 30000
  const factor = Math.min(retryCount, 6)
  const exponential = Math.min(maxDelay, baseDelay * Math.pow(2, factor))
  const jitter = Math.floor(Math.random() * 400)
  return exponential + jitter
}

/**
 * Synchronize a single report draft.
 */
export async function syncSingleDraft(draftId) {
  const draft = await getDraftById(draftId)
  if (!draft) {
    throw new Error(`Draft #${draftId} does not exist in local queue.`)
  }

  // If already synced, nothing to do
  if (draft.status === QUEUE_STATUS.SYNCED) {
    return { success: true, draft, message: 'Already synchronized.' }
  }

  // Pre-flight validation
  const location = (draft.location || draft.report_payload?.location || '').trim()
  const description = (draft.description || draft.report_payload?.description || '').trim()
  const isSos = Boolean(draft.is_sos || draft.report_payload?.is_sos)

  if (!isSos && (!location || !description)) {
    const errorMsg = 'Report has missing required fields (location or description). Requires user correction.'
    await markDraftStatus(draftId, QUEUE_STATUS.NEEDS_REVIEW, errorMsg)
    notifySyncListeners({ type: 'DRAFT_NEEDS_REVIEW', draftId, error: errorMsg })
    return { success: false, draftId, status: QUEUE_STATUS.NEEDS_REVIEW, error: errorMsg }
  }

  // Mark as Syncing
  await markDraftStatus(draftId, QUEUE_STATUS.SYNCING, null)
  notifySyncListeners({ type: 'DRAFT_SYNCING', draftId })

  try {
    let result

    if (isSos) {
      // SOS Dispatch Submission
      const coords = draft.coordinates || draft.report_payload?.coordinates || {}
      result = await submitEmergencySOS({
        location: location || 'Emergency SOS',
        latitude: coords.latitude || null,
        longitude: coords.longitude || null,
        disasterType: draft.disaster_type || 'Flood',
        description: description || 'Urgent SOS Beacon',
        idempotencyKey: draft.idempotency_key,
      })
    } else {
      // Standard or Image Report Submission
      let imageFile = null
      const imageData = draft.image_data || draft.report_payload?.image_data
      const imageName = draft.image_name || draft.report_payload?.image_name || 'report_image.jpg'

      if (imageData && typeof imageData === 'string' && imageData.startsWith('data:')) {
        try {
          imageFile = dataURLtoFile(imageData, imageName)
        } catch (imgErr) {
          console.warn('[SyncService] Failed to reconstruct image from data URL:', imgErr)
        }
      }

      result = await submitEmergencyReport(
        location,
        description,
        imageFile,
        draft.disaster_type || 'Auto-Detect',
        draft.idempotency_key,
      )
    }

    // Server confirmed successfully!
    const confirmed = await markDraftStatus(draftId, QUEUE_STATUS.SYNCED, null, result)
    notifySyncListeners({ type: 'DRAFT_SYNCED', draftId, result })
    return { success: true, draft: confirmed, result }
  } catch (err) {
    const errorText = err.message || 'Unknown network error'
    const isClientError = errorText.includes('400') || errorText.includes('422') || errorText.includes('validation')
    const isAuthError = errorText.includes('401') || errorText.includes('403')

    const newRetryCount = (draft.retry_count || 0) + 1

    if (isClientError || isAuthError) {
      // Non-retriable error: mark as Needs Review
      const reason = isAuthError
        ? 'Authentication required or session expired. Please re-authenticate and retry.'
        : `Validation conflict: ${errorText}`
      await updateDraft(draftId, {
        status: QUEUE_STATUS.NEEDS_REVIEW,
        sync_error: reason,
        retry_count: newRetryCount,
        last_attempted_at: new Date().toISOString(),
      })
      notifySyncListeners({ type: 'DRAFT_NEEDS_REVIEW', draftId, error: reason })
      return { success: false, draftId, status: QUEUE_STATUS.NEEDS_REVIEW, error: reason }
    }

    // Retriable network or server error
    const reachedLimit = newRetryCount >= MAX_RETRY_COUNT
    const nextStatus = reachedLimit ? QUEUE_STATUS.FAILED : QUEUE_STATUS.PENDING
    const reason = reachedLimit
      ? `Failed after ${newRetryCount} attempts: ${errorText}`
      : `Temporary error (${newRetryCount}/${MAX_RETRY_COUNT}): ${errorText}`

    await updateDraft(draftId, {
      status: nextStatus,
      sync_error: reason,
      retry_count: newRetryCount,
      last_attempted_at: new Date().toISOString(),
    })

    notifySyncListeners({ type: reachedLimit ? 'DRAFT_FAILED' : 'DRAFT_RETRY_SCHEDULED', draftId, error: reason })
    return { success: false, draftId, status: nextStatus, error: reason }
  }
}

/**
 * Synchronize all pending/failed reports in FIFO order.
 */
export async function syncAllPending() {
  if (isSyncInProgress) {
    return { skipped: true, reason: 'Sync already in progress.' }
  }

  isSyncInProgress = true
  notifySyncListeners({ type: 'SYNC_STARTED' })

  const summary = {
    totalProcessed: 0,
    synced: 0,
    failed: 0,
    needsReview: 0,
  }

  let finalEvent = null
  try {
    const isReachable = await checkBackendReachable()
    if (!isReachable) {
      finalEvent = { type: 'SYNC_ABORTED_BACKEND_UNREACHABLE' }
      return { aborted: true, reason: 'Backend is currently unreachable.' }
    }

    const allDrafts = await getAllDrafts()
    // FIFO: sort oldest first
    const pendingDrafts = allDrafts
      .filter((d) => d.status === QUEUE_STATUS.PENDING || d.status === QUEUE_STATUS.FAILED)
      .sort((a, b) => new Date(a.created_at) - new Date(b.created_at))

    for (const draft of pendingDrafts) {
      summary.totalProcessed++
      const res = await syncSingleDraft(draft.id)
      if (res.success) {
        summary.synced++
      } else if (res.status === QUEUE_STATUS.NEEDS_REVIEW) {
        summary.needsReview++
      } else {
        summary.failed++
      }
    }

    finalEvent = { type: 'SYNC_COMPLETED', summary }
    return { completed: true, summary }
  } finally {
    isSyncInProgress = false
    if (finalEvent) {
      notifySyncListeners(finalEvent)
    } else {
      notifySyncListeners({ type: 'SYNC_COMPLETED', summary })
    }
  }
}

// Auto-sync listener on window 'online' event
if (typeof window !== 'undefined') {
  window.addEventListener('online', async () => {
    // Check reachability and run synchronization
    const reachable = await checkBackendReachable()
    if (reachable) {
      syncAllPending()
    }
  })
}

