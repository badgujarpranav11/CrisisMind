import { useEffect, useState, useRef } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import {
  checkSession,
  getCurrentUser,
  isAuthResolved,
  isAuthenticated,
  logout,
  subscribeAuth,
} from '../services/authService.js'
import ConnectionStatus from './ConnectionStatus.jsx'
import OfflineQueuePanel from './OfflineQueuePanel.jsx'
import './Navbar.css'

const AI_LABS_LINKS = [
  { path: '/digital-twin', label: 'Digital Twin Simulation', icon: '🏙️' },
  { path: '/resource-optimizer', label: 'Resource Optimizer', icon: '🚑' },
  { path: '/risk-lab', label: 'Disaster Risk Lab', icon: '⚠️' },
  { path: '/ml-lab', label: 'ML Risk Engine', icon: '🤖' },
  { path: '/satellite-lab', label: 'Satellite Analysis Lab', icon: '🛰️' },
  { path: '/explainability', label: 'Explainability Lab', icon: '🔍' },
  { path: '/geospatial', label: 'Geospatial Map', icon: '🗺️' },
  { path: '/analytics', label: 'Smart Analytics', icon: '📊' },
]

const OPS_COMMUNITY_LINKS = [
  { path: '/coordination', label: 'Coordination Center', icon: '🎯' },
  { path: '/volunteer/dashboard', label: 'Volunteer Portal', icon: '👥' },
  { path: '/volunteer/register', label: 'Join as Volunteer', icon: '🤝' },
  { path: '/monitoring', label: 'System Health', icon: '💓' },
]

export default function Navbar() {
  const [isQueueOpen, setIsQueueOpen] = useState(false)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [activeDropdown, setActiveDropdown] = useState(null) // 'labs' | 'ops' | null
  const location = useLocation()
  const navigate = useNavigate()
  const [user, setUser] = useState(getCurrentUser())
  const [authenticated, setAuthenticated] = useState(isAuthenticated())
  const navRef = useRef(null)

  useEffect(() => {
    let isMounted = true
    if (!isAuthResolved()) {
      checkSession().then(() => {
        if (isMounted) {
          setUser(getCurrentUser())
          setAuthenticated(isAuthenticated())
        }
      })
    }
    const unsubscribe = subscribeAuth(() => {
      if (isMounted) {
        setUser(getCurrentUser())
        setAuthenticated(isAuthenticated())
      }
    })
    return () => {
      isMounted = false
      unsubscribe()
    }
  }, [])

  // Close menus on route navigation
  useEffect(() => {
    setMobileMenuOpen(false)
    setActiveDropdown(null)
  }, [location.pathname])

  // Close menus when clicking outside or pressing Escape
  useEffect(() => {
    function handleClickOutside(event) {
      if (navRef.current && !navRef.current.contains(event.target)) {
        setActiveDropdown(null)
      }
    }
    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        setActiveDropdown(null)
        setMobileMenuOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [])

  async function handleLogout() {
    await logout()
    navigate('/')
  }

  const isLabsActive = AI_LABS_LINKS.some((item) => item.path === location.pathname)
  const isOpsActive = OPS_COMMUNITY_LINKS.some((item) => item.path === location.pathname)

  function toggleDropdown(menuName) {
    setActiveDropdown((prev) => (prev === menuName ? null : menuName))
  }

  return (
    <header className="crisismind-navbar" ref={navRef}>
      <Link to="/" className="navbar-brand" aria-label="CrisisMind 3.0 Homepage">
        <span className="brand-symbol" aria-hidden="true">✦</span>
        <div className="brand-titles">
          <span className="brand-title">CRISIS MIND</span>
          <span className="brand-subtitle">AI-Assisted Emergency Intelligence</span>
        </div>
      </Link>

      {/* Desktop Navigation */}
      <nav className="navbar-nav desktop-nav" aria-label="Main Navigation">
        <Link
          to="/"
          className={`nav-link ${location.pathname === '/' ? 'active' : ''}`}
        >
          Home
        </Link>
        <Link
          to="/report"
          className={`nav-link ${location.pathname === '/report' ? 'active' : ''}`}
        >
          Citizen Portal
        </Link>
        <Link
          to="/dashboard"
          className={`nav-link ${location.pathname === '/dashboard' ? 'active' : ''}`}
        >
          Command Center
        </Link>

        {/* AI Labs Dropdown */}
        <div className="nav-dropdown-wrapper">
          <button
            type="button"
            className={`nav-link dropdown-toggle ${isLabsActive ? 'active' : ''}`}
            onClick={() => toggleDropdown('labs')}
            aria-expanded={activeDropdown === 'labs'}
            aria-haspopup="true"
          >
            <span>AI Labs & Tools</span>
            <span className={`dropdown-caret ${activeDropdown === 'labs' ? 'open' : ''}`} aria-hidden="true">▾</span>
          </button>
          {activeDropdown === 'labs' && (
            <div className="dropdown-menu" role="menu">
              {AI_LABS_LINKS.map((item) => (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`dropdown-item ${location.pathname === item.path ? 'active' : ''}`}
                  role="menuitem"
                >
                  <span className="dropdown-icon" aria-hidden="true">{item.icon}</span>
                  <span>{item.label}</span>
                </Link>
              ))}
            </div>
          )}
        </div>

        {/* Operations & Community Dropdown */}
        <div className="nav-dropdown-wrapper">
          <button
            type="button"
            className={`nav-link dropdown-toggle ${isOpsActive ? 'active' : ''}`}
            onClick={() => toggleDropdown('ops')}
            aria-expanded={activeDropdown === 'ops'}
            aria-haspopup="true"
          >
            <span>Operations</span>
            <span className={`dropdown-caret ${activeDropdown === 'ops' ? 'open' : ''}`} aria-hidden="true">▾</span>
          </button>
          {activeDropdown === 'ops' && (
            <div className="dropdown-menu" role="menu">
              {OPS_COMMUNITY_LINKS.map((item) => (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`dropdown-item ${location.pathname === item.path ? 'active' : ''}`}
                  role="menuitem"
                >
                  <span className="dropdown-icon" aria-hidden="true">{item.icon}</span>
                  <span>{item.label}</span>
                </Link>
              ))}
            </div>
          )}
        </div>
      </nav>

      {/* Actions & Utilities */}
      <div className="navbar-actions">
        <ConnectionStatus onOpenQueue={() => setIsQueueOpen(true)} />

        {authenticated ? (
          <div className="user-session-pill">
            <span className="user-role-tag">{user?.role || 'Responder'}</span>
            <button
              type="button"
              className="btn-logout"
              onClick={handleLogout}
              aria-label="Logout responder session"
            >
              Logout
            </button>
          </div>
        ) : (
          <Link to="/login" className="btn-login-nav">
            Responder Login
          </Link>
        )}

        {/* Mobile Hamburger Button */}
        <button
          type="button"
          className="mobile-menu-btn"
          onClick={() => setMobileMenuOpen((prev) => !prev)}
          aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
          aria-expanded={mobileMenuOpen}
        >
          <span className="hamburger-bar" />
          <span className="hamburger-bar" />
          <span className="hamburger-bar" />
        </button>
      </div>

      {/* Mobile Drawer Navigation */}
      {mobileMenuOpen && (
        <div className="mobile-drawer-overlay" onClick={() => setMobileMenuOpen(false)}>
          <div className="mobile-drawer" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true" aria-label="Mobile Navigation">
            <div className="mobile-drawer-header">
              <span className="drawer-title">Navigation Menu</span>
              <button
                type="button"
                className="btn-drawer-close"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close menu"
              >
                ✕
              </button>
            </div>

            <div className="mobile-nav-group">
              <span className="mobile-group-title">Core Operations</span>
              <Link to="/" className={`mobile-nav-link ${location.pathname === '/' ? 'active' : ''}`}>
                Home
              </Link>
              <Link to="/report" className={`mobile-nav-link ${location.pathname === '/report' ? 'active' : ''}`}>
                Citizen Emergency Portal
              </Link>
              <Link to="/dashboard" className={`mobile-nav-link ${location.pathname === '/dashboard' ? 'active' : ''}`}>
                Command Center Dashboard
              </Link>
            </div>

            <div className="mobile-nav-group">
              <span className="mobile-group-title">AI Labs & Simulation</span>
              {AI_LABS_LINKS.map((item) => (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`mobile-nav-link ${location.pathname === item.path ? 'active' : ''}`}
                >
                  <span className="mobile-nav-icon">{item.icon}</span>
                  {item.label}
                </Link>
              ))}
            </div>

            <div className="mobile-nav-group">
              <span className="mobile-group-title">Coordination & Volunteers</span>
              {OPS_COMMUNITY_LINKS.map((item) => (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`mobile-nav-link ${location.pathname === item.path ? 'active' : ''}`}
                >
                  <span className="mobile-nav-icon">{item.icon}</span>
                  {item.label}
                </Link>
              ))}
            </div>
          </div>
        </div>
      )}

      <OfflineQueuePanel isOpen={isQueueOpen} onClose={() => setIsQueueOpen(false)} />
    </header>
  )
}
