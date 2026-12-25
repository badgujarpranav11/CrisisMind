import { useCallback, useEffect, useRef, useState } from 'react'
import { getCurrentUser, isAuthenticated, getToken } from '../services/authService.js'
import { getWebSocketUrl } from '../config.js'

const WS_BASE_URL = getWebSocketUrl('/ws/incidents')
const HEARTBEAT_INTERVAL_MS = 25000
const MAX_BACKOFF_MS = 10000
const INITIAL_BACKOFF_MS = 1000
const MAX_SEEN_EVENT_CACHE = 200

/**
 * Custom React hook for live authenticated emergency incident stream.
 *
 * Provides:
 * - Automatic connection management and backoff reconnection.
 * - Heartbeat keep-alive.
 * - Strict duplicate event suppression via event_id tracking.
 * - Authoritative snapshot refresh trigger on (re)connection.
 */
export function useEmergencySocket({ onEvent, onSnapshotSync } = {}) {
  const [connectionStatus, setConnectionStatus] = useState('CONNECTING')
  const [lastEvent, setLastEvent] = useState(null)

  const socketRef = useRef(null)
  const reconnectTimeoutRef = useRef(null)
  const heartbeatIntervalRef = useRef(null)
  const retryCountRef = useRef(0)
  const seenEventIdsRef = useRef(new Set())
  const isMountedRef = useRef(true)

  // Hold latest callbacks without re-triggering socket connection
  const onEventRef = useRef(onEvent)
  const onSnapshotSyncRef = useRef(onSnapshotSync)
  useEffect(() => {
    onEventRef.current = onEvent
    onSnapshotSyncRef.current = onSnapshotSync
  }, [onEvent, onSnapshotSync])

  const recordEvent = useCallback((event) => {
    if (!event || !event.event_id) return false

    if (seenEventIdsRef.current.has(event.event_id)) {
      return false // Duplicate event suppressed
    }

    // Maintain bounded cache size
    if (seenEventIdsRef.current.size >= MAX_SEEN_EVENT_CACHE) {
      const oldestKeys = Array.from(seenEventIdsRef.current).slice(0, 50)
      for (const key of oldestKeys) seenEventIdsRef.current.delete(key)
    }

    seenEventIdsRef.current.add(event.event_id)
    return true
  }, [])

  const connect = useCallback(() => {
    const currentUser = getCurrentUser()
    const userRole = (currentUser?.role || '').toLowerCase()
    if (!isAuthenticated() || !['responder', 'admin'].includes(userRole)) {
      setConnectionStatus('UNAUTHORIZED')
      return
    }

    // Clear any pending timers
    if (reconnectTimeoutRef.current) clearTimeout(reconnectTimeoutRef.current)
    if (heartbeatIntervalRef.current) clearInterval(heartbeatIntervalRef.current)

    // Close any previous socket cleanly
    if (socketRef.current) {
      try {
        socketRef.current.onclose = null
        socketRef.current.onerror = null
        socketRef.current.close()
      } catch {
        // Ignored
      }
    }

    const token = getToken()
    const wsUrl = token ? `${WS_BASE_URL}?token=${encodeURIComponent(token)}` : WS_BASE_URL
    setConnectionStatus((prev) => (prev === 'CONNECTED' ? 'CONNECTED' : 'CONNECTING'))

    try {
      const socket = new WebSocket(wsUrl)
      socketRef.current = socket

      socket.onopen = () => {
        if (!isMountedRef.current) return
        setConnectionStatus('CONNECTED')
        retryCountRef.current = 0

        // Synchronize full snapshot from REST API on successful connect/reconnect
        if (typeof onSnapshotSyncRef.current === 'function') {
          onSnapshotSyncRef.current()
        }

        // Establish heartbeat keep-alive
        heartbeatIntervalRef.current = setInterval(() => {
          if (socket.readyState === WebSocket.OPEN) {
            socket.send('ping')
          }
        }, HEARTBEAT_INTERVAL_MS)
      }

      socket.onmessage = (messageEvent) => {
        if (!isMountedRef.current) return
        if (messageEvent.data === 'pong') return

        try {
          const parsed = JSON.parse(messageEvent.data)

          // Suppress duplicate events
          if (!recordEvent(parsed)) {
            return
          }

          setLastEvent(parsed)
          if (typeof onEventRef.current === 'function') {
            onEventRef.current(parsed)
          }
        } catch (err) {
          console.warn('Unable to parse incoming WebSocket message:', err)
        }
      }

      socket.onerror = () => {
        if (!isMountedRef.current) return
        // Socket error is immediately followed by close; let onclose handle reconnection
      }

      socket.onclose = (closeEvent) => {
        if (!isMountedRef.current) return
        if (heartbeatIntervalRef.current) clearInterval(heartbeatIntervalRef.current)

        // If closed due to policy violation (invalid/expired credentials), don't retry loop
        if (closeEvent.code === 1008 || closeEvent.code === 4401) {
          setConnectionStatus('UNAUTHORIZED')
          return
        }

        setConnectionStatus('RECONNECTING')

        // Calculate jittered exponential backoff
        const baseDelay = Math.min(
          INITIAL_BACKOFF_MS * Math.pow(1.5, retryCountRef.current),
          MAX_BACKOFF_MS,
        )
        const jitter = Math.random() * 500
        const delay = baseDelay + jitter
        retryCountRef.current += 1

        reconnectTimeoutRef.current = setTimeout(() => {
          if (isMountedRef.current) {
            connect()
          }
        }, delay)
      }
    } catch (err) {
      console.warn('Failed to establish WebSocket connection:', err)
      setConnectionStatus('DISCONNECTED')
    }
  }, [recordEvent])

  useEffect(() => {
    isMountedRef.current = true
    connect()

    return () => {
      isMountedRef.current = false
      if (reconnectTimeoutRef.current) clearTimeout(reconnectTimeoutRef.current)
      if (heartbeatIntervalRef.current) clearInterval(heartbeatIntervalRef.current)
      if (socketRef.current) {
        try {
          socketRef.current.onclose = null
          socketRef.current.close()
        } catch {
          // Ignored
        }
      }
    }
  }, [connect])

  const reconnect = useCallback(() => {
    retryCountRef.current = 0
    connect()
  }, [connect])

  return {
    connectionStatus,
    isConnected: connectionStatus === 'CONNECTED',
    lastEvent,
    reconnect,
  }
}

