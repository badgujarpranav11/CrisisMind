import './AlertBadge.css'

function AlertBadge({ unreadCount, onOpen }) {
  return (
    <button type="button" className={`alert-badge ${unreadCount ? 'has-unread' : ''}`} onClick={onOpen} aria-label={`${unreadCount} unread emergency alerts`}>
      <span aria-hidden="true">⚠</span>
      <span>ALERTS</span>
      {unreadCount > 0 && <b>{unreadCount > 99 ? '99+' : unreadCount}</b>}
    </button>
  )
}

export default AlertBadge
