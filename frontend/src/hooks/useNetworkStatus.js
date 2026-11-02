import { useState, useEffect, useCallback } from 'react'
import { isSyncing, addSyncListener, syncAllPending } from '../services/syncService.js'
import { getQueueStats } from '../services/offlineQueueService.js'
import { getApiUrl } from '../config.js'

const SYNC_PROBE_URL = getApiUrl('/api/v3/sync/status')
const HEALTH_URL = getApiUrl('/health')
const PROBE_TIMEOUT_MS = 3500

/**
 * Custom hook for network connectivity monitoring, backend reachability probing,
 * offline synchronization state, and persistent low-bandwidth mode settings.
 */
export function useNetworkStatus() {
  const [isOnline, setIsOnline] = useState(() => (typeof navigator !== 'undefined' ? navigator.onLine : true))
  const [isBackendReachable, setIsBackendReachable] = useState(true)
  const [isSyncActive, setIsSyncActive] = useState(() => isSyncing())
  const [lastChecked, setLastChecked] = useState(null)
  const [queueStats, setQueueStats] = useState({
    total: 0,
    pending: 0,
    syncing: 0,
    synced: 0,
    failed: 0,
    needs_review: 0,
  })

  const [lowBandwidthMode, setLowBandwidthMode] = useState(() => {
    try {
      return localStorage.getItem('crisismind_low_bandwidth') === 'true'
    } catch {
      return false
    }
  })

  const toggleLowBandwidthMode = useCallback(() => {
    setLowBandwidthMode((prev) => {
      const next = !prev
      try {
        localStorage.setItem('crisismind_low_bandwidth', String(next))
      } catch {
        // Ignore storage access errors
      }
      return next
    })
  }, [])

  const refreshQueueStats = useCallback(async () => {
    try {
      const stats = await getQueueStats()
      setQueueStats(stats)
    } catch {
      // ignore
    }
  }, [])

  const checkConnectivity = useCallback(async () => {
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      setIsOnline(false)
      setIsBackendReachable(false)
      setLastChecked(new Date())
      refreshQueueStats()
      return { online: false, backend: false }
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
        resp = await fetch(HEALTH_URL, {
          method: 'GET',
          cache: 'no-store',
          signal: controller.signal,
        })
      }
      clearTimeout(timeoutId)

      const reachable = Boolean(resp && resp.ok)
      setIsOnline(true)
      setIsBackendReachable(reachable)
      setLastChecked(new Date())
      refreshQueueStats()
      return { online: true, backend: reachable }
    } catch {
      setIsBackendReachable(false)
      setLastChecked(new Date())
      refreshQueueStats()
      return { online: typeof navigator !== 'undefined' ? navigator.onLine : false, backend: false }
    }
  }, [refreshQueueStats])

  useEffect(() => {
    const handleOnline = () => {
      setIsOnline(true)
      checkConnectivity().then(({ backend }) => {
        if (backend) {
          syncAllPending()
        }
      })
    }

    const handleOffline = () => {
      setIsOnline(false)
      setIsBackendReachable(false)
      refreshQueueStats()
    }

    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)

    // Initial probe & queue stat load
    checkConnectivity()
    refreshQueueStats()

    // Listen to sync engine events
    const unsub = addSyncListener(() => {
      setIsSyncActive(isSyncing())
      refreshQueueStats()
    })

    // Non-aggressive 30-second heartbeat check
    const interval = setInterval(() => {
      if (typeof navigator !== 'undefined' && navigator.onLine) {
        checkConnectivity()
      }
    }, 30000)

    return () => {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
      clearInterval(interval)
      unsub()
    }
  }, [checkConnectivity, refreshQueueStats])

  // Derive composite connection state
  let connectionState = 'online'
  if (!isOnline) {
    connectionState = 'offline'
  } else if (!isBackendReachable) {
    connectionState = 'server_unavailable'
  } else if (isSyncActive) {
    connectionState = 'syncing'
  } else if (queueStats.failed > 0 || queueStats.needs_review > 0) {
    connectionState = 'sync_error'
  }

  return {
    isOnline,
    isBackendReachable,
    isFullyConnected: isOnline && isBackendReachable,
    connectionState, // 'online' | 'offline' | 'server_unavailable' | 'syncing' | 'sync_error'
    isSyncActive,
    queueStats,
    lastChecked,
    checkConnectivity,
    refreshQueueStats,
    triggerSyncAll: syncAllPending,
    lowBandwidthMode,
    toggleLowBandwidthMode,
  }
}
