import { useEffect, useState, useCallback, useMemo } from 'react'
import {
  fetchVolunteers,
  fetchVolunteerStats,
  updateVolunteerStatus,
  fetchVolunteerMatches,
  assignVolunteerTask,
  fetchAllAssignments,
  cancelVolunteerAssignment,
} from '../services/apiService.js'
import './VolunteerManagementPanel.css'

const disasterIcons = {
  Flood: '🌊',
  Fire: '🔥',
  Earthquake: '🏚️',
  Cyclone: '🌀',
}

export default function VolunteerManagementPanel({ incidents = [], activeIncidentId = null }) {
  const [activeTab, setActiveTab] = useState('pending') // 'pending' | 'directory' | 'matching' | 'assignments'
  const [stats, setStats] = useState({
    total: 0,
    pending: 0,
    approved: 0,
    available: 0,
    busy: 0,
    offline: 0,
    active_assignments: 0,
  })
  const [volunteers, setVolunteers] = useState([])
  const [assignments, setAssignments] = useState([])
  const [isLoading, setIsLoading] = useState(false)
  const [feedbackMsg, setFeedbackMsg] = useState('')
  const [errorMsg, setErrorMsg] = useState('')

  // Filter state for directory
  const [statusFilter, setStatusFilter] = useState('all')
  const [availFilter, setAvailFilter] = useState('all')
  const [searchQuery, setSearchQuery] = useState('')

  // Skill Matching & Dispatch state
  const [matchIncidentId, setMatchIncidentId] = useState(activeIncidentId || '')
  const [matches, setMatches] = useState([])
  const [isMatching, setIsMatching] = useState(false)
  const [assignModalCandidate, setAssignModalCandidate] = useState(null)
  const [taskForm, setTaskForm] = useState({
    title: '',
    description: '',
    notes: '',
  })
  const [isAssigning, setIsAssigning] = useState(false)

  // Keep selected incident in sync if parent changes activeIncidentId
  useEffect(() => {
    if (activeIncidentId) {
      setMatchIncidentId(activeIncidentId)
    }
  }, [activeIncidentId])

  const loadStats = useCallback(async () => {
    try {
      const res = await fetchVolunteerStats()
      if (res?.stats) setStats(res.stats)
    } catch {
      // Non-fatal
    }
  }, [])

  const loadVolunteers = useCallback(async () => {
    setIsLoading(true)
    setErrorMsg('')
    try {
      const [volsData, tasksData] = await Promise.all([
        fetchVolunteers(),
        fetchAllAssignments(),
      ])
      setVolunteers(volsData.volunteers || [])
      setAssignments(tasksData.assignments || [])
      await loadStats()
    } catch (err) {
      setErrorMsg(err.message || 'Failed to load volunteer coordination records.')
    } finally {
      setIsLoading(false)
    }
  }, [loadStats])

  useEffect(() => {
    loadVolunteers()
  }, [loadVolunteers])

  // Run skill matching when incident changes
  const runSkillMatching = useCallback(async (incId) => {
    if (!incId) {
      setMatches([])
      return
    }
    setIsMatching(true)
    setErrorMsg('')
    try {
      const res = await fetchVolunteerMatches(incId)
      setMatches(res.recommendations || [])
    } catch (err) {
      setErrorMsg(err.message || 'Failed to calculate volunteer skill recommendations.')
      setMatches([])
    } finally {
      setIsMatching(false)
    }
  }, [])

  useEffect(() => {
    if (activeTab === 'matching' && matchIncidentId) {
      runSkillMatching(matchIncidentId)
    }
  }, [activeTab, matchIncidentId, runSkillMatching])

  const handleStatusChange = async (volunteerId, newStatus, reason = '') => {
    setErrorMsg('')
    try {
      await updateVolunteerStatus(volunteerId, newStatus, reason)
      setFeedbackMsg(`Volunteer #${volunteerId} review status set to '${newStatus.toUpperCase()}'.`)
      setTimeout(() => setFeedbackMsg(''), 4000)
      loadVolunteers()
    } catch (err) {
      setErrorMsg(err.message || `Failed to update status for Volunteer #${volunteerId}.`)
    }
  }

  const handleOpenAssignModal = (candidate) => {
    const selectedInc = incidents.find((i) => i.id === Number(matchIncidentId))
    const disaster = selectedInc?.disaster || 'Emergency'

    let defaultTitle = `Field Support for ${disaster} Incident`
    let defaultDesc = `Provide non-hazardous auxiliary support at ${selectedInc?.location || 'field staging point'}.`

    if (disaster === 'Flood') {
      defaultTitle = 'Shoreline Evacuation & Supply Support'
      defaultDesc = 'Assist in guiding evacuees to higher ground and sorting dry relief supplies.'
    } else if (disaster === 'Fire') {
      defaultTitle = 'Perimeter Hydration & Triage Staging'
      defaultDesc = 'Support medical tent staging and distribute drinking water outside fire boundary.'
    } else if (disaster === 'Earthquake') {
      defaultTitle = 'Relief Camp Casualty Tracking'
      defaultDesc = 'Assist camp registration, bedding distribution, and non-structural first aid.'
    } else if (disaster === 'Cyclone') {
      defaultTitle = 'Roadway Debris Sorting'
      defaultDesc = 'Clear non-electrical fallen tree limbs and mark blocked road sections.'
    }

    setTaskForm({
      title: defaultTitle,
      description: defaultDesc,
      notes: 'Follow paired buddy system. Strictly obey commander safety advisories.',
    })
    setAssignModalCandidate(candidate)
  }

  const handleDispatchTask = async (e) => {
    e.preventDefault()
    if (!assignModalCandidate || !matchIncidentId) return

    setIsAssigning(true)
    setErrorMsg('')
    try {
      const payload = {
        incident_id: Number(matchIncidentId),
        volunteer_id: assignModalCandidate.volunteer_id,
        title: taskForm.title.trim(),
        description: taskForm.description.trim(),
        notes: taskForm.notes.trim(),
      }
      await assignVolunteerTask(payload)
      setFeedbackMsg(
        `Simulated task proposed to ${assignModalCandidate.display_name}.`
      )
      setAssignModalCandidate(null)
      setTimeout(() => setFeedbackMsg(''), 4000)
      loadVolunteers()
      setActiveTab('assignments')
    } catch (err) {
      setErrorMsg(err.message || 'Failed to dispatch task assignment.')
    } finally {
      setIsAssigning(false)
    }
  }

  const handleCancelTask = async (taskId) => {
    if (!window.confirm(`Are you sure you want to cancel Task #${taskId}?`)) return
    setErrorMsg('')
    try {
      await cancelVolunteerAssignment(taskId, 'Cancelled by duty commander')
      setFeedbackMsg(`Task #${taskId} has been cancelled.`)
      setTimeout(() => setFeedbackMsg(''), 4000)
      loadVolunteers()
    } catch (err) {
      setErrorMsg(err.message || `Failed to cancel Task #${taskId}.`)
    }
  }

  // Filtered lists
  const pendingVolunteers = useMemo(
    () => volunteers.filter((v) => v.status === 'pending'),
    [volunteers]
  )

  const filteredDirectory = useMemo(() => {
    return volunteers.filter((v) => {
      if (statusFilter !== 'all' && v.status !== statusFilter) return false
      if (availFilter !== 'all' && v.availability !== availFilter) return false
      if (searchQuery) {
        const q = searchQuery.toLowerCase()
        const matchesName = v.display_name.toLowerCase().includes(q)
        const matchesArea = v.service_area.toLowerCase().includes(q)
        const matchesSkills = v.skills.some((s) => s.toLowerCase().includes(q))
        if (!matchesName && !matchesArea && !matchesSkills) return false
      }
      return true
    })
  }, [volunteers, statusFilter, availFilter, searchQuery])

  const selectedIncident = useMemo(
    () => incidents.find((i) => i.id === Number(matchIncidentId)),
    [incidents, matchIncidentId]
  )

  return (
    <section className="volunteer-mgmt-panel" aria-labelledby="volunteer-mgmt-heading">
      <div className="panel-header">
        <div>
          <span className="panel-kicker">PHASE 6 COORDINATION ENGINE</span>
          <h2 id="volunteer-mgmt-heading">Volunteer & Field Responder Operations</h2>
          <p className="panel-desc">
            Vetted community responder coordination, disaster skill-matching, and simulated task dispatch.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.65rem', alignItems: 'center' }}>
          <button
            type="button"
            className="btn-tiny"
            onClick={loadVolunteers}
            disabled={isLoading}
            title="Refresh volunteer roster"
          >
            {isLoading ? 'Refreshing...' : '🔄 Refresh'}
          </button>
          <div className="simulation-badge-pill" title="Decision-support training environment">
            <span>🛡️</span> DEMO / SIMULATION DRILL
          </div>
        </div>
      </div>

      {/* KPI Stats Bar */}
      <div className="volunteer-stat-bar">
        <div className="stat-tile">
          <small>Total Corps</small>
          <strong>{stats.total}</strong>
        </div>
        <div className="stat-tile pending">
          <small>Pending Approval</small>
          <strong>{stats.pending}</strong>
        </div>
        <div className="stat-tile approved">
          <small>Approved Active</small>
          <strong>{stats.approved}</strong>
        </div>
        <div className="stat-tile available">
          <small>Available On-Duty</small>
          <strong>{stats.available}</strong>
        </div>
        <div className="stat-tile busy">
          <small>Currently Busy</small>
          <strong>{stats.busy}</strong>
        </div>
        <div className="stat-tile tasks">
          <small>Active Tasks</small>
          <strong>{stats.active_assignments}</strong>
        </div>
      </div>

      {feedbackMsg && (
        <div className="volunteer-alert success" role="status">
          <span>✓</span> {feedbackMsg}
        </div>
      )}
      {errorMsg && (
        <div className="volunteer-alert error" role="alert">
          <span>⚠️</span> {errorMsg}
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="volunteer-tabs-nav" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'pending'}
          className={`tab-btn ${activeTab === 'pending' ? 'active' : ''}`}
          onClick={() => setActiveTab('pending')}
        >
          Pending Approvals Queue
          {pendingVolunteers.length > 0 && (
            <span className="tab-count-badge">{pendingVolunteers.length}</span>
          )}
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'directory'}
          className={`tab-btn ${activeTab === 'directory' ? 'active' : ''}`}
          onClick={() => setActiveTab('directory')}
        >
          Volunteer Directory ({volunteers.length})
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'matching'}
          className={`tab-btn ${activeTab === 'matching' ? 'active' : ''}`}
          onClick={() => setActiveTab('matching')}
        >
          Incident Task Matching & Dispatch
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'assignments'}
          className={`tab-btn ${activeTab === 'assignments' ? 'active' : ''}`}
          onClick={() => setActiveTab('assignments')}
        >
          Active Assignments ({assignments.length})
        </button>
      </div>

      {/* TAB 1: PENDING APPROVALS QUEUE */}
      {activeTab === 'pending' && (
        <div className="tab-view-content" role="tabpanel">
          <div className="sub-header">
            <h3>Commander Review Queue ({pendingVolunteers.length})</h3>
            <p>
              Newly registered volunteers require commander verification before they can be matched or dispatched.
            </p>
          </div>

          {pendingVolunteers.length === 0 ? (
            <div className="empty-state-box">
              <span className="empty-icon">✅</span>
              <h4>No Pending Volunteers Awaiting Review</h4>
              <p>All registered volunteer applicants have been processed.</p>
            </div>
          ) : (
            <div className="pending-grid">
              {pendingVolunteers.map((vol) => (
                <article key={vol.id} className="pending-card">
                  <div className="pending-card-top">
                    <div>
                      <h4>{vol.display_name}</h4>
                      <p className="pending-meta">
                        📍 {vol.service_area} • 📧 {vol.email} {vol.phone && `• 📞 ${vol.phone}`}
                      </p>
                    </div>
                    <span className="badge-pending">PENDING REVIEW</span>
                  </div>

                  <div className="pending-skills-wrap">
                    <strong>Skills:</strong>
                    <div className="skills-tags">
                      {vol.skills.map((s) => (
                        <span key={s} className="skill-tag">
                          {s.replace('_', ' ').toUpperCase()}
                        </span>
                      ))}
                    </div>
                  </div>

                  {vol.certifications && (
                    <p className="pending-detail">
                      <strong>Certifications:</strong> {vol.certifications}
                    </p>
                  )}
                  {vol.notes && (
                    <p className="pending-detail">
                      <strong>Notes/Gear:</strong> {vol.notes}
                    </p>
                  )}

                  <div className="pending-actions">
                    <button
                      type="button"
                      className="btn-action approve"
                      onClick={() => handleStatusChange(vol.id, 'approved', 'Verified by commander')}
                    >
                      ✓ Approve Volunteer
                    </button>
                    <button
                      type="button"
                      className="btn-action reject"
                      onClick={() => handleStatusChange(vol.id, 'rejected', 'Does not meet criteria')}
                    >
                      ✕ Reject
                    </button>
                    <button
                      type="button"
                      className="btn-action suspend"
                      onClick={() => handleStatusChange(vol.id, 'suspended', 'Temporarily held')}
                    >
                      Hold / Suspend
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 2: VOLUNTEER DIRECTORY */}
      {activeTab === 'directory' && (
        <div className="tab-view-content" role="tabpanel">
          <div className="directory-filters-bar">
            <input
              type="text"
              placeholder="Search by name, area, or skill..."
              className="search-input"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />

            <select
              className="select-filter"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="all">All Statuses</option>
              <option value="approved">Approved</option>
              <option value="pending">Pending</option>
              <option value="suspended">Suspended</option>
              <option value="rejected">Rejected</option>
            </select>

            <select
              className="select-filter"
              value={availFilter}
              onChange={(e) => setAvailFilter(e.target.value)}
            >
              <option value="all">All Availability</option>
              <option value="available">Available</option>
              <option value="busy">Busy</option>
              <option value="offline">Offline</option>
            </select>
          </div>

          <div className="directory-table-wrap">
            <table className="directory-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Volunteer</th>
                  <th>Service Area</th>
                  <th>Status</th>
                  <th>Availability</th>
                  <th>Skills</th>
                  <th>Active Tasks</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredDirectory.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="no-data-cell">
                      No volunteers match the current search filters.
                    </td>
                  </tr>
                ) : (
                  filteredDirectory.map((v) => (
                    <tr key={v.id}>
                      <td>#{v.id}</td>
                      <td>
                        <strong>{v.display_name}</strong>
                        <div className="contact-sub">{v.email}</div>
                      </td>
                      <td>{v.service_area}</td>
                      <td>
                        <span className={`badge-status ${v.status}`}>
                          {v.status.toUpperCase()}
                        </span>
                      </td>
                      <td>
                        <span className={`badge-avail ${v.availability}`}>
                          {v.availability.toUpperCase()}
                        </span>
                      </td>
                      <td>
                        <div className="mini-skills">
                          {v.skills.map((s) => (
                            <span key={s} className="mini-pill">{s.replace('_', ' ')}</span>
                          ))}
                        </div>
                      </td>
                      <td>
                        <strong>{v.active_assignments_count || 0}</strong>
                      </td>
                      <td>
                        {v.status === 'approved' ? (
                          <button
                            type="button"
                            className="btn-tiny suspend"
                            onClick={() => handleStatusChange(v.id, 'suspended', 'Suspended by commander')}
                          >
                            Suspend
                          </button>
                        ) : (
                          <button
                            type="button"
                            className="btn-tiny approve"
                            onClick={() => handleStatusChange(v.id, 'approved', 'Re-approved by commander')}
                          >
                            Approve
                          </button>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 3: INCIDENT TASK MATCHING & DISPATCH */}
      {activeTab === 'matching' && (
        <div className="tab-view-content" role="tabpanel">
          <div className="matching-controls-bar">
            <label htmlFor="incident-select">Target Emergency Incident:</label>
            <select
              id="incident-select"
              className="incident-dropdown"
              value={matchIncidentId}
              onChange={(e) => {
                setMatchIncidentId(e.target.value)
                runSkillMatching(e.target.value)
              }}
            >
              <option value="">-- Choose Incident to Match Volunteers --</option>
              {incidents.map((inc) => (
                <option key={inc.id} value={inc.id}>
                  #{inc.id} - {disasterIcons[inc.disaster] || '⚠️'} {inc.disaster} at {inc.location} ({inc.severity})
                </option>
              ))}
            </select>
          </div>

          {selectedIncident && (
            <div className="selected-incident-context-banner">
              <span className="inc-icon">{disasterIcons[selectedIncident.disaster] || '⚠️'}</span>
              <div>
                <strong>
                  INCIDENT #{selectedIncident.id}: {selectedIncident.disaster.toUpperCase()} AT {selectedIncident.location}
                </strong>
                <p>{selectedIncident.description}</p>
                <small>Severity: {selectedIncident.severity} | Crisis Score: {selectedIncident.crisis_score}/100</small>
              </div>
            </div>
          )}

          {isMatching ? (
            <div className="matching-loading">
              <span className="spinner" /> Calculating disaster-specific proximity & skill matches...
            </div>
          ) : !matchIncidentId ? (
            <div className="empty-state-box">
              <span className="empty-icon">🎯</span>
              <h4>Select an Emergency Incident Above</h4>
              <p>The system will rank available, approved volunteers by disaster skill match and distance.</p>
            </div>
          ) : matches.length === 0 ? (
            <div className="empty-state-box">
              <span className="empty-icon">🔍</span>
              <h4>No Available Volunteers Matched for this Incident</h4>
              <p>
                Ensure there are approved volunteers with status set to &ldquo;AVAILABLE&rdquo; who do not have concurrent tasks.
              </p>
            </div>
          ) : (
            <div className="matches-list">
              <div className="matches-header">
                <h3>Recommended Volunteer Matches ({matches.length})</h3>
                <span className="safety-note">⚠️ Safety advisories are strictly enforced</span>
              </div>

              {matches.map((cand) => (
                <article key={cand.volunteer_id} className="match-card">
                  <div className="match-card-top">
                    <div>
                      <div className="match-title-row">
                        <h4>{cand.display_name}</h4>
                        <span className="match-score-badge">{cand.match_score}% MATCH</span>
                      </div>
                      <p className="match-sub">
                        📍 {cand.service_area}
                        {cand.approximate_distance_km !== null && (
                          <strong> • Approx. {cand.approximate_distance_km} km away</strong>
                        )}
                      </p>
                    </div>

                    <button
                      type="button"
                      className="btn-propose-task"
                      onClick={() => handleOpenAssignModal(cand)}
                    >
                      + Propose Simulated Task
                    </button>
                  </div>

                  <div className="match-skills-bar">
                    <strong>Matched Skills:</strong>
                    <div className="skills-tags">
                      {cand.matched_skills.map((s) => (
                        <span key={s} className="skill-tag matched">
                          ✓ {s.replace('_', ' ').toUpperCase()}
                        </span>
                      ))}
                    </div>
                  </div>

                  {cand.reasons && cand.reasons.length > 0 && (
                    <div className="match-reasons-box">
                      <strong>AI Match Factors:</strong>
                      <ul>
                        {cand.reasons.map((r, i) => (
                          <li key={i}>{r}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {cand.safety_advisories && cand.safety_advisories.length > 0 && (
                    <div className="safety-advisory-box">
                      <strong>Field Safety Protocol:</strong>
                      {cand.safety_advisories.map((adv, idx) => (
                        <p key={idx}>🚨 {adv}</p>
                      ))}
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 4: ACTIVE TASK ASSIGNMENTS */}
      {activeTab === 'assignments' && (
        <div className="tab-view-content" role="tabpanel">
          <div className="sub-header">
            <h3>Simulated Task Assignment Tracking ({assignments.length})</h3>
            <p>Live audit trail of dispatched simulation tasks and field responder updates.</p>
          </div>

          <div className="assignments-table-wrap">
            <table className="assignments-table">
              <thead>
                <tr>
                  <th>Task ID</th>
                  <th>Task Title</th>
                  <th>Disaster</th>
                  <th>Incident Site</th>
                  <th>Volunteer</th>
                  <th>Status</th>
                  <th>Dispatched By</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {assignments.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="no-data-cell">
                      No simulated task assignments created yet.
                    </td>
                  </tr>
                ) : (
                  assignments.map((task) => (
                    <tr key={task.id}>
                      <td>#{task.id}</td>
                      <td>
                        <strong>{task.title}</strong>
                        <div className="task-sub-desc">{task.description}</div>
                      </td>
                      <td>
                        <span className="disaster-pill">
                          {disasterIcons[task.disaster_type] || '⚠️'} {task.disaster_type}
                        </span>
                      </td>
                      <td>{task.incident_location || 'Emergency Site'}</td>
                      <td>
                        <strong>{task.volunteer_name || `Volunteer #${task.volunteer_id}`}</strong>
                      </td>
                      <td>
                        <span className={`task-status-pill ${task.status}`}>
                          {task.status.toUpperCase()}
                        </span>
                      </td>
                      <td>{task.assigned_by}</td>
                      <td>
                        {task.status !== 'completed' && task.status !== 'cancelled' ? (
                          <button
                            type="button"
                            className="btn-tiny cancel"
                            onClick={() => handleCancelTask(task.id)}
                          >
                            Cancel
                          </button>
                        ) : (
                          <span className="closed-label">Closed</span>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TASK DISPATCH MODAL */}
      {assignModalCandidate && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="assign-modal-card">
            <div className="modal-header">
              <h3>Propose Simulated Assignment</h3>
              <button
                type="button"
                className="modal-close-btn"
                onClick={() => setAssignModalCandidate(null)}
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleDispatchTask}>
              <div className="modal-candidate-summary">
                <p>
                  <strong>Assignee:</strong> {assignModalCandidate.display_name} (Match Score: {assignModalCandidate.match_score}%)
                </p>
                <p>
                  <strong>Target Incident:</strong> #{selectedIncident?.id} - {selectedIncident?.location} ({selectedIncident?.disaster})
                </p>
              </div>

              <div className="form-group">
                <label htmlFor="task-title">Task Title *</label>
                <input
                  id="task-title"
                  type="text"
                  required
                  value={taskForm.title}
                  onChange={(e) => setTaskForm({ ...taskForm, title: e.target.value })}
                />
              </div>

              <div className="form-group">
                <label htmlFor="task-desc">Operational Instructions *</label>
                <textarea
                  id="task-desc"
                  rows={3}
                  required
                  value={taskForm.description}
                  onChange={(e) => setTaskForm({ ...taskForm, description: e.target.value })}
                />
              </div>

              <div className="form-group">
                <label htmlFor="task-notes">Safety Constraints & Guidance</label>
                <input
                  id="task-notes"
                  type="text"
                  value={taskForm.notes}
                  onChange={(e) => setTaskForm({ ...taskForm, notes: e.target.value })}
                />
              </div>

              <div className="modal-disclaimer">
                🛡️ DEMO / SIMULATION DRILL ONLY: This assignment will be proposed to the volunteer in their portal.
                No automatic dispatch or field personnel deployment occurs.
              </div>

              <div className="modal-actions">
                <button
                  type="button"
                  className="btn-cancel"
                  onClick={() => setAssignModalCandidate(null)}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn-dispatch-confirm"
                  disabled={isAssigning}
                >
                  {isAssigning ? 'Proposing...' : 'Confirm Simulated Dispatch'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </section>
  )
}
