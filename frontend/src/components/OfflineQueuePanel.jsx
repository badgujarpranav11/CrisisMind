import { useState, useEffect, useCallback } from 'react'
import {
  QUEUE_STATUS,
  getAllDrafts,
  deleteDraft,
  clearSyncedDrafts,
} from '../services/offlineQueueService.js'
import {
  syncAllPending,
  syncSingleDraft,
  addSyncListener,
  isSyncing,
} from '../services/syncService.js'
import { useNetworkStatus } from '../hooks/useNetworkStatus.js'
import './OfflineQueuePanel.css'

export default function OfflineQueuePanel({ isOpen, onClose }) {
  const { isOnline, isBackendReachable, checkConnectivity } = useNetworkStatus()

  const [drafts, setDrafts] = useState([])
  const [activeFilter, setActiveFilter] = useState('ALL')
  const [loading, setLoading] = useState(true)
  const [syncingId, setSyncingId] = useState(null)
  const [syncAllActive, setSyncAllActive] = useState(false)
  const [draftToDelete, setDraftToDelete] = useState(null)
  const [actionFeedback, setActionFeedback] = useState('')

  const loadDrafts = useCallback(async () => {
    try {
      const all = await getAllDrafts()
      setDrafts(all)
    } catch {
      // ignore
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadDrafts()

    const unsub = addSyncListener((event) => {
      loadDrafts()
      if (event.type === 'SYNC_STARTED') {
        setSyncAllActive(true)
      } else if (event.type === 'SYNC_COMPLETED' || event.type === 'SYNC_ABORTED_BACKEND_UNREACHABLE') {
        setSyncAllActive(false)
        if (event.summary) {
          setActionFeedback(
            `Sync run complete: ${event.summary.synced} synced, ${event.summary.failed} failed, ${event.summary.needsReview} need review.`
          )
        }
      }
    })

    return () => unsub()
  }, [loadDrafts])

  const filteredDrafts = drafts.filter((d) => {
    if (activeFilter === 'ALL') return true
    return d.status === activeFilter
  })

  async function handleSyncAll() {
    setSyncAllActive(true)
    setActionFeedback('')
    try {
      const res = await syncAllPending()
      if (res.aborted) {
        setActionFeedback('Cannot synchronize: CrisisMind backend is unreachable.')
      }
    } catch (err) {
      setActionFeedback(err.message || 'Synchronization batch failed.')
    } finally {
      setSyncAllActive(false)
      loadDrafts()
    }
  }

  async function handleSyncSingle(draftId) {
    setSyncingId(draftId)
    setActionFeedback('')
    try {
      const res = await syncSingleDraft(draftId)
      if (res.success) {
        setActionFeedback(`Draft #${draftId} successfully synchronized!`)
      } else {
        setActionFeedback(`Draft #${draftId}: ${res.error}`)
      }
    } catch (err) {
      setActionFeedback(`Failed to sync #${draftId}: ${err.message}`)
    } finally {
      setSyncingId(null)
      loadDrafts()
    }
  }

  async function handleConfirmDelete() {
    if (!draftToDelete) return
    try {
      await deleteDraft(draftToDelete.id)
      setActionFeedback(`Local draft #${draftToDelete.id} removed.`)
      setDraftToDelete(null)
      loadDrafts()
    } catch (err) {
      setActionFeedback(`Failed to delete draft: ${err.message}`)
    }
  }

  async function handleClearSynced() {
    try {
      const count = await clearSyncedDrafts()
      setActionFeedback(`Purged ${count} already-synchronized local records.`)
      loadDrafts()
    } catch (err) {
      setActionFeedback(`Failed to purge synced drafts: ${err.message}`)
    }
  }

  if (!isOpen) return null

  const pendingCount = drafts.filter((d) => d.status === QUEUE_STATUS.PENDING).length
  const syncedCount = drafts.filter((d) => d.status === QUEUE_STATUS.SYNCED).length
  const failedCount = drafts.filter((d) => d.status === QUEUE_STATUS.FAILED).length
  const needsReviewCount = drafts.filter((d) => d.status === QUEUE_STATUS.NEEDS_REVIEW).length

  return (
    <div className="offline-panel-backdrop" onClick={onClose}>
      <aside className="offline-panel-container" onClick={(e) => e.stopPropagation()} aria-label="Offline Queue Panel">
        {/* Header */}
        <div className="offline-panel-header">
          <div className="header-title-row">
            <span className="panel-icon" aria-hidden="true">📡</span>
            <h3>Offline Incident Queue</h3>
            <button type="button" className="btn-close-panel" onClick={onClose} aria-label="Close panel">
              ✕
            </button>
          </div>

          {/* Persistent Disclaimer */}
          <div className="offline-disclaimer-box">
            <strong>OFFLINE MODE NOTICE:</strong>
            <span>
              Reports stored on this device have <em>not yet reached the server</em>. Synchronization requires active connectivity and backend availability.
            </span>
          </div>
        </div>

        {/* Network & Backend Status Strip */}
        <div className="panel-connectivity-strip">
          <div className="conn-stat">
            <span className="conn-label">Browser:</span>
            <span className={`conn-val ${isOnline ? 'val-online' : 'val-offline'}`}>
              {isOnline ? 'Online' : 'Offline'}
            </span>
          </div>
          <div className="conn-stat">
            <span className="conn-label">Backend:</span>
            <span className={`conn-val ${isBackendReachable ? 'val-online' : 'val-unavailable'}`}>
              {isBackendReachable ? 'Reachable' : 'Unreachable'}
            </span>
          </div>
          <button
            type="button"
            className="btn-probe-check"
            onClick={() => checkConnectivity()}
            title="Probe connection"
          >
            Probe 🔄
          </button>
        </div>

        {/* Filter Navigation Tabs */}
        <div className="panel-filter-tabs">
          <button
            type="button"
            className={`tab-btn ${activeFilter === 'ALL' ? 'active' : ''}`}
            onClick={() => setActiveFilter('ALL')}
          >
            All ({drafts.length})
          </button>
          <button
            type="button"
            className={`tab-btn ${activeFilter === QUEUE_STATUS.PENDING ? 'active' : ''}`}
            onClick={() => setActiveFilter(QUEUE_STATUS.PENDING)}
          >
            Pending ({pendingCount})
          </button>
          <button
            type="button"
            className={`tab-btn ${activeFilter === QUEUE_STATUS.SYNCED ? 'active' : ''}`}
            onClick={() => setActiveFilter(QUEUE_STATUS.SYNCED)}
          >
            Synced ({syncedCount})
          </button>
          <button
            type="button"
            className={`tab-btn ${activeFilter === QUEUE_STATUS.FAILED ? 'active' : ''}`}
            onClick={() => setActiveFilter(QUEUE_STATUS.FAILED)}
          >
            Failed ({failedCount})
          </button>
          <button
            type="button"
            className={`tab-btn ${activeFilter === QUEUE_STATUS.NEEDS_REVIEW ? 'active' : ''}`}
            onClick={() => setActiveFilter(QUEUE_STATUS.NEEDS_REVIEW)}
          >
            Review ({needsReviewCount})
          </button>
        </div>

        {/* Queue Actions */}
        <div className="panel-actions-row">
          <button
            type="button"
            className="btn-sync-all"
            disabled={syncAllActive || isSyncing() || (pendingCount === 0 && failedCount === 0)}
            onClick={handleSyncAll}
          >
            {syncAllActive ? 'Syncing Queue...' : `⚡ Sync Pending (${pendingCount + failedCount})`}
          </button>

          {syncedCount > 0 && (
            <button type="button" className="btn-clear-synced" onClick={handleClearSynced}>
              Purge Synced ({syncedCount})
            </button>
          )}
        </div>

        {actionFeedback && <div className="panel-feedback-banner">{actionFeedback}</div>}

        {/* Drafts List */}
        <div className="panel-drafts-list">
          {loading ? (
            <div className="panel-empty-state">Loading offline queue...</div>
          ) : filteredDrafts.length === 0 ? (
            <div className="panel-empty-state">
              {activeFilter === 'ALL'
                ? 'No reports currently queued locally.'
                : `No reports with status '${activeFilter}'.`}
            </div>
          ) : (
            filteredDrafts.map((draft) => {
              const isItemSyncing = syncingId === draft.id || draft.status === QUEUE_STATUS.SYNCING
              return (
                <article key={draft.id} className="draft-queue-card">
                  <div className="draft-card-header">
                    <span className="draft-id">{draft.id}</span>
                    <span className={`queue-badge badge-${draft.status.toLowerCase().replace(/\s+/g, '-')}`}>
                      {draft.status}
                    </span>
                  </div>

                  <div className="draft-card-body">
                    <div className="draft-location">
                      <strong>📍 {draft.location || draft.report_payload?.location || 'Unknown Location'}</strong>
                    </div>

                    <p className="draft-desc">
                      {draft.description || draft.report_payload?.description || 'No description provided'}
                    </p>

                    <div className="draft-meta-tags">
                      <span className="meta-tag disaster-tag">{draft.disaster_type}</span>
                      {draft.is_sos && <span className="meta-tag sos-tag">SOS BEACON</span>}
                      {draft.image_data && <span className="meta-tag img-tag">📷 Photo Attached</span>}
                      {draft.retry_count > 0 && (
                        <span className="meta-tag retries-tag">Retries: {draft.retry_count}</span>
                      )}
                    </div>

                    {/* Error display */}
                    {draft.sync_error && (
                      <div className="draft-error-box">
                        <strong>⚠️ Sync Notice:</strong> {draft.sync_error}
                      </div>
                    )}

                    {/* Server confirmation */}
                    {draft.server_incident_id && (
                      <div className="draft-confirmed-box">
                        ✓ Confirmed Server Incident #{draft.server_incident_id}
                        {draft.tracking_token && ` (Token: ${draft.tracking_token})`}
                      </div>
                    )}

                    <div className="draft-timestamp">
                      Queued: {new Date(draft.created_at).toLocaleString()}
                      {draft.last_attempted_at && ` | Last Attempt: ${new Date(draft.last_attempted_at).toLocaleTimeString()}`}
                    </div>
                  </div>

                  {/* Actions */}
                  <div className="draft-card-footer">
                    {draft.status !== QUEUE_STATUS.SYNCED && (
                      <button
                        type="button"
                        className="btn-draft-sync"
                        disabled={isItemSyncing || syncAllActive}
                        onClick={() => handleSyncSingle(draft.id)}
                      >
                        {isItemSyncing ? 'Syncing...' : 'Retry Sync'}
                      </button>
                    )}

                    <button
                      type="button"
                      className="btn-draft-delete"
                      disabled={isItemSyncing}
                      onClick={() => setDraftToDelete(draft)}
                      title="Delete draft"
                    >
                      Delete
                    </button>
                  </div>
                </article>
              )
            })
          )}
        </div>

        {/* Confirmation Modal to Prevent Accidental Deletion */}
        {draftToDelete && (
          <div className="delete-confirm-overlay">
            <div className="delete-confirm-dialog">
              <h4>Delete Local Report?</h4>
              <p>
                Are you sure you want to remove <strong>{draftToDelete.id}</strong> (
                {draftToDelete.location})?
              </p>
              {draftToDelete.status !== QUEUE_STATUS.SYNCED && (
                <div className="delete-warning-text">
                  ⚠️ WARNING: This report has NOT been synchronized to the server. Deleting it will permanently erase the report.
                </div>
              )}
              <div className="confirm-btn-row">
                <button
                  type="button"
                  className="btn-confirm-delete"
                  onClick={handleConfirmDelete}
                >
                  Yes, Delete Draft
                </button>
                <button
                  type="button"
                  className="btn-cancel-delete"
                  onClick={() => setDraftToDelete(null)}
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>
        )}
      </aside>
    </div>
  )
}

