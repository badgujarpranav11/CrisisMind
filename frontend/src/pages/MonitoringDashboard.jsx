import { useState, useEffect, useCallback } from 'react'
import Navbar from '../components/Navbar.jsx'
import {
  fetchMonitoringHealth,
  fetchMonitoringReadiness,
  fetchMonitoringDependencies,
  fetchMonitoringMetrics,
} from '../services/apiService.js'
import './MonitoringDashboard.css'

export default function MonitoringDashboard() {
  const [healthData, setHealthData] = useState(null)
  const [readinessData, setReadinessData] = useState(null)
  const [depData, setDepData] = useState(null)
  const [metricsData, setMetricsData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [lastUpdated, setLastUpdated] = useState(null)
  const [refreshInterval, setRefreshInterval] = useState(30) // seconds, 0 = manual

  const loadAllTelemetry = useCallback(async () => {
    try {
      const [h, r, d, m] = await Promise.all([
        fetchMonitoringHealth().catch((e) => ({ error: e.message })),
        fetchMonitoringReadiness().catch((e) => ({ error: e.message })),
        fetchMonitoringDependencies().catch((e) => ({ error: e.message })),
        fetchMonitoringMetrics().catch((e) => ({ error: e.message })),
      ])

      setHealthData(h)
      setReadinessData(r)
      setDepData(d)
      setMetricsData(m)
      setLastUpdated(new Date())
      setError('')
    } catch (err) {
      setError(err.message || 'Failed to fetch monitoring telemetry.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadAllTelemetry()
    if (refreshInterval > 0) {
      const timer = setInterval(() => {
        loadAllTelemetry()
      }, refreshInterval * 1000)
      return () => clearInterval(timer)
    }
  }, [loadAllTelemetry, refreshInterval])

  const overallStatus = depData?.overall_status || (healthData?.status === 'healthy' ? 'healthy' : 'degraded')

  return (
    <div className="monitoring-container">
      <Navbar />

      <main className="monitoring-main">
        {/* Header bar */}
        <header className="monitoring-header">
          <div>
            <span className="monitoring-pill">SYSTEM OBSERVABILITY & TELEMETRY</span>
            <h1 className="monitoring-title">System Health & Telemetry</h1>
            <p className="monitoring-subtitle">
              Live component readiness, latency percentiles, database query metrics, and dependency monitoring.
            </p>
          </div>

          <div className="monitoring-controls">
            <div className="refresh-selector">
              <label htmlFor="refresh-select">Auto Refresh:</label>
              <select
                id="refresh-select"
                value={refreshInterval}
                onChange={(e) => setRefreshInterval(Number(e.target.value))}
                className="select-interval"
              >
                <option value={0}>Manual Only</option>
                <option value={10}>Every 10s</option>
                <option value={30}>Every 30s</option>
                <option value={60}>Every 60s</option>
              </select>
            </div>

            <button
              type="button"
              className="btn-probe-now"
              onClick={loadAllTelemetry}
              disabled={loading}
            >
              {loading ? 'Probing...' : 'Probe System Now'}
            </button>
          </div>
        </header>

        {/* Disclaimer Banner */}
        <div className="monitoring-disclaimer-banner">
          <span className="disclaimer-badge">DECISION SUPPORT PROTOTYPE</span>
          <span>
            Telemetry metrics reflect live local server operations and simulated decision-support pipelines. Not an official telecommunications dispatch console.
          </span>
          {lastUpdated && (
            <span className="last-sync-time">
              Last probe: {lastUpdated.toLocaleTimeString()}
            </span>
          )}
        </div>

        {error && (
          <div className="monitoring-error-box" role="alert">
            <strong>Telemetry Warning:</strong> {error}
          </div>
        )}

        {/* Overall System Health Status Card */}
        <section className={`overall-status-card status-${overallStatus}`}>
          <div className="overall-status-header">
            <div className="status-indicator-group">
              <span className={`pulse-orb orb-${overallStatus}`} aria-hidden="true" />
              <div>
                <span className="status-label-small">CURRENT OPERATIONAL STATE</span>
                <h2 className="status-headline">
                  SYSTEM {overallStatus.toUpperCase()}
                </h2>
              </div>
            </div>

            <div className="status-meta-group">
              <div className="meta-stat">
                <span className="meta-key">API Version</span>
                <span className="meta-val">{healthData?.version || '3.0.0'}</span>
              </div>
              <div className="meta-stat">
                <span className="meta-key">API Uptime</span>
                <span className="meta-val">
                  {healthData?.uptime_seconds ? `${Math.floor(healthData.uptime_seconds / 60)}m ${Math.floor(healthData.uptime_seconds % 60)}s` : 'Active'}
                </span>
              </div>
              <div className="meta-stat">
                <span className="meta-key">Database State</span>
                <span className={`meta-val ${readinessData?.ready ? 'text-green' : 'text-red'}`}>
                  {readinessData?.ready ? 'CONNECTED (SQLite)' : 'DISCONNECTED'}
                </span>
              </div>
            </div>
          </div>
        </section>

        {/* Component Health Diagnostics Grid */}
        <section className="components-section">
          <h2 className="section-title">Subsystem Health & Dependency Diagnostics</h2>

          <div className="components-grid">
            {/* Database Card */}
            <article className="component-card">
              <div className="component-card-top">
                <span className="component-icon">💾</span>
                <span className={`component-status-badge ${depData?.dependencies?.database?.status || 'healthy'}`}>
                  {(depData?.dependencies?.database?.status || 'HEALTHY').toUpperCase()}
                </span>
              </div>
              <h3 className="component-name">SQLite Primary Storage</h3>
              <p className="component-desc">
                Relational store with partial unique indexing, B-Tree incident tracking indices, and ACID rollback safety.
              </p>
              <div className="component-metrics">
                <div className="comp-metric-row">
                  <span>Ping Latency:</span>
                  <strong>{readinessData?.database?.latency_ms ?? depData?.dependencies?.database?.latency_ms ?? 0} ms</strong>
                </div>
                <div className="comp-metric-row">
                  <span>Stored Incidents:</span>
                  <strong>{depData?.dependencies?.database?.incident_count ?? '—'}</strong>
                </div>
              </div>
            </article>

            {/* Weather Service Card */}
            <article className="component-card">
              <div className="component-card-top">
                <span className="component-icon">🌦️</span>
                <span className={`component-status-badge ${depData?.dependencies?.weather_service?.status || 'healthy'}`}>
                  {(depData?.dependencies?.weather_service?.status || 'ONLINE').toUpperCase()}
                </span>
              </div>
              <h3 className="component-name">Weather Intelligence</h3>
              <p className="component-desc">
                Live Open-Meteo external data integration with TTL cache fallback and graceful offline simulation.
              </p>
              <div className="component-metrics">
                <div className="comp-metric-row">
                  <span>External Provider:</span>
                  <strong>{depData?.dependencies?.weather_service?.provider || 'Open-Meteo'}</strong>
                </div>
                <div className="comp-metric-row">
                  <span>Cached Locations:</span>
                  <strong>{depData?.dependencies?.weather_service?.cached_locations ?? 0}</strong>
                </div>
              </div>
            </article>

            {/* ML Prediction Engine Card */}
            <article className="component-card">
              <div className="component-card-top">
                <span className="component-icon">🧠</span>
                <span className={`component-status-badge ${depData?.dependencies?.ml_risk_engine?.status || 'healthy'}`}>
                  {(depData?.dependencies?.ml_risk_engine?.status || 'LOADED').toUpperCase()}
                </span>
              </div>
              <h3 className="component-name">Machine Learning Engine</h3>
              <p className="component-desc">
                Evaluated classification pipeline with holdout validation, feature-contribution explainability, and confidence scoring.
              </p>
              <div className="component-metrics">
                <div className="comp-metric-row">
                  <span>Pipeline State:</span>
                  <strong>{depData?.dependencies?.ml_risk_engine?.model_loaded ? 'Model Loaded in Memory' : 'Degraded'}</strong>
                </div>
                <div className="comp-metric-row">
                  <span>Model Architecture:</span>
                  <strong>{depData?.dependencies?.ml_risk_engine?.model_name || 'Logistic Regression'}</strong>
                </div>
              </div>
            </article>

            {/* WebSocket Hub Card */}
            <article className="component-card">
              <div className="component-card-top">
                <span className="component-icon">⚡</span>
                <span className={`component-status-badge ${depData?.dependencies?.websocket_hub?.status || 'healthy'}`}>
                  {(depData?.dependencies?.websocket_hub?.status || 'ACTIVE').toUpperCase()}
                </span>
              </div>
              <h3 className="component-name">WebSocket Broadcast Hub</h3>
              <p className="component-desc">
                Thread-safe cross-worker event broadcasting for live responder coordination and incident status updates.
              </p>
              <div className="component-metrics">
                <div className="comp-metric-row">
                  <span>Active Connections:</span>
                  <strong>{depData?.dependencies?.websocket_hub?.active_connections ?? 0}</strong>
                </div>
                <div className="comp-metric-row">
                  <span>Protocol:</span>
                  <strong>JSON Event Stream</strong>
                </div>
              </div>
            </article>
          </div>
        </section>

        {/* Operational Telemetry Section */}
        <section className="telemetry-section">
          <h2 className="section-title">HTTP Request Traffic & Latency Percentiles</h2>

          <div className="telemetry-grid">
            <div className="telemetry-card">
              <span className="telemetry-card-title">TOTAL HTTP REQUESTS</span>
              <span className="telemetry-big-number">
                {metricsData?.runtime_metrics?.total_requests ?? 0}
              </span>
              <span className="telemetry-subtext">Since backend process initiation</span>
            </div>

            <div className="telemetry-card">
              <span className="telemetry-card-title">API ERROR RATE</span>
              <span className={`telemetry-big-number ${(metricsData?.runtime_metrics?.error_rate_pct || 0) > 5 ? 'text-red' : 'text-green'}`}>
                {metricsData?.runtime_metrics?.error_rate_pct ?? '0.0'}%
              </span>
              <span className="telemetry-subtext">
                {metricsData?.runtime_metrics?.total_errors ?? 0} failed requests (HTTP 4xx/5xx)
              </span>
            </div>

            <div className="telemetry-card">
              <span className="telemetry-card-title">AVG RESPONSE TIME</span>
              <span className="telemetry-big-number">
                {metricsData?.runtime_metrics?.latency_stats_ms?.avg ?? 0} ms
              </span>
              <span className="telemetry-subtext">P50: {metricsData?.runtime_metrics?.latency_stats_ms?.p50 ?? 0} ms</span>
            </div>

            <div className="telemetry-card">
              <span className="telemetry-card-title">P95 LATENCY</span>
              <span className="telemetry-big-number">
                {metricsData?.runtime_metrics?.latency_stats_ms?.p95 ?? 0} ms
              </span>
              <span className="telemetry-subtext">Max spike: {metricsData?.runtime_metrics?.latency_stats_ms?.max ?? 0} ms</span>
            </div>
          </div>
        </section>

        {/* Incident Domain & Coordination Queue Status */}
        <section className="domain-telemetry-section">
          <h2 className="section-title">Domain Queues & Incident Lifecycle States</h2>

          <div className="domain-grid">
            <div className="domain-card">
              <h3 className="domain-card-title">Incidents by Operational Status</h3>
              {metricsData?.domain_telemetry?.incidents_by_status &&
              Object.keys(metricsData.domain_telemetry.incidents_by_status).length > 0 ? (
                <ul className="status-count-list">
                  {Object.entries(metricsData.domain_telemetry.incidents_by_status).map(([st, count]) => (
                    <li key={st} className="status-count-row">
                      <span className="status-name">{st}</span>
                      <span className="status-count-badge">{count}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="no-data-msg">No active incidents stored.</p>
              )}
            </div>

            <div className="domain-card">
              <h3 className="domain-card-title">Human Coordination Review Backlog</h3>
              {metricsData?.domain_telemetry?.reviews_by_status &&
              Object.keys(metricsData.domain_telemetry.reviews_by_status).length > 0 ? (
                <ul className="status-count-list">
                  {Object.entries(metricsData.domain_telemetry.reviews_by_status).map(([st, count]) => (
                    <li key={st} className="status-count-row">
                      <span className="status-name">{st}</span>
                      <span className="status-count-badge">{count}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="no-data-msg">No pending coordination reviews.</p>
              )}
            </div>
          </div>
        </section>
      </main>
    </div>
  )
}
