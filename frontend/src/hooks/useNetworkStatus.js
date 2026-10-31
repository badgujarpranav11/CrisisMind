import { useState, useEffect, useCallback } from 'react'

const HEALTH_URL = 'http://127.0.0.1:8000/health'
const PROBE_TIMEOUT_MS = 3500

/**
 * Custom hook for network connectivity monitoring, backend health probing,
 * and persistent low-bandwidth mode settings.
 */
export function useNetworkStatus() {
  const [isOnline, setIsOnline] = useState(() => (typeof navigator !== 'undefined' ? navigator.onLine : true))
  const [isBackendReachable, setIsBackendReachable] = useState(true)
  const [lastChecked, setLastChecked] = useState(null)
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

  const checkConnectivity = useCallback(async () => {
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      setIsOnline(false)
      setIsBackendReachable(false)
      setLastChecked(new Date())
      return { online: false, backend: false }
    }

    try {
      const controller = new AbortController()
      const timeoutId = setTimeout(() => controller.abort(), PROBE_TIMEOUT_MS)

      const resp = await fetch(HEALTH_URL, {
        method: 'GET',
        cache: 'no-store',
        signal: controller.signal,
      })
      clearTimeout(timeoutId)

      const reachable = resp.ok
      setIsOnline(true)
      setIsBackendReachable(reachable)
      setLastChecked(new Date())
      return { online: true, backend: reachable }
    } catch {
      // Backend unreachable or request timed out
      setIsBackendReachable(false)
      setLastChecked(new Date())
      return { online: typeof navigator !== 'undefined' ? navigator.onLine : false, backend: false }
    }
  }, [])

  useEffect(() => {
    const handleOnline = () => {
      setIsOnline(true)
      checkConnectivity()
    }

    const handleOffline = () => {
      setIsOnline(false)
      setIsBackendReachable(false)
    }

    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)

    // Initial check
    checkConnectivity()

    // Regular connectivity heartbeat (every 30s)
    const interval = setInterval(() => {
      checkConnectivity()
    }, 30000)

    return () => {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
      clearInterval(interval)
    }
  }, [checkConnectivity])

  return {
    isOnline,
    isBackendReachable,
    isFullyConnected: isOnline && isBackendReachable,
    lastChecked,
    checkConnectivity,
    lowBandwidthMode,
    toggleLowBandwidthMode,
  }
}

