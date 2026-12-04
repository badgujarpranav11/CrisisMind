import { useState, useEffect, useCallback } from 'react'
import Navbar from '../components/Navbar.jsx'
import AdminVoiceAssistant from '../components/AdminVoiceAssistant.jsx'
import {
  fetchCoordinationReviews,
  fetchCoordinationReviewDetail,
  updateCoordinationReviewStatus,
  addCoordinationReviewComment,
  createCoordinationAssignment,
  updateCoordinationAssignmentStatus,
  fetchCoordinationTelemetry,
  fetchResources,
  fetchVolunteers,
} from '../services/apiService.js'
import { getWebSocketUrl } from '../config.js'
import './CoordinationCenter.css'

export default function CoordinationCenter() {
  // Telemetry & list state
  const [telemetry, setTelemetry] = useState(null)
  const [reviews, setReviews] = useState([])
  const [totalReviews, setTotalReviews] = useState(0)
  const [statusFilter, setStatusFilter] = useState('all')
  const [disasterFilter, setDisasterFilter] = useState('all')
  const [severityFilter, setSeverityFilter] = useState('all')
  const [page, setPage] = useState(1)
  const [loadingList, setLoadingList] = useState(true)

  // Selected review & detail state
  const [selectedReviewId, setSelectedReviewId] = useState(null)
  const [detailBundle, setDetailBundle] = useState(null)
  const [loadingDetail, setLoadingDetail] = useState(false)

  // Review status transition form state
  const [reviewComment, setReviewComment] = useState('')
  const [submittingAction, setSubmittingAction] = useState(false)
  const [actionError, setActionError] = useState('')
  const [actionSuccess, setActionSuccess] = useState('')

  // Deliberation comment state
  const [newDeliberationComment, setNewDeliberationComment] = useState('')
  const [submittingComment, setSubmittingComment] = useState(false)

  // Simulated Assignment form state
  const [resourcesList, setResourcesList] = useState([])
  const [volunteersList, setVolunteersList] = useState([])
  const [assignmentType, setAssignmentType] = useState('resource') // 'resource' or 'volunteer'
  const [selectedResourceId, setSelectedResourceId] = useState('')
  const [selectedVolunteerId, setSelectedVolunteerId] = useState('')
  const [assignmentCategory, setAssignmentCategory] = useState('General Response')
  const [assignmentNotes, setAssignmentNotes] = useState('')
  const [assignmentStatus, setAssignmentStatus] = useState('Proposed')
  const [submittingAssignment, setSubmittingAssignment] = useState(false)
  const [assignmentError, setAssignmentError] = useState('')
  const [assignmentSuccess, setAssignmentSuccess] = useState('')

  // Load telemetry
  const loadTelemetry = useCallback(async () => {
    try {
      const data = await fetchCoordinationTelemetry()
      setTelemetry(data)
    } catch {
      // Telemetry error suppressed for graceful degradation
    }
  }, [])

  // Load reviews list
  const loadReviews = useCallback(async () => {
    setLoadingList(true)
    try {
      const res = await fetchCoordinationReviews({
        status: statusFilter,
        disaster: disasterFilter,
        severity: severityFilter,
        page,
        limit: 25,
      })
      setReviews(res.items || [])
      setTotalReviews(res.total || 0)
      if (res.items && res.items.length > 0 && !selectedReviewId) {
        setSelectedReviewId(res.items[0].id)
      }
    } catch (err) {
      setActionError(err.message || 'Failed to load reviews list.')
    } finally {
      setLoadingList(false)
    }
  }, [statusFilter, disasterFilter, severityFilter, page, selectedReviewId])

  // Load detail bundle when selected review changes
  const loadDetail = useCallback(async (reviewId) => {
    if (!reviewId) return
    setLoadingDetail(true)
    setActionError('')
    setActionSuccess('')
    setAssignmentError('')
    setAssignmentSuccess('')
    try {
      const bundle = await fetchCoordinationReviewDetail(reviewId)
      setDetailBundle(bundle)
    } catch (err) {
      setActionError(err.message || 'Failed to load review details.')
    } finally {
      setLoadingDetail(false)
    }
  }, [])

  // Initial load
  useEffect(() => {
    loadTelemetry()
    loadReviews()
  }, [loadTelemetry, loadReviews])

  // Load detail when selectedReviewId changes
  useEffect(() => {
    if (selectedReviewId) {
      loadDetail(selectedReviewId)
    }
  }, [selectedReviewId, loadDetail])

  // Load inventory of resources and approved volunteers for assignment dropdowns
  useEffect(() => {
    async function loadAssignmentTargets() {
      try {
        const res = await fetchResources()
        setResourcesList(Array.isArray(res) ? res : (res?.resources || []))
      } catch {
        // ignore
      }
      try {
        const vols = await fetchVolunteers('approved')
        setVolunteersList(Array.isArray(vols) ? vols : (vols?.volunteers || []))
      } catch {
        // ignore
      }
    }
    loadAssignmentTargets()
  }, [])

  // Live WebSocket connection for instant updates
  useEffect(() => {
    const wsUrl = getWebSocketUrl('/ws/incidents')
    let socket = null

    try {
      socket = new WebSocket(wsUrl)
      socket.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          if (
            msg.type === 'COORDINATION_UPDATE' ||
            msg.type === 'INCIDENT_CREATED' ||
            msg.type === 'INCIDENT_STATUS_UPDATED'
          ) {
            loadTelemetry()
            loadReviews()
            if (selectedReviewId) {
              loadDetail(selectedReviewId)
            }
          }
        } catch {
          // ignore non-json
        }
      }
    } catch {
      // ignore ws setup error
    }

    return () => {
      if (socket) {
        socket.close()
      }
    }
  }, [loadTelemetry, loadReviews, loadDetail, selectedReviewId])

  // Review Status Transition Handler
  async function handleStatusTransition(targetStatus) {
    if (!selectedReviewId) return
    setSubmittingAction(true)
    setActionError('')
    setActionSuccess('')
    try {
      await updateCoordinationReviewStatus(selectedReviewId, targetStatus, reviewComment)
      setActionSuccess(`Review transitioned to '${targetStatus}'.`)
      setReviewComment('')
      await loadTelemetry()
      await loadReviews()
      await loadDetail(selectedReviewId)
    } catch (err) {
      setActionError(err.message || 'Status transition failed.')
    } finally {
      setSubmittingAction(false)
    }
  }

  // Deliberation Comment Handler
  async function handleAddComment(e) {
    e.preventDefault()
    if (!selectedReviewId || !newDeliberationComment.trim()) return
    setSubmittingComment(true)
    setActionError('')
    try {
      await addCoordinationReviewComment(selectedReviewId, newDeliberationComment)
      setNewDeliberationComment('')
      await loadDetail(selectedReviewId)
    } catch (err) {
      setActionError(err.message || 'Failed to submit comment.')
    } finally {
      setSubmittingComment(false)
    }
  }

  // Create Simulated Assignment Handler
  async function handleCreateAssignment(e) {
    e.preventDefault()
    if (!detailBundle?.review) return
    setSubmittingAssignment(true)
    setAssignmentError('')
    setAssignmentSuccess('')

    const payload = {
      incidentId: detailBundle.review.incident_id,
      reviewId: detailBundle.review.id,
      resourceId: assignmentType === 'resource' ? selectedResourceId : null,
      volunteerId: assignmentType === 'volunteer' ? selectedVolunteerId : null,
      category: assignmentCategory,
      status: assignmentStatus,
      notes: assignmentNotes,
    }

    try {
      await createCoordinationAssignment(payload)
      setAssignmentSuccess('Simulated assignment successfully created and logged.')
      setSelectedResourceId('')
      setSelectedVolunteerId('')
      setAssignmentNotes('')
      await loadTelemetry()
      await loadDetail(selectedReviewId)
    } catch (err) {
      setAssignmentError(err.message || 'Failed to create assignment.')
    } finally {
      setSubmittingAssignment(false)
    }
  }

  // Update Assignment Status Handler
  async function handleUpdateAssignmentStatus(assignmentId, newStatus) {
    try {
      await updateCoordinationAssignmentStatus(assignmentId, newStatus)
      await loadTelemetry()
      await loadDetail(selectedReviewId)
    } catch (err) {
      setAssignmentError(err.message || 'Failed to update assignment status.')
    }
  }

  const review = detailBundle?.review
  const incident = detailBundle?.incident
  const comments = detailBundle?.comments || []
  const assignments = detailBundle?.assignments || []
  const activityLogs = detailBundle?.activity_logs || []

  const isApproved = review?.status === 'Approved'

  return (
    <div className="coordination-page-shell">
      <Navbar />

      <main className="coordination-main-container">
        {/* Header & Prominent Educational Disclaimer */}
        <header className="coordination-header">
          <div className="coordination-title-area">
            <div className="badge-phase">PHASE 5</div>
            <h1>Human-Reviewed Emergency Coordination Center</h1>
            <p className="coordination-subtitle">
              Strict Human-in-the-Loop decision governance for emergency reports, recommendations, and simulated resource staging.
            </p>
          </div>

          <div className="coordination-disclaimer-banner">
            <span className="disclaimer-icon" aria-hidden="true">⚠️</span>
            <div className="disclaimer-text">
              <strong>EDUCATIONAL DECISION-SUPPORT PROTOTYPE — ZERO REAL DISPATCH:</strong>
              <span>
                All resource allocations and responder dispatches generated by CrisisMind are strictly <em>SIMULATED</em>.
                AI recommendations require explicit human commander authorization and never trigger automated actions.
              </span>
            </div>
          </div>
        </header>

        {/* Telemetry Operational Metric Pills */}
        {telemetry && (
          <section className="coordination-telemetry-strip" aria-label="Coordination Telemetry">
            <div className="telemetry-pill">
              <span className="telemetry-label">Pending Review</span>
              <span className="telemetry-value pill-pending">{telemetry.reviews?.pending_review ?? 0}</span>
            </div>
            <div className="telemetry-pill">
              <span className="telemetry-label">Under Review</span>
              <span className="telemetry-value pill-under">{telemetry.reviews?.under_review ?? 0}</span>
            </div>
            <div className="telemetry-pill">
              <span className="telemetry-label">Approved</span>
              <span className="telemetry-value pill-approved">{telemetry.reviews?.approved ?? 0}</span>
            </div>
            <div className="telemetry-pill">
              <span className="telemetry-label">Needs Info</span>
              <span className="telemetry-value pill-needs-info">{telemetry.reviews?.needs_more_info ?? 0}</span>
            </div>
            <div className="telemetry-pill">
              <span className="telemetry-label">Rejected</span>
              <span className="telemetry-value pill-rejected">{telemetry.reviews?.rejected ?? 0}</span>
            </div>
            <div className="telemetry-pill">
              <span className="telemetry-label">Active Simulated Tasks</span>
              <span className="telemetry-value pill-simulated">{telemetry.assignments?.active_simulated ?? 0}</span>
            </div>
            <div className="telemetry-pill">
              <span className="telemetry-label">Inventory Available</span>
              <span className="telemetry-value pill-resources">{telemetry.resources?.available ?? 0} / {telemetry.resources?.total ?? 0}</span>
            </div>
          </section>
        )}

        {/* Main 2-Column Split Layout */}
        <div className="coordination-content-grid">
          {/* Left Column: Triage Review Queue */}
          <section className="coordination-queue-panel">
            <div className="queue-panel-header">
              <div className="queue-title-row">
                <h2>Review Queue ({totalReviews})</h2>
                <button
                  type="button"
                  className="btn-refresh-queue"
                  onClick={() => {
                    loadTelemetry()
                    loadReviews()
                  }}
                  title="Refresh Queue"
                >
                  🔄
                </button>
              </div>

              {/* Filters */}
              <div className="queue-filters-row">
                <select
                  value={statusFilter}
                  onChange={(e) => {
                    setStatusFilter(e.target.value)
                    setPage(1)
                  }}
                  className="queue-filter-select"
                >
                  <option value="all">All Statuses</option>
                  <option value="Pending Review">Pending Review</option>
                  <option value="Under Review">Under Review</option>
                  <option value="Approved">Approved</option>
                  <option value="Rejected">Rejected</option>
                  <option value="Needs More Information">Needs Info</option>
                </select>

                <select
                  value={severityFilter}
                  onChange={(e) => {
                    setSeverityFilter(e.target.value)
                    setPage(1)
                  }}
                  className="queue-filter-select"
                >
                  <option value="all">All Severities</option>
                  <option value="Critical">Critical</option>
                  <option value="High">High</option>
                  <option value="Moderate">Moderate</option>
                  <option value="Low">Low</option>
                </select>

                <select
                  value={disasterFilter}
                  onChange={(e) => {
                    setDisasterFilter(e.target.value)
                    setPage(1)
                  }}
                  className="queue-filter-select"
                >
                  <option value="all">All Disasters</option>
                  <option value="Flood">Flood</option>
                  <option value="Earthquake">Earthquake</option>
                  <option value="Fire">Fire</option>
                  <option value="Cyclone">Cyclone</option>
                  <option value="Landslide">Landslide</option>
                </select>
              </div>
            </div>

            {/* Incident Reviews List */}
            <div className="queue-list-container">
              {loadingList ? (
                <div className="queue-loading-state">
                  <span className="spinner" /> Loading incident reviews...
                </div>
              ) : reviews.length === 0 ? (
                <div className="queue-empty-state">No incident reviews match current filters.</div>
              ) : (
                reviews.map((item) => {
                  const isSelected = item.id === selectedReviewId
                  return (
                    <article
                      key={item.id}
                      className={`queue-card ${isSelected ? 'selected' : ''}`}
                      onClick={() => setSelectedReviewId(item.id)}
                    >
                      <div className="queue-card-top">
                        <span className="queue-card-id">#{item.incident_id}</span>
                        <span className={`status-badge badge-${item.status.toLowerCase().replace(/\s+/g, '-')}`}>
                          {item.status}
                        </span>
                      </div>

                      <div className="queue-card-location">{item.incident_location}</div>

                      <div className="queue-card-meta">
                        <span className="tag-disaster">{item.disaster}</span>
                        <span className={`tag-severity sev-${item.severity.toLowerCase()}`}>{item.severity}</span>
                        <span className="tag-score">Score: {item.crisis_score}</span>
                      </div>

                      {item.ai_recommendations && (
                        <p className="queue-card-snippet">
                          <strong>AI:</strong> {item.ai_recommendations}
                        </p>
                      )}

                      <div className="queue-card-date">
                        {item.created_at ? new Date(item.created_at).toLocaleString() : ''}
                      </div>
                    </article>
                  )
                })
              )}
            </div>
          </section>

          {/* Right Column: Detailed Review Dossier */}
          <section className="coordination-dossier-panel">
            {loadingDetail ? (
              <div className="dossier-loading-state">
                <span className="spinner" /> Loading review dossier #{selectedReviewId}...
              </div>
            ) : !review ? (
              <div className="dossier-placeholder">
                Select an incident review from the queue to inspect details and authorize actions.
              </div>
            ) : (
              <div className="dossier-scroll-content">
                {/* Dossier Top Banner */}
                <div className="dossier-header-card">
                  <div className="dossier-header-top">
                    <div>
                      <span className="dossier-badge">INCIDENT DOSSIER #{review.incident_id}</span>
                      <h3>{review.incident_location}</h3>
                    </div>
                    <span className={`status-badge-large badge-${review.status.toLowerCase().replace(/\s+/g, '-')}`}>
                      {review.status}
                    </span>
                  </div>

                  <div className="dossier-tags-row">
                    <span className="dossier-tag"><strong>Disaster:</strong> {review.disaster}</span>
                    <span className={`dossier-tag sev-${review.severity.toLowerCase()}`}>
                      <strong>Severity:</strong> {review.severity}
                    </span>
                    <span className="dossier-tag"><strong>Crisis Score:</strong> {review.crisis_score} / 100</span>
                    {review.reviewer_id && (
                      <span className="dossier-tag">
                        <strong>Reviewed By:</strong> {review.reviewer_id} ({review.reviewer_role})
                      </span>
                    )}
                  </div>

                  {incident?.description && (
                    <div className="dossier-desc-box">
                      <strong>Reported Description:</strong>
                      <p>{incident.description}</p>
                    </div>
                  )}

                  {incident?.latitude && incident?.longitude && (
                    <div className="dossier-coords">
                      <span>📍 Coordinates: {incident.latitude.toFixed(4)}, {incident.longitude.toFixed(4)}</span>
                    </div>
                  )}
                </div>

                {/* AI Recommendation Box */}
                <div className="dossier-ai-card">
                  <div className="ai-card-header">
                    <span className="ai-icon" aria-hidden="true">🤖</span>
                    <h4>AI Analysis & System Recommendation</h4>
                    <span className="ai-disclaimer-pill">Simulated AI Proposal</span>
                  </div>
                  <p className="ai-rec-text">{review.ai_recommendations || 'No specific AI recommendations recorded.'}</p>
                  {incident?.explanation && Array.isArray(incident.explanation) && incident.explanation.length > 0 && (
                    <div className="ai-factors-box">
                      <strong>Key Contributing Factors:</strong>
                      <ul>
                        {incident.explanation.map((fact, idx) => (
                          <li key={idx}>{fact}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>

                {/* Human Review Decision Panel */}
                <div className="dossier-action-card">
                  <h4>Human Reviewer Decision & Triage</h4>
                  <p className="action-hint">
                    Select an operational decision. Approved status is mandatory before any simulated assignment can be created.
                  </p>

                  <div className="action-buttons-grid">
                    <button
                      type="button"
                      className="btn-action btn-under-review"
                      disabled={submittingAction || review.status === 'Under Review'}
                      onClick={() => handleStatusTransition('Under Review')}
                    >
                      Mark Under Review
                    </button>
                    <button
                      type="button"
                      className="btn-action btn-approve"
                      disabled={submittingAction || review.status === 'Approved'}
                      onClick={() => handleStatusTransition('Approved')}
                    >
                      ✓ Approve Recommendation
                    </button>
                    <button
                      type="button"
                      className="btn-action btn-reject"
                      disabled={submittingAction || review.status === 'Rejected'}
                      onClick={() => handleStatusTransition('Rejected')}
                    >
                      ✕ Reject Recommendation
                    </button>
                    <button
                      type="button"
                      className="btn-action btn-needs-info"
                      disabled={submittingAction || review.status === 'Needs More Information'}
                      onClick={() => handleStatusTransition('Needs More Information')}
                    >
                      ? Needs More Information
                    </button>
                  </div>

                  <div className="action-comment-input">
                    <label htmlFor="review-justification">Reviewer Justification / Comments:</label>
                    <textarea
                      id="review-justification"
                      rows={2}
                      value={reviewComment}
                      onChange={(e) => setReviewComment(e.target.value)}
                      placeholder="Add justification (required when reopening approved or rejected reviews)..."
                    />
                  </div>

                  {actionError && <div className="feedback-banner error-banner">{actionError}</div>}
                  {actionSuccess && <div className="feedback-banner success-banner">{actionSuccess}</div>}
                </div>

                {/* Deliberation Thread */}
                <div className="dossier-comments-card">
                  <h4>Deliberation Thread ({comments.length})</h4>
                  <div className="comments-list">
                    {comments.length === 0 ? (
                      <p className="no-comments">No deliberation comments yet.</p>
                    ) : (
                      comments.map((c) => (
                        <div key={c.id} className="comment-bubble">
                          <div className="comment-header">
                            <span className="comment-author">{c.author}</span>
                            <span className="comment-role-tag">{c.author_role}</span>
                            <span className="comment-time">{new Date(c.created_at).toLocaleTimeString()}</span>
                          </div>
                          <p className="comment-body">{c.comment}</p>
                        </div>
                      ))
                    )}
                  </div>

                  <form className="comment-composer-form" onSubmit={handleAddComment}>
                    <input
                      type="text"
                      value={newDeliberationComment}
                      onChange={(e) => setNewDeliberationComment(e.target.value)}
                      placeholder="Add an operational coordination note..."
                      disabled={submittingComment}
                    />
                    <button type="submit" disabled={submittingComment || !newDeliberationComment.trim()}>
                      {submittingComment ? 'Posting...' : 'Post Note'}
                    </button>
                  </form>
                </div>

                {/* Simulated Resource & Volunteer Assignment Panel */}
                <div className="dossier-assignments-card">
                  <div className="assignments-card-header">
                    <h4>Simulated Emergency Assignments</h4>
                    <span className="simulation-notice-tag">IS_SIMULATION = TRUE</span>
                  </div>

                  {!isApproved ? (
                    <div className="assignment-lock-banner">
                      <span className="lock-icon" aria-hidden="true">🔒</span>
                      <span>
                        Simulated assignments are locked. Current review status is <strong>{review.status}</strong>.
                        Incident review must be <strong>Approved</strong> by a human responder before assigning resources.
                      </span>
                    </div>
                  ) : (
                    <>
                      {/* Assignment Creation Form */}
                      <form className="assignment-form" onSubmit={handleCreateAssignment}>
                        <h5>Create Simulated Resource / Volunteer Assignment</h5>

                        <div className="assignment-type-toggle">
                          <label>
                            <input
                              type="radio"
                              name="assignType"
                              value="resource"
                              checked={assignmentType === 'resource'}
                              onChange={() => setAssignmentType('resource')}
                            />
                            Emergency Resource (Apparatus / Boat / Drone)
                          </label>
                          <label>
                            <input
                              type="radio"
                              name="assignType"
                              value="volunteer"
                              checked={assignmentType === 'volunteer'}
                              onChange={() => setAssignmentType('volunteer')}
                            />
                            Vetted Citizen Volunteer
                          </label>
                        </div>

                        <div className="form-row-grid">
                          {assignmentType === 'resource' ? (
                            <div className="form-field">
                              <label htmlFor="select-resource">Available Resource:</label>
                              <select
                                id="select-resource"
                                value={selectedResourceId}
                                onChange={(e) => setSelectedResourceId(e.target.value)}
                                required
                              >
                                <option value="">-- Select Resource --</option>
                                {resourcesList.map((r) => (
                                  <option key={r.id} value={r.id}>
                                    {r.id} - {r.name} ({r.type}) [{r.status}]
                                  </option>
                                ))}
                              </select>
                            </div>
                          ) : (
                            <div className="form-field">
                              <label htmlFor="select-volunteer">Approved Volunteer:</label>
                              <select
                                id="select-volunteer"
                                value={selectedVolunteerId}
                                onChange={(e) => setSelectedVolunteerId(e.target.value)}
                                required
                              >
                                <option value="">-- Select Approved Volunteer --</option>
                                {volunteersList.map((v) => (
                                  <option key={v.id} value={v.id}>
                                    #{v.id} - {v.display_name || v.name} ({v.skills ? v.skills.join(', ') : 'Responder'})
                                  </option>
                                ))}
                              </select>
                            </div>
                          )}

                          <div className="form-field">
                            <label htmlFor="assign-category">Assignment Category:</label>
                            <select
                              id="assign-category"
                              value={assignmentCategory}
                              onChange={(e) => setAssignmentCategory(e.target.value)}
                            >
                              <option value="General Response">General Response</option>
                              <option value="Flood Rescue">Flood Rescue</option>
                              <option value="Medical Evacuation">Medical Evacuation</option>
                              <option value="Supply Logistics">Supply Logistics</option>
                              <option value="Perimeter Security">Perimeter Security</option>
                              <option value="Damage Assessment">Damage Assessment</option>
                            </select>
                          </div>

                          <div className="form-field">
                            <label htmlFor="assign-status">Initial Status:</label>
                            <select
                              id="assign-status"
                              value={assignmentStatus}
                              onChange={(e) => setAssignmentStatus(e.target.value)}
                            >
                              <option value="Proposed">Proposed</option>
                              <option value="Assigned">Assigned</option>
                            </select>
                          </div>
                        </div>

                        <div className="form-field-full">
                          <label htmlFor="assign-notes">Simulation Notes / Staging Plan:</label>
                          <input
                            id="assign-notes"
                            type="text"
                            value={assignmentNotes}
                            onChange={(e) => setAssignmentNotes(e.target.value)}
                            placeholder="e.g. Staging at primary shelter depot..."
                          />
                        </div>

                        {assignmentError && <div className="feedback-banner error-banner">{assignmentError}</div>}
                        {assignmentSuccess && <div className="feedback-banner success-banner">{assignmentSuccess}</div>}

                        <button
                          type="submit"
                          className="btn-create-assignment"
                          disabled={
                            submittingAssignment ||
                            (assignmentType === 'resource' && !selectedResourceId) ||
                            (assignmentType === 'volunteer' && !selectedVolunteerId)
                          }
                        >
                          {submittingAssignment ? 'Registering...' : '+ Stage Simulated Assignment'}
                        </button>
                      </form>

                      {/* Active Assignments Table */}
                      <div className="assignments-table-container">
                        <h5>Staged Simulated Assignments for Incident #{review.incident_id}</h5>
                        {assignments.length === 0 ? (
                          <p className="no-assignments">No simulated assignments staged yet.</p>
                        ) : (
                          <table className="assignments-table">
                            <thead>
                              <tr>
                                <th>ID</th>
                                <th>Target</th>
                                <th>Category</th>
                                <th>Status</th>
                                <th>Assigned By</th>
                                <th>Actions</th>
                              </tr>
                            </thead>
                            <tbody>
                              {assignments.map((asg) => (
                                <tr key={asg.id}>
                                  <td>#{asg.id}</td>
                                  <td>
                                    <strong>{asg.resource_id ? `Resource ${asg.resource_id}` : `Volunteer #${asg.volunteer_id}`}</strong>
                                  </td>
                                  <td>{asg.category}</td>
                                  <td>
                                    <span className={`status-badge badge-${asg.status.toLowerCase().replace(/\s+/g, '-')}`}>
                                      {asg.status}
                                    </span>
                                  </td>
                                  <td>{asg.assigned_by}</td>
                                  <td>
                                    <div className="table-actions">
                                      {asg.status === 'Proposed' && (
                                        <button
                                          type="button"
                                          className="btn-tbl-action"
                                          onClick={() => handleUpdateAssignmentStatus(asg.id, 'Assigned')}
                                        >
                                          Assign
                                        </button>
                                      )}
                                      {(asg.status === 'Assigned' || asg.status === 'Approved') && (
                                        <button
                                          type="button"
                                          className="btn-tbl-action"
                                          onClick={() => handleUpdateAssignmentStatus(asg.id, 'In Progress')}
                                        >
                                          Start
                                        </button>
                                      )}
                                      {asg.status === 'In Progress' && (
                                        <button
                                          type="button"
                                          className="btn-tbl-action btn-complete"
                                          onClick={() => handleUpdateAssignmentStatus(asg.id, 'Completed')}
                                        >
                                          Complete
                                        </button>
                                      )}
                                      {asg.status !== 'Completed' && asg.status !== 'Cancelled' && (
                                        <button
                                          type="button"
                                          className="btn-tbl-action btn-cancel"
                                          onClick={() => handleUpdateAssignmentStatus(asg.id, 'Cancelled')}
                                        >
                                          Cancel
                                        </button>
                                      )}
                                    </div>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        )}
                      </div>
                    </>
                  )}
                </div>

                {/* Immutable Coordination Activity History */}
                <div className="dossier-audit-card">
                  <h4>Immutable Coordination Audit Trail ({activityLogs.length})</h4>
                  <div className="audit-timeline">
                    {activityLogs.length === 0 ? (
                      <p className="no-audit">No audit events recorded.</p>
                    ) : (
                      activityLogs.map((log) => (
                        <div key={log.id} className="timeline-item">
                          <div className="timeline-marker" />
                          <div className="timeline-content">
                            <div className="timeline-header">
                              <span className="timeline-action">{log.action}</span>
                              <span className="timeline-actor">
                                by <strong>{log.actor}</strong> ({log.actor_role})
                              </span>
                              <span className="timeline-date">
                                {new Date(log.created_at).toLocaleString()}
                              </span>
                            </div>
                            {log.previous_status && log.new_status && (
                              <div className="timeline-transition">
                                <span className="status-old">{log.previous_status}</span> &rarr;{' '}
                                <span className="status-new">{log.new_status}</span>
                              </div>
                            )}
                            {log.comment && <p className="timeline-comment">{log.comment}</p>}
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            )}
          </section>
        </div>
      </main>

      {/* Multilingual Read-Only Admin Voice Assistant */}
      <AdminVoiceAssistant />
    </div>
  )
}
