import { useEffect, useState, useCallback } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import Navbar from '../components/Navbar.jsx'
import { useNetworkStatus } from '../hooks/useNetworkStatus.js'
import {
  fetchMyVolunteerProfile,
  updateMyVolunteerAvailability,
  fetchMyAssignments,
  updateMyAssignmentStatus,
} from '../services/apiService.js'
import { getCurrentUser, isAuthenticated, logout } from '../services/authService.js'
import './VolunteerDashboard.css'

const disasterIcons = {
  Flood: '🌊',
  Fire: '🔥',
  Earthquake: '🏚️',
  Cyclone: '🌀',
}

export default function VolunteerDashboard() {
  const { isFullyConnected } = useNetworkStatus()
  const [profile, setProfile] = useState(null)
  const [assignments, setAssignments] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionMessage, setActionMessage] = useState('')
  const [availabilityUpdating, setAvailabilityUpdating] = useState(false)
  const [updatingTaskId, setUpdatingTaskId] = useState(null)

  const navigate = useNavigate()
  const user = getCurrentUser()

  useEffect(() => {
    if (!isAuthenticated()) {
      navigate('/login')
    }
  }, [navigate])

  const loadData = useCallback(async () => {
    setIsLoading(true)
    setError('')
    try {
      const [profileData, tasksData] = await Promise.all([
        fetchMyVolunteerProfile(),
        fetchMyAssignments().catch(() => ({ assignments: [] })),
      ])
      setProfile(profileData.volunteer || null)
      setAssignments(tasksData.assignments || [])
    } catch (err) {
      setError(err.message || 'Failed to load volunteer portal information.')
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleAvailabilityChange = async (newAvailability) => {
    if (!isFullyConnected) {
      setError('Cannot update availability while offline. Connect to network first.')
      return
    }
    setAvailabilityUpdating(true)
    setActionMessage('')
    try {
      await updateMyVolunteerAvailability(newAvailability)
      setProfile((prev) => (prev ? { ...prev, availability: newAvailability } : prev))
      setActionMessage(`Availability state updated to '${newAvailability.toUpperCase()}'.`)
      setTimeout(() => setActionMessage(''), 4000)
    } catch (err) {
      setError(err.message || 'Failed to update availability state.')
    } finally {
      setAvailabilityUpdating(false)
    }
  }

  const handleTaskStatusTransition = async (taskId, newStatus) => {
    if (!isFullyConnected) {
      setError('Cannot update task status while offline. Connect to network first.')
      return
    }
    setUpdatingTaskId(taskId)
    setActionMessage('')
    try {
      const res = await updateMyAssignmentStatus(taskId, newStatus)
      setAssignments((prev) =>
        prev.map((a) => (a.id === taskId ? res.assignment : a))
      )
      setActionMessage(`Task #${taskId} transitioned to '${newStatus.toUpperCase()}'.`)
      setTimeout(() => setActionMessage(''), 4000)
    } catch (err) {
      setError(err.message || `Failed to update task #${taskId}.`)
    } finally {
      setUpdatingTaskId(null)
    }
  }

  return (
    <div className="volunteer-dashboard-page">
      <Navbar />

      <main className="volunteer-portal-container">
        {/* Top Header */}
        <header className="portal-header">
          <div>
            <span className="portal-tag">FIELD VOLUNTEER CONSOLE</span>
            <h1>Volunteer Operations Dashboard</h1>
            <p className="portal-subtitle">
              Manage your on-duty availability, inspect assigned simulated response tasks, and submit operational progress.
            </p>
          </div>

          <div className="header-actions">
            <button
              type="button"
              className="btn-refresh"
              onClick={loadData}
              disabled={isLoading}
              title="Refresh Data"
            >
              🔄 Refresh
            </button>
            <button
              type="button"
              className="btn-logout"
              onClick={() => {
                logout()
                navigate('/login')
              }}
            >
              Log Out
            </button>
          </div>
        </header>

        {/* Offline notice */}
        {!isFullyConnected && (
          <div className="volunteer-offline-banner" role="alert">
            <span className="banner-icon" aria-hidden="true">⚠️</span>
            <div>
              <strong>OFFLINE / CONNECTION PAUSED:</strong> You are currently disconnected from the CrisisMind server. Volunteer profile changes, availability toggles, and task check-ins require an active connection and cannot be committed offline.
            </div>
          </div>
        )}

        {/* Action / Error Banners */}
        {actionMessage && (
          <div className="toast-success" role="status">
            <span>✓</span> {actionMessage}
          </div>
        )}
        {error && (
          <div className="toast-error" role="alert">
            <span>⚠️</span> {error}
          </div>
        )}

        {isLoading ? (
          <div className="portal-loading">
            <span className="spinner" aria-hidden="true" />
            <p>Loading your volunteer record and assigned simulated tasks...</p>
          </div>
        ) : profile ? (
          <div className="portal-content-grid">
            {/* Left Column: Volunteer Profile & Availability Control */}
            <aside className="portal-sidebar">
              <section className="profile-card">
                <div className="profile-avatar" aria-hidden="true">
                  {profile.display_name ? profile.display_name.charAt(0).toUpperCase() : 'V'}
                </div>
                <h2>{profile.display_name}</h2>
                <p className="profile-area">📍 {profile.service_area}</p>

                {/* Review Status Pill */}
                <div className={`status-pill ${profile.status}`}>
                  <span className="pill-dot" />
                  STATUS: {String(profile.status).toUpperCase()}
                </div>

                {profile.status === 'pending' && (
                  <div className="pending-advisory-box">
                    <strong>Pending Commander Verification</strong>
                    <p>
                      Your profile is currently under review by emergency commanders. You will be eligible for
                      simulated dispatches once verified.
                    </p>
                  </div>
                )}

                {profile.status === 'suspended' && (
                  <div className="suspended-advisory-box">
                    <strong>Account Suspended</strong>
                    <p>Your volunteer profile has been placed on hold by an emergency administrator.</p>
                  </div>
                )}

                <hr className="divider" />

                {/* Availability State Switcher */}
                <div className="availability-control-section">
                  <label id="availability-label">On-Duty Availability State</label>
                  <p className="avail-hint">Controls dispatcher visibility for proximity task matching.</p>

                  <div className="availability-button-group" role="group" aria-labelledby="availability-label">
                    <button
                      type="button"
                      className={`btn-avail available ${profile.availability === 'available' ? 'active' : ''}`}
                      disabled={availabilityUpdating}
                      onClick={() => handleAvailabilityChange('available')}
                    >
                      <span className="indicator-dot green" />
                      Available
                    </button>
                    <button
                      type="button"
                      className={`btn-avail busy ${profile.availability === 'busy' ? 'active' : ''}`}
                      disabled={availabilityUpdating}
                      onClick={() => handleAvailabilityChange('busy')}
                    >
                      <span className="indicator-dot amber" />
                      Busy
                    </button>
                    <button
                      type="button"
                      className={`btn-avail offline ${profile.availability === 'offline' ? 'active' : ''}`}
                      disabled={availabilityUpdating}
                      onClick={() => handleAvailabilityChange('offline')}
                    >
                      <span className="indicator-dot grey" />
                      Offline
                    </button>
                  </div>
                </div>

                <hr className="divider" />

                {/* Skills & Certifications */}
                <div className="profile-details-section">
                  <h3>Registered Capabilities</h3>
                  <div className="skills-badge-wrap">
                    {profile.skills && profile.skills.length > 0 ? (
                      profile.skills.map((skill) => (
                        <span key={skill} className="skill-pill">
                          {skill.replace('_', ' ').toUpperCase()}
                        </span>
                      ))
                    ) : (
                      <span className="no-skills-text">No skills registered</span>
                    )}
                  </div>

                  {profile.certifications && (
                    <div className="detail-item">
                      <strong>Certifications:</strong>
                      <p>{profile.certifications}</p>
                    </div>
                  )}

                  {profile.notes && (
                    <div className="detail-item">
                      <strong>Equipment / Notes:</strong>
                      <p>{profile.notes}</p>
                    </div>
                  )}
                </div>
              </section>
            </aside>

            {/* Right Column: Assigned Tasks List */}
            <section className="portal-main">
              <div className="tasks-section-header">
                <h2>My Assigned Simulated Tasks ({assignments.length})</h2>
                <span className="simulation-tag">SIMULATION DRILL EXERCISES ONLY</span>
              </div>

              {assignments.length === 0 ? (
                <div className="empty-tasks-card">
                  <span className="empty-icon" aria-hidden="true">📭</span>
                  <h3>No Active Simulated Tasks Dispatched</h3>
                  <p>
                    When an emergency commander assigns you a simulated task based on your skills and location,
                    it will appear here with instructions and operational guidance.
                  </p>
                  <small>Make sure your status is set to &ldquo;AVAILABLE&rdquo; to receive task proposals.</small>
                </div>
              ) : (
                <div className="tasks-list">
                  {assignments.map((task) => {
                    const icon = disasterIcons[task.disaster_type] || '⚠️'
                    const isUpdating = updatingTaskId === task.id

                    return (
                      <article key={task.id} className={`task-card ${task.status}`}>
                        <div className="task-card-header">
                          <div className="task-title-group">
                            <span className="disaster-badge">
                              {icon} {task.disaster_type}
                            </span>
                            <h3>{task.title}</h3>
                          </div>
                          <span className={`task-status-badge ${task.status}`}>
                            {task.status.toUpperCase()}
                          </span>
                        </div>

                        <div className="task-meta-bar">
                          <span>📍 Location: <strong>{task.incident_location || 'Emergency Site'}</strong></span>
                          <span>🎖️ Dispatched By: <strong>{task.assigned_by}</strong></span>
                        </div>

                        <p className="task-description">{task.description}</p>

                        {task.notes && (
                          <div className="task-operational-notes">
                            <strong>Commander Guidance:</strong> {task.notes}
                          </div>
                        )}

                        <div className="task-simulation-disclaimer">
                          🛡️ DEMO / SIMULATION DRILL: Decision-support training task. No real-world dispatch occurs.
                        </div>

                        {/* Interactive Task Lifecycle Actions */}
                        <div className="task-actions-toolbar">
                          {task.status === 'proposed' && (
                            <>
                              <button
                                type="button"
                                className="btn-task accept"
                                disabled={isUpdating}
                                onClick={() => handleTaskStatusTransition(task.id, 'accepted')}
                              >
                                {isUpdating ? 'Updating...' : '✓ Accept Simulated Task'}
                              </button>
                              <button
                                type="button"
                                className="btn-task decline"
                                disabled={isUpdating}
                                onClick={() => handleTaskStatusTransition(task.id, 'declined')}
                              >
                                ✕ Decline Task
                              </button>
                            </>
                          )}

                          {task.status === 'accepted' && (
                            <button
                              type="button"
                              className="btn-task progress"
                              disabled={isUpdating}
                              onClick={() => handleTaskStatusTransition(task.id, 'in_progress')}
                            >
                              {isUpdating ? 'Updating...' : '▶ Start Task (Mark In Progress)'}
                            </button>
                          )}

                          {task.status === 'in_progress' && (
                            <button
                              type="button"
                              className="btn-task complete"
                              disabled={isUpdating}
                              onClick={() => handleTaskStatusTransition(task.id, 'completed')}
                            >
                              {isUpdating ? 'Updating...' : '✓ Mark Task Completed'}
                            </button>
                          )}

                          {task.status === 'completed' && (
                            <span className="task-finished-msg">
                              ✅ Task completed and logged in simulated exercise history.
                            </span>
                          )}

                          {task.status === 'declined' && (
                            <span className="task-finished-msg declined">
                              ✕ Task was declined. Commander has been notified.
                            </span>
                          )}

                          {task.status === 'cancelled' && (
                            <span className="task-finished-msg cancelled">
                              ⛔ Task was cancelled by emergency commander.
                            </span>
                          )}
                        </div>
                      </article>
                    )
                  })}
                </div>
              )}
            </section>
          </div>
        ) : (
          <div className="no-profile-found">
            <h2>No Volunteer Profile Found</h2>
            <p>
              Your account <strong>{user?.username}</strong> is not currently registered as a volunteer responder.
            </p>
            <div className="no-profile-actions">
              <Link to="/volunteer/register" className="btn-primary">
                Register as a Volunteer
              </Link>
              <Link to="/dashboard" className="btn-secondary">
                Go to Command Center
              </Link>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}

