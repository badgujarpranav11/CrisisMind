import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { getCurrentUser, isAuthenticated, logout } from '../services/authService.js'
import ConnectionStatus from './ConnectionStatus.jsx'
import OfflineQueuePanel from './OfflineQueuePanel.jsx'
import './Navbar.css'

export default function Navbar() {
  const [isQueueOpen, setIsQueueOpen] = useState(false)
  const location = useLocation()
  const navigate = useNavigate()
  const authenticated = isAuthenticated()
  const user = getCurrentUser()

  function handleLogout() {
    logout()
    navigate('/')
  }

  return (
    <header className="crisismind-navbar">
      <Link to="/" className="navbar-brand">
        <span className="brand-symbol" aria-hidden="true">✦</span>
        <div className="brand-titles">
          <span className="brand-title">CRISIS MIND</span>
          <span className="brand-subtitle">AI-Assisted Emergency Intelligence</span>
        </div>
      </Link>

      <nav className="navbar-nav">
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
          to="/risk-lab"
          className={`nav-link ${location.pathname === '/risk-lab' ? 'active' : ''}`}
        >
          Risk Lab
        </Link>
        <Link
          to="/digital-twin"
          className={`nav-link ${location.pathname === '/digital-twin' ? 'active' : ''}`}
        >
          Digital Twin
        </Link>
        <Link
          to="/resource-optimizer"
          className={`nav-link ${location.pathname === '/resource-optimizer' ? 'active' : ''}`}
        >
          Resource Optimizer
        </Link>
        <Link
          to="/satellite-lab"
          className={`nav-link ${location.pathname === '/satellite-lab' ? 'active' : ''}`}
        >
          Satellite Lab
        </Link>
        <Link
          to="/explainability"
          className={`nav-link ${location.pathname === '/explainability' ? 'active' : ''}`}
        >
          Explainability
        </Link>
        <Link
          to="/analytics"
          className={`nav-link ${location.pathname === '/analytics' ? 'active' : ''}`}
        >
          Smart Analytics
        </Link>
        <Link
          to="/geospatial"
          className={`nav-link ${location.pathname === '/geospatial' ? 'active' : ''}`}
        >
          Geospatial Map
        </Link>
        <Link
          to="/ml-lab"
          className={`nav-link ${location.pathname === '/ml-lab' ? 'active' : ''}`}
        >
          ML Risk Engine
        </Link>
        <Link
          to="/volunteer/register"
          className={`nav-link ${location.pathname === '/volunteer/register' ? 'active' : ''}`}
        >
          Join as Volunteer
        </Link>
        <Link
          to="/volunteer/dashboard"
          className={`nav-link ${location.pathname === '/volunteer/dashboard' ? 'active' : ''}`}
        >
          Volunteer Portal
        </Link>
        <Link
          to="/coordination"
          className={`nav-link ${location.pathname === '/coordination' ? 'active' : ''}`}
        >
          Coordination Center
        </Link>
        <Link
          to="/dashboard"
          className={`nav-link ${location.pathname === '/dashboard' ? 'active' : ''}`}
        >
          Command Center
        </Link>
        <Link
          to="/monitoring"
          className={`nav-link ${location.pathname === '/monitoring' ? 'active' : ''}`}
        >
          System Health
        </Link>
      </nav>

      <div className="navbar-actions">
        <ConnectionStatus onOpenQueue={() => setIsQueueOpen(true)} />

        {authenticated ? (
          <div className="user-session-pill">
            <span className="user-role-tag">{user?.role || 'Responder'}</span>
            <button type="button" className="btn-logout" onClick={handleLogout}>
              Logout
            </button>
          </div>
        ) : (
          <Link to="/login" className="btn-login-nav">
            Responder Login
          </Link>
        )}
      </div>
      <OfflineQueuePanel isOpen={isQueueOpen} onClose={() => setIsQueueOpen(false)} />
    </header>
  )
}

