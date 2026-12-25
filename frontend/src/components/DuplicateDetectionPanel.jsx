import { useState } from 'react'
import { confirmClusterMember, unlinkClusterMember } from '../services/apiService.js'
import './DuplicateDetectionPanel.css'

export default function DuplicateDetectionPanel({
  clusters = [],
  onSelectIncident,
  onRefreshClusters,
}) {
  const [statusFilter, setStatusFilter] = useState('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [expandedClusterId, setExpandedClusterId] = useState(null)
  const [actionInProgress, setActionInProgress] = useState(false)
  const [feedbackMessage, setFeedbackMessage] = useState('')

  const filteredClusters = clusters.filter((cluster) => {
    if (statusFilter !== 'all' && String(cluster.status || '').toLowerCase() !== statusFilter.toLowerCase()) {
      return false
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase()
      const title = String(cluster.title || '').toLowerCase()
      const code = String(cluster.cluster_code || '').toLowerCase()
      return title.includes(q) || code.includes(q)
    }
    return true
  })

  const totalReportsCount = clusters.reduce((acc, c) => acc + (c.report_count || (c.incidents ? c.incidents.length : 1)), 0)
  const multiReportClusters = clusters.filter((c) => (c.report_count || 0) > 1 || (c.incidents && c.incidents.length > 1)).length

  async function handleConfirm(clusterId, incidentId) {
    setActionInProgress(true)
    setFeedbackMessage('')
    try {
      await confirmClusterMember(clusterId, incidentId, 'Confirmed via Command Center Panel')
      setFeedbackMessage(`Incident #${incidentId} confirmed as duplicate in Cluster #${clusterId}.`)
      onRefreshClusters?.()
    } catch (err) {
      setFeedbackMessage(err.message || 'Failed to confirm duplicate.')
    } finally {
      setActionInProgress(false)
    }
  }

  async function handleUnlink(clusterId, incidentId) {
    setActionInProgress(true)
    setFeedbackMessage('')
    try {
      await unlinkClusterMember(clusterId, incidentId, 'Unlinked by responder review')
      setFeedbackMessage(`Incident #${incidentId} unlinked from cluster back to standalone queue.`)
      onRefreshClusters?.()
    } catch (err) {
      setFeedbackMessage(err.message || 'Failed to unlink incident.')
    } finally {
      setActionInProgress(false)
    }
  }

  return (
    <section className="duplicate-panel-card" aria-labelledby="clustering-heading">
      <div className="duplicate-panel-header">
        <div>
          <p className="eyebrow">SPATIOTEMPORAL DEDUPLICATION ENGINE</p>
          <h2 id="clustering-heading">Incident Clusters & Duplicate Review</h2>
          <p>
            Multiple reports within 500m & 30 minutes are automatically correlated to prevent dispatcher overload while preserving full citizen report history.
          </p>
        </div>

        <div className="cluster-metrics-summary">
          <div className="metric-pill">
            <small>Active Clusters</small>
            <strong>{clusters.length}</strong>
          </div>
          <div className="metric-pill">
            <small>Total Reports</small>
            <strong>{totalReportsCount}</strong>
          </div>
          <div className="metric-pill">
            <small>Grouped Events</small>
            <strong>{multiReportClusters}</strong>
          </div>
        </div>
      </div>

      {feedbackMessage && (
        <div style={{ background: 'rgba(56, 189, 248, 0.1)', border: '1px solid #38bdf8', padding: '0.5rem 0.9rem', borderRadius: '6px', marginBottom: '1rem', color: '#e0f2fe', fontSize: '0.85rem' }}>
          {feedbackMessage}
        </div>
      )}

      <div className="clusters-controls">
        <div className="cluster-filter-group">
          <label htmlFor="cluster-status-select">Cluster Status:</label>
          <select
            id="cluster-status-select"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="all">All Clusters</option>
            <option value="open">Open (Active)</option>
            <option value="monitoring">Monitoring</option>
            <option value="resolved">Resolved</option>
          </select>
        </div>

        <input
          type="text"
          className="cluster-search-input"
          placeholder="Filter by location or code (e.g. CL-A98B)..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
      </div>

      {filteredClusters.length === 0 ? (
        <p className="clusters-empty">No incident clusters found matching your filter criteria.</p>
      ) : (
        <div className="clusters-list">
          {filteredClusters.map((cluster) => {
            const isExpanded = expandedClusterId === cluster.id
            const members = cluster.incidents || []
            const suggestedCount = members.filter((m) => m.cluster_status === 'suggested').length
            const confirmedCount = members.filter((m) => m.cluster_status === 'confirmed').length

            return (
              <article className="cluster-card" key={cluster.id}>
                <div
                  className="cluster-card-top"
                  onClick={() => setExpandedClusterId(isExpanded ? null : cluster.id)}
                >
                  <div className="cluster-identifiers">
                    <div className="cluster-badge-row">
                      <span className="cluster-code-pill">{cluster.cluster_code}</span>
                      <span className="cluster-count-badge">
                        {cluster.report_count || members.length} {members.length === 1 ? 'Report' : 'Reports Grouped'}
                      </span>
                      {suggestedCount > 0 && (
                        <span style={{ fontSize: '0.72rem', background: 'rgba(234, 179, 8, 0.2)', color: '#facc15', border: '1px solid rgba(234,179,8,0.4)', padding: '0.15rem 0.45rem', borderRadius: '4px' }}>
                          ⚠️ {suggestedCount} Needs Human Review
                        </span>
                      )}
                    </div>
                    <h3>{cluster.title}</h3>
                    <small style={{ color: '#94a3b8' }}>
                      Disaster: {cluster.disaster} · Primary Target: {confirmedCount} Confirmed, {suggestedCount} Suggested
                    </small>
                  </div>

                  <div className="cluster-card-score">
                    <span className={`severity-badge ${String(cluster.severity || 'moderate').toLowerCase()}`}>
                      {cluster.severity} Priority
                    </span>
                    <strong style={{ fontSize: '1.1rem', color: '#f8fafc' }}>
                      {cluster.crisis_score}<small style={{ fontSize: '0.75rem', color: '#94a3b8' }}>/100</small>
                    </strong>
                    <span style={{ fontSize: '0.75rem', color: '#38bdf8' }}>
                      {isExpanded ? '▲ Hide Reports' : '▼ Inspect Reports'}
                    </span>
                  </div>
                </div>

                {isExpanded && (
                  <div className="cluster-members-section">
                    <h4>Member Citizen Reports ({members.length})</h4>
                    <div className="member-reports-list">
                      {members.map((member) => (
                        <div className="member-report-item" key={member.id}>
                          <div className="member-report-top">
                            <div>
                              <span className="member-id-pill">Report #{member.id}</span>
                              <strong style={{ marginLeft: '0.5rem', color: '#f8fafc', fontSize: '0.88rem' }}>
                                {member.location}
                              </strong>
                            </div>
                            <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                              <span className={`severity-chip ${String(member.severity || '').toLowerCase()}`}>
                                {member.severity} ({member.crisis_score}/100)
                              </span>
                              <span className={`member-status-pill ${member.cluster_status || 'suggested'}`}>
                                {member.cluster_status === 'confirmed' ? '✓ Confirmed Match' : 'Suggested Duplicate'}
                              </span>
                            </div>
                          </div>

                          <p className="member-desc">{member.description}</p>

                          <div className="member-actions">
                            <span className="member-confidence-label">
                              Match Confidence: {Math.round(member.cluster_match_confidence || 85)}%
                            </span>

                            <div className="member-btn-group">
                              {member.cluster_status === 'suggested' && (
                                <button
                                  type="button"
                                  className="btn-cluster-action confirm"
                                  disabled={actionInProgress}
                                  onClick={() => handleConfirm(cluster.id, member.id)}
                                >
                                  ✓ Confirm Match
                                </button>
                              )}
                              <button
                                type="button"
                                className="btn-cluster-action unlink"
                                disabled={actionInProgress}
                                onClick={() => handleUnlink(cluster.id, member.id)}
                              >
                                ✕ Unlink Report
                              </button>
                              <button
                                type="button"
                                className="btn-cluster-action inspect"
                                onClick={() => onSelectIncident?.(member.id)}
                              >
                                ⌖ Focus on Radar
                              </button>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}

