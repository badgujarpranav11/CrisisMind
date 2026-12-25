import { useNetworkStatus } from '../hooks/useNetworkStatus.js'
import './ConnectionStatus.css'

export default function ConnectionStatus({ onOpenQueue, compact = false }) {
  const { connectionState, queueStats } = useNetworkStatus()

  const pendingCount = (queueStats?.pending || 0) + (queueStats?.syncing || 0)
  const alertCount = (queueStats?.failed || 0) + (queueStats?.needs_review || 0)

  const configMap = {
    online: {
      label: 'SYSTEM ONLINE',
      badgeClass: 'status-online',
      dotClass: 'dot-online',
      description: 'Fully connected to CrisisMind backend',
    },
    offline: {
      label: 'OFFLINE',
      badgeClass: 'status-offline',
      dotClass: 'dot-offline',
      description: 'Browser is currently offline',
    },
    server_unavailable: {
      label: 'SERVER UNAVAILABLE',
      badgeClass: 'status-unavailable',
      dotClass: 'dot-unavailable',
      description: 'Internet active, but CrisisMind server is unreachable',
    },
    syncing: {
      label: 'SYNCING QUEUE',
      badgeClass: 'status-syncing',
      dotClass: 'dot-syncing',
      description: 'Synchronizing offline incident reports...',
    },
    sync_error: {
      label: 'SYNC ERROR',
      badgeClass: 'status-sync-error',
      dotClass: 'dot-sync-error',
      description: 'Some reports failed to synchronize and require review',
    },
  }

  const currentConfig = configMap[connectionState] || configMap.online

  return (
    <div
      className={`connection-status-pill ${currentConfig.badgeClass} ${compact ? 'compact' : ''} ${onOpenQueue ? 'clickable' : ''}`}
      onClick={onOpenQueue}
      title={`${currentConfig.description}. Click to open offline queue.`}
      role={onOpenQueue ? 'button' : 'status'}
      tabIndex={onOpenQueue ? 0 : undefined}
      onKeyDown={(e) => {
        if (onOpenQueue && (e.key === 'Enter' || e.key === ' ')) {
          e.preventDefault()
          onOpenQueue()
        }
      }}
    >
      <span className={`status-dot ${currentConfig.dotClass}`} aria-hidden="true" />
      <span className="status-label">{currentConfig.label}</span>

      {pendingCount > 0 && (
        <span className="pending-badge" title={`${pendingCount} reports queued locally`}>
          {pendingCount} Queued
        </span>
      )}

      {alertCount > 0 && (
        <span className="alert-badge" title={`${alertCount} reports require attention`}>
          ⚠️ {alertCount}
        </span>
      )}
    </div>
  )
}

