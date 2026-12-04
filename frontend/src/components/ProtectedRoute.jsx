import { useEffect, useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import {
  checkSession,
  getCurrentUser,
  isAuthResolved,
  isAuthenticated,
  subscribeAuth,
} from '../services/authService.js'

export default function ProtectedRoute({ children, allowedRoles = null }) {
  const location = useLocation()
  const [resolved, setResolved] = useState(isAuthResolved())
  const [authed, setAuthed] = useState(isAuthenticated())
  const [currentUser, setCurrentUser] = useState(getCurrentUser())

  useEffect(() => {
    let isMounted = true
    if (!isAuthResolved()) {
      checkSession().then(() => {
        if (isMounted) {
          setResolved(true)
          setAuthed(isAuthenticated())
          setCurrentUser(getCurrentUser())
        }
      })
    }
    const unsubscribe = subscribeAuth(() => {
      if (isMounted) {
        setResolved(true)
        setAuthed(isAuthenticated())
        setCurrentUser(getCurrentUser())
      }
    })
    return () => {
      isMounted = false
      unsubscribe()
    }
  }, [])

  if (!resolved) {
    return (
      <div
        style={{
          minHeight: '100vh',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          background: '#0b0f19',
          color: '#38bdf8',
          fontFamily: 'sans-serif',
          gap: '1rem',
        }}
      >
        <div
          style={{
            width: '32px',
            height: '32px',
            border: '3px solid rgba(56, 189, 248, 0.2)',
            borderTopColor: '#38bdf8',
            borderRadius: '50%',
            animation: 'spin 1s linear infinite',
          }}
        />
        <span style={{ fontSize: '0.85rem', fontWeight: 600, letterSpacing: '0.05em' }}>
          VERIFYING SESSION...
        </span>
        <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      </div>
    )
  }

  if (!authed) {
    return <Navigate to="/login" state={{ from: location }} replace />
  }

  if (Array.isArray(allowedRoles) && allowedRoles.length > 0) {
    const userRole = (currentUser?.role || '').toLowerCase()
    const normalizedAllowed = allowedRoles.map((r) => String(r).toLowerCase())
    if (!normalizedAllowed.includes(userRole)) {
      const fallbackPath = userRole === 'volunteer' ? '/volunteer/dashboard' : '/'
      return <Navigate to={fallbackPath} replace />
    }
  }

  return children
}
