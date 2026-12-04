import { Link } from 'react-router-dom'

/**
 * Shared error banner for authenticated command and lab views.
 * Suppresses futile retry actions on 401/403 responses and provides a Sign In link.
 */
export default function LabErrorBanner({
  error,
  className = 'dt-error-alert',
  msgClassName = 'error-msg',
  prefix = '',
  onRetry = null,
  retryLabel = 'Retry',
  onDismiss = null,
  dismissClassName = 'btn-error-dismiss',
}) {
  if (!error) return null

  const normalized = String(error).toLowerCase()
  const isAuthError =
    normalized.includes('sign in') ||
    normalized.includes('authentication') ||
    normalized.includes('access restricted')

  return (
    <div className={className} role="alert">
      <span className="error-icon" aria-hidden="true">⚠️</span>
      <span className={msgClassName}>
        {prefix && <strong>{prefix} </strong>}
        {error}
      </span>
      {isAuthError && (
        <Link to="/login" className={dismissClassName || 'btn-retry'} style={{ textDecoration: 'none' }}>
          Sign In
        </Link>
      )}
      {!isAuthError && onRetry && (
        <button type="button" className="btn-retry" onClick={onRetry}>
          {retryLabel}
        </button>
      )}
      {onDismiss && (
        <button type="button" className={dismissClassName} onClick={onDismiss}>
          Dismiss
        </button>
      )}
    </div>
  )
}
