import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { login } from '../services/authService.js'
import './LoginPage.css'

export default function LoginPage() {
  const isDevMode = import.meta.env.DEV || import.meta.env.VITE_SHOW_DEMO_CREDENTIALS === 'true'
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')

  const navigate = useNavigate()
  const location = useLocation()
  const from = location.state?.from?.pathname || '/dashboard'

  async function handleSubmit(e) {
    e.preventDefault()
    setIsLoading(true)
    setError('')

    try {
      const data = await login(username.trim(), password)
      const role = (data?.user?.role || '').toLowerCase()
      const target =
        role === 'volunteer' && from !== '/volunteer/dashboard'
          ? '/volunteer/dashboard'
          : from
      navigate(target, { replace: true })
    } catch (err) {
      setError(err.message || 'Login failed. Invalid username or password.')
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="login-page-container">
      <div className="login-modal-box">
        <div className="login-brand-header">
          <Link to="/" className="login-brand-link">
            <span className="brand-mark" aria-hidden="true">✦</span>
            <span>CRISIS MIND</span>
          </Link>
          <span className="auth-level-badge">RESPONDER PORTAL</span>
        </div>

        <div className="login-headings">
          <h1>Command Center Access</h1>
          <p>Sign in to access live triage radar, incident status, and dispatch controls.</p>
        </div>

        {isDevMode && (
          <div className="demo-credentials-banner">
            <span className="demo-badge">ISOLATED DEMO ACCESS</span>
            <p>
              <strong>User:</strong> <code>responder@crisismind.org</code><br />
              <strong>Pass:</strong> Configured locally via <code>setup_avishkar_demo.py</code>
            </p>
          </div>
        )}

        {error && <div className="alert-message error" role="alert">{error}</div>}

        <form onSubmit={handleSubmit} className="login-form">
          <div className="form-group">
            <label htmlFor="login-username">Responder Username / Email</label>
            <input
              id="login-username"
              type="text"
              className="form-input"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              autoComplete="username"
            />
          </div>

          <div className="form-group">
            <label htmlFor="login-password">Password</label>
            <input
              id="login-password"
              type="password"
              className="form-input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              autoComplete="current-password"
            />
          </div>

          <button
            type="submit"
            className="btn-login-submit"
            disabled={isLoading}
          >
            {isLoading ? 'AUTHENTICATING…' : 'SIGN IN TO COMMAND CENTER'}
          </button>
        </form>

        <div className="login-footer-links">
          <Link to="/">← Return to Public Homepage</Link>
          <Link to="/report">Citizen Emergency Reporting</Link>
        </div>
      </div>
    </div>
  )
}

