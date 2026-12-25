import { useState, useEffect } from 'react'
import Navbar from '../components/Navbar.jsx'
import LabErrorBanner from '../components/LabErrorBanner.jsx'
import {
  fetchAnalyticsSummary,
  fetchAnalyticsScenarios,
  fetchAnalyticsZones,
  fetchAnalyticsResources,
  compareAnalyticsScenarios,
  downloadAnalyticsCsv,
} from '../services/apiService.js'
import './AnalyticsDashboard.css'

const FICTIONAL_ZONES = [
  { id: '', name: 'All City Zones (8)' },
  { id: 'ZONE_RIV_01', name: 'Riverfront Lowlands (510m)' },
  { id: 'ZONE_OLD_02', name: 'Old City Core (530m)' },
  { id: 'ZONE_BRG_03', name: 'Bund Garden Confluence (512m)' },
  { id: 'ZONE_TECH_04', name: 'Tech Park Basin (525m)' },
  { id: 'ZONE_SUB_05', name: 'Suburban Ridge (580m)' },
  { id: 'ZONE_IND_06', name: 'Industrial East (518m)' },
  { id: 'ZONE_CNL_07', name: 'Canal Junction (522m)' },
  { id: 'ZONE_HILL_08', name: 'Foothill Slopes (620m)' },
]

export default function AnalyticsDashboard() {
  const [activeTab, setActiveTab] = useState('overview') // 'overview' | 'risk' | 'resources' | 'comparison'
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // Filter States
  const [savedScenarios, setSavedScenarios] = useState([])
  const [selectedScenarioId, setSelectedScenarioId] = useState('')
  const [selectedZoneId, setSelectedZoneId] = useState('')

  // Comparison States
  const [compareId1, setCompareId1] = useState('')
  const [compareId2, setCompareId2] = useState('')
  const [compareResult, setCompareResult] = useState(null)
  const [comparing, setComparing] = useState(false)

  // Data States
  const [summaryData, setSummaryData] = useState(null)
  const [zoneData, setZoneData] = useState(null)
  const [resourceData, setResourceData] = useState(null)

  // Initial Load: Scenarios and Summary
  useEffect(() => {
    loadDashboardData()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // When selected scenario or zone filter changes, refresh zone and resource telemetry
  useEffect(() => {
    if (!loading) {
      refreshFilteredData()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedScenarioId, selectedZoneId])

  async function loadDashboardData() {
    setLoading(true)
    setError('')
    try {
      // 1. Fetch saved scenarios list
      const scenariosRes = await fetchAnalyticsScenarios().catch(() => ({ scenarios: [] }))
      const scenarios = scenariosRes.scenarios || []
      setSavedScenarios(scenarios)

      const activeId = scenarios.length > 0 ? String(scenarios[0].id) : ''
      if (activeId && !selectedScenarioId) {
        setSelectedScenarioId(activeId)
      }
      if (scenarios.length >= 2) {
        setCompareId1(String(scenarios[0].id))
        setCompareId2(String(scenarios[1].id))
      }

      // 2. Fetch summary, zones, resources in parallel
      const sid = activeId ? Number(activeId) : null
      const [sumRes, zRes, rRes] = await Promise.all([
        fetchAnalyticsSummary(sid),
        fetchAnalyticsZones(sid, null),
        fetchAnalyticsResources(sid, null),
      ])

      setSummaryData(sumRes)
      setZoneData(zRes)
      setResourceData(rRes)
    } catch (err) {
      setError(err.message || 'Failed to initialize Smart Analytics Dashboard.')
    } finally {
      setLoading(false)
    }
  }

  async function refreshFilteredData() {
    try {
      const sid = selectedScenarioId ? Number(selectedScenarioId) : null
      const zid = selectedZoneId || null

      const [sumRes, zRes, rRes] = await Promise.all([
        fetchAnalyticsSummary(sid),
        fetchAnalyticsZones(sid, zid),
        fetchAnalyticsResources(sid, zid),
      ])

      setSummaryData(sumRes)
      setZoneData(zRes)
      setResourceData(rRes)
    } catch (err) {
      setError(err.message || 'Failed to apply analytics filters.')
    }
  }

  async function handleRunComparison() {
    if (!compareId1 || !compareId2) return
    if (compareId1 === compareId2) {
      setError('Please select two distinct scenarios to compare.')
      return
    }

    setComparing(true)
    setError('')
    try {
      const res = await compareAnalyticsScenarios(Number(compareId1), Number(compareId2))
      setCompareResult(res)
    } catch (err) {
      setError(err.message || 'Failed to compare scenarios.')
    } finally {
      setComparing(false)
    }
  }

  const handleExportCsv = async () => {
    setError('')
    try {
      await downloadAnalyticsCsv(
        selectedScenarioId ? Number(selectedScenarioId) : null,
        selectedZoneId || null
      )
    } catch (err) {
      setError(err.message || 'Failed to export CSV analytics report.')
    }
  }

  const simulated = summaryData?.simulated_metrics
  const dbCounts = summaryData?.database_counts
  const realIncidents = summaryData?.real_incidents
  const hasScenarios = savedScenarios.length > 0

  return (
    <div className="analytics-page">
      <Navbar />

      <main className="analytics-container">
        {/* Educational Disclaimer Banner */}
        <section className="analytics-disclaimer-banner" role="region" aria-label="Transparency Disclaimer">
          <div className="disclaimer-badge">SMART CRISIS ANALYTICS 2.0</div>
          <p className="disclaimer-text">
            <strong>GENUINE TELEMETRY & DETERMINISTIC SIMULATION ONLY.</strong> No artificial historical records. Metrics represent live SQLite records and deterministic Digital Twin simulations for decision auditability.
          </p>
        </section>

        {/* Header & Controls Toolbar */}
        <header className="analytics-header">
          <div className="header-titles">
            <span className="subtitle-tag">CRISISMIND 3.0 • MULTI-DISASTER INTELLIGENCE</span>
            <h1 className="main-title">Smart Analytics Dashboard</h1>
            <p className="description">
              Audit disaster risk distributions, emergency resource coverage, stockpile utilization, and scenario differentials across verified database records.
            </p>
          </div>

          <div className="header-actions">
            <button
              type="button"
              className="btn-export-csv"
              onClick={handleExportCsv}
              title="Download real CSV analytics export"
            >
              <span aria-hidden="true">📥</span> Export CSV Report
            </button>
          </div>
        </header>

        {/* Global Filter Bar */}
        <div className="analytics-filter-bar">
          <div className="filter-item">
            <label htmlFor="select-scenario">Active Scenario:</label>
            <select
              id="select-scenario"
              className="analytics-select"
              value={selectedScenarioId}
              onChange={(e) => setSelectedScenarioId(e.target.value)}
              disabled={!hasScenarios}
            >
              {hasScenarios ? (
                savedScenarios.map((s) => (
                  <option key={s.id} value={String(s.id)}>
                    #{s.id} — {s.name} ({new Date(s.created_at).toLocaleDateString()})
                  </option>
                ))
              ) : (
                <option value="">0 Saved Scenarios Available</option>
              )}
            </select>
          </div>

          <div className="filter-item">
            <label htmlFor="select-zone">Zone Scope:</label>
            <select
              id="select-zone"
              className="analytics-select"
              value={selectedZoneId}
              onChange={(e) => setSelectedZoneId(e.target.value)}
            >
              {FICTIONAL_ZONES.map((z) => (
                <option key={z.id} value={z.id}>
                  {z.name}
                </option>
              ))}
            </select>
          </div>

          {simulated?.parameters && (
            <div className="scenario-parameters-pill">
              <span className="param-item">🌧️ {simulated.parameters.rainfall_mm_per_hour} mm/h</span>
              <span className="param-item">🌊 {simulated.parameters.water_level_meters} m</span>
              <span className="param-item">🚰 {simulated.parameters.drainage_efficiency_pct}% Drain</span>
              <span className="param-item">🔄 {simulated.parameters.diffusion_iterations} Hops</span>
            </div>
          )}
        </div>

        <LabErrorBanner
          error={error}
          className="analytics-error-banner"
          msgClassName="error-text"
          onDismiss={() => setError('')}
          dismissClassName="btn-dismiss"
        />

        {/* Database Inventory Counter Strip */}
        <div className="db-inventory-strip">
          <div className="inv-badge">
            <span className="inv-label">Stored Incidents:</span>
            <strong className="inv-val">{dbCounts?.incidents ?? '—'}</strong>
          </div>
          <div className="inv-badge">
            <span className="inv-label">Saved Scenarios:</span>
            <strong className="inv-val">{dbCounts?.digital_twin_scenarios ?? 0}</strong>
          </div>
          <div className="inv-badge">
            <span className="inv-label">Response Assets:</span>
            <strong className="inv-val">{dbCounts?.resources ?? '—'}</strong>
          </div>
          <div className="inv-badge">
            <span className="inv-label">Registered Volunteers:</span>
            <strong className="inv-val">{dbCounts?.volunteers ?? '—'}</strong>
          </div>
          <div className="inv-badge">
            <span className="inv-label">Incident Clusters:</span>
            <strong className="inv-val">{dbCounts?.clusters ?? 0}</strong>
          </div>
        </div>

        {/* Tab Switcher */}
        <div className="analytics-tabs" role="tablist">
          <button
            type="button"
            className={`tab-btn ${activeTab === 'overview' ? 'active' : ''}`}
            onClick={() => setActiveTab('overview')}
          >
            📊 Executive Overview
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === 'risk' ? 'active' : ''}`}
            onClick={() => setActiveTab('risk')}
          >
            🌊 Disaster Risk Analytics
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === 'resources' ? 'active' : ''}`}
            onClick={() => setActiveTab('resources')}
          >
            🚒 Resource Optimization
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === 'comparison' ? 'active' : ''}`}
            onClick={() => setActiveTab('comparison')}
          >
            ⚖️ Scenario Differential
          </button>
        </div>

        {loading ? (
          <div className="analytics-loading-box">
            <div className="spinner" aria-hidden="true" />
            <p>Loading analytical telemetry from SQLite database...</p>
          </div>
        ) : (
          <>
            {/* TAB 1: EXECUTIVE OVERVIEW */}
            {activeTab === 'overview' && (
              <div className="tab-pane">
                {/* KPI Cards Grid */}
                <div className="kpi-cards-grid">
                  <div className="kpi-card">
                    <span className="kpi-label">Saved Scenarios</span>
                    <strong className="kpi-number">{dbCounts?.digital_twin_scenarios ?? 0}</strong>
                    <span className="kpi-sub">
                      {hasScenarios ? 'Active simulation loaded' : '0 saved in SQLite'}
                    </span>
                  </div>

                  <div className="kpi-card">
                    <span className="kpi-label">Average Simulated Risk</span>
                    <strong className="kpi-number">
                      {simulated?.average_simulated_risk !== null && simulated?.average_simulated_risk !== undefined
                        ? `${simulated.average_simulated_risk}/100`
                        : 'Unavailable'}
                    </strong>
                    <span className="kpi-sub">
                      {simulated ? 'Across 8 city sectors' : 'Save a scenario to calculate'}
                    </span>
                  </div>

                  <div className="kpi-card">
                    <span className="kpi-label">Peak Risk Sector</span>
                    <strong className="kpi-number highlight-red">
                      {simulated?.highest_risk_zone
                        ? `${simulated.highest_risk_zone.simulated_risk}/100`
                        : 'Unavailable'}
                    </strong>
                    <span className="kpi-sub">
                      {simulated?.highest_risk_zone
                        ? `${simulated.highest_risk_zone.name} (${simulated.highest_risk_zone.severity})`
                        : 'No active scenario'}
                    </span>
                  </div>

                  <div className="kpi-card">
                    <span className="kpi-label">AI Demand Coverage</span>
                    <strong className="kpi-number highlight-green">
                      {simulated?.optimized_coverage_pct !== null && simulated?.optimized_coverage_pct !== undefined
                        ? `${simulated.optimized_coverage_pct}%`
                        : 'Unavailable'}
                    </strong>
                    <span className="kpi-sub">
                      {simulated?.baseline_coverage_pct !== null && simulated?.baseline_coverage_pct !== undefined
                        ? `Baseline: ${simulated.baseline_coverage_pct}% (+${simulated.coverage_improvement_pct}%)`
                        : 'No active scenario'}
                    </span>
                  </div>

                  <div className="kpi-card">
                    <span className="kpi-label">Unmet Unit Demand</span>
                    <strong className="kpi-number highlight-orange">
                      {simulated?.unmet_simulated_demand_count !== null && simulated?.unmet_simulated_demand_count !== undefined
                        ? simulated.unmet_simulated_demand_count
                        : 'Unavailable'}
                    </strong>
                    <span className="kpi-sub">
                      {simulated ? 'Stockpile deficit across units' : 'No active scenario'}
                    </span>
                  </div>
                </div>

                {/* Stored Incidents & Infrastructure Grid */}
                <div className="overview-split-grid">
                  <div className="analytics-card">
                    <h3 className="card-title">Stored Database Incident Telemetry</h3>
                    {realIncidents?.has_records ? (
                      <div className="stored-incidents-content">
                        <div className="incidents-stat-row">
                          <span className="stat-label">Total Verified Reports:</span>
                          <strong>{realIncidents.total_incidents}</strong>
                        </div>
                        <div className="incidents-stat-row">
                          <span className="stat-label">Mean Triage Crisis Score:</span>
                          <strong>{realIncidents.average_crisis_score} / 100</strong>
                        </div>

                        <h4 className="sub-title">Severity Classification:</h4>
                        <div className="badge-row">
                          {Object.entries(realIncidents.severity_distribution || {}).map(([sev, count]) => (
                            <span key={sev} className={`sev-pill sev-${sev.toLowerCase()}`}>
                              {sev}: <strong>{count}</strong>
                            </span>
                          ))}
                        </div>

                        <h4 className="sub-title">Disaster Type Distribution:</h4>
                        <div className="badge-row">
                          {Object.entries(realIncidents.disaster_distribution || {}).map(([dis, count]) => (
                            <span key={dis} className="disaster-pill">
                              {dis}: <strong>{count}</strong>
                            </span>
                          ))}
                        </div>
                      </div>
                    ) : (
                      <div className="empty-card-msg">Zero incident records found in SQLite incidents table.</div>
                    )}
                  </div>

                  <div className="analytics-card">
                    <h3 className="card-title">Digital Twin Infrastructure Status</h3>
                    {simulated ? (
                      <div className="infra-summary-list">
                        <div className="infra-metric-row">
                          <span className="im-label">Affected City Zones (&ge;60 Risk):</span>
                          <strong>{simulated.affected_zones_count} of 8</strong>
                        </div>
                        <div className="infra-metric-row">
                          <span className="im-label">Disrupted Road Corridors:</span>
                          <strong className={simulated.disrupted_roads_count > 0 ? 'text-red' : 'text-green'}>
                            {simulated.disrupted_roads_count} corridors cut
                          </strong>
                        </div>
                        <div className="infra-metric-row">
                          <span className="im-label">Compromised Hospitals:</span>
                          <strong className={simulated.compromised_hospitals_count > 0 ? 'text-red' : 'text-green'}>
                            {simulated.compromised_hospitals_count} facilities affected
                          </strong>
                        </div>
                        <div className="infra-metric-row">
                          <span className="im-label">Available Relief Shelters:</span>
                          <strong className="text-green">
                            {simulated.available_shelters_count} ({simulated.available_shelter_capacity} beds)
                          </strong>
                        </div>
                      </div>
                    ) : (
                      <div className="empty-card-msg">
                        No saved Digital Twin scenario selected. Save a scenario in Digital Twin Lab to view infrastructure impacts.
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* TAB 2: DISASTER RISK ANALYTICS */}
            {activeTab === 'risk' && (
              <div className="tab-pane">
                {zoneData?.has_data ? (
                  <div className="risk-analytics-stack">
                    {/* Severity Summary Bar */}
                    <div className="analytics-card">
                      <div className="card-header-flex">
                        <h3 className="card-title">Zone Severity Distribution</h3>
                        <span className="meta-tag">Total Sectors: {zoneData.total_zones_analyzed}</span>
                      </div>
                      <div className="severity-distribution-strip">
                        <div className="sev-count-box sev-low">
                          <span className="sev-title">Low (&lt;30)</span>
                          <span className="sev-number">{zoneData.severity_distribution.Low}</span>
                        </div>
                        <div className="sev-count-box sev-moderate">
                          <span className="sev-title">Moderate (30-59)</span>
                          <span className="sev-number">{zoneData.severity_distribution.Moderate}</span>
                        </div>
                        <div className="sev-count-box sev-high">
                          <span className="sev-title">High (60-79)</span>
                          <span className="sev-number">{zoneData.severity_distribution.High}</span>
                        </div>
                        <div className="sev-count-box sev-critical">
                          <span className="sev-title">Critical (&ge;80)</span>
                          <span className="sev-number">{zoneData.severity_distribution.Critical}</span>
                        </div>
                      </div>
                    </div>

                    {/* Zone-by-Zone Risk Bar Chart */}
                    <div className="analytics-card">
                      <h3 className="card-title">Sector-by-Sector Simulated Risk Scores</h3>
                      <div className="zone-bars-container">
                        {zoneData.zones.map((z) => (
                          <div key={z.id} className="zone-bar-item">
                            <div className="zb-header">
                              <span className="zb-name">
                                <strong>{z.name}</strong> ({z.id})
                              </span>
                              <div className="zb-meta">
                                <span>Elevation: {z.elevation_m}m</span>
                                <span>Pop: {z.population_density?.toLocaleString()}</span>
                                <span className={`severity-tag sev-${z.severity.toLowerCase()}`}>
                                  {z.simulated_risk}/100 • {z.severity}
                                </span>
                              </div>
                            </div>
                            <div className="bar-track">
                              <div
                                className={`bar-fill sev-fill-${z.severity.toLowerCase()}`}
                                style={{ width: `${Math.min(100, Math.max(5, z.simulated_risk))}%` }}
                              />
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="empty-analytics-card">
                    <h3>No Zone Risk Simulation Available</h3>
                    <p>{zoneData?.message || 'Save a scenario in the Digital Twin Lab to view sector-level risk distribution.'}</p>
                  </div>
                )}
              </div>
            )}

            {/* TAB 3: RESOURCE OPTIMIZATION ANALYTICS */}
            {activeTab === 'resources' && (
              <div className="tab-pane">
                {resourceData?.has_data ? (
                  <div className="resource-analytics-stack">
                    {/* Strategy Comparison Summary Banner */}
                    <div className="strategy-hero-card">
                      <div className="strategy-col">
                        <span className="strat-tag">Baseline Dispatch</span>
                        <strong className="strat-num">{resourceData.baseline_summary.demand_coverage_pct}%</strong>
                        <span className="strat-sub">Simulated Detour: {resourceData.baseline_summary.total_simulated_travel_km} km</span>
                      </div>
                      <div className="strategy-delta-badge">
                        <span>AI Optimization Gain:</span>
                        <strong>+{resourceData.comparison.coverage_improvement_pct}% Coverage</strong>
                        <small>{resourceData.comparison.travel_km_saved} km transit saved</small>
                      </div>
                      <div className="strategy-col">
                        <span className="strat-tag highlight-green">AI-Optimized Dispatch</span>
                        <strong className="strat-num text-green">{resourceData.optimized_summary.demand_coverage_pct}%</strong>
                        <span className="strat-sub">Simulated Transit: {resourceData.optimized_summary.total_simulated_travel_km} km</span>
                      </div>
                    </div>

                    {/* Category Resource Metrics Table */}
                    <div className="analytics-card">
                      <h3 className="card-title">Category Demand vs. Allocation & Utilization</h3>
                      <div className="table-wrapper">
                        <table className="analytics-table">
                          <thead>
                            <tr>
                              <th>Resource Category</th>
                              <th>Stockpile</th>
                              <th>Simulated Demand</th>
                              <th>Baseline Alloc</th>
                              <th>Optimized Alloc</th>
                              <th>Unmet Demand</th>
                              <th>Stockpile Utilization</th>
                            </tr>
                          </thead>
                          <tbody>
                            {resourceData.categories.map((cat) => (
                              <tr key={cat.category}>
                                <td>
                                  <strong>{cat.category.replace('_', ' ').toUpperCase()}</strong>
                                </td>
                                <td>{cat.stockpile_capacity.toLocaleString()}</td>
                                <td>{cat.total_demanded.toLocaleString()}</td>
                                <td>{cat.allocated_baseline.toLocaleString()}</td>
                                <td className="text-green font-bold">{cat.allocated_optimized.toLocaleString()}</td>
                                <td className={cat.unmet_demand > 0 ? 'text-red font-bold' : 'text-green'}>
                                  {cat.unmet_demand.toLocaleString()}
                                </td>
                                <td>
                                  <div className="util-cell">
                                    <div className="mini-track">
                                      <div className="mini-fill" style={{ width: `${Math.min(100, cat.utilization_pct)}%` }} />
                                    </div>
                                    <span className="util-text">{cat.utilization_pct}%</span>
                                  </div>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>

                    {/* Stored Dispatch Staging Hubs */}
                    <div className="analytics-card">
                      <h3 className="card-title">Active Staging Hubs & Base Coordinates</h3>
                      <div className="hubs-grid">
                        {resourceData.hubs?.map((hub) => (
                          <div key={hub.id} className="hub-card">
                            <span className="hub-id">{hub.id}</span>
                            <strong className="hub-name">{hub.name}</strong>
                            <span className="hub-zone">Zone: {hub.zone_id}</span>
                            <span className="hub-assets">Assets: {hub.primary_assets?.join(', ')}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="empty-analytics-card">
                    <h3>No Scenario Resource Telemetry Available</h3>
                    <p>{resourceData?.message || 'Save a scenario in the Digital Twin Lab to analyze dispatch allocation.'}</p>
                    {resourceData?.stored_resources_inventory && (
                      <div className="stored-inventory-box">
                        <h4>Stored Physical Inventory in Database ({resourceData.stored_resources_inventory.total_units} units):</h4>
                        <div className="badge-row">
                          {Object.entries(resourceData.stored_resources_inventory.types || {}).map(([type, cnt]) => (
                            <span key={type} className="disaster-pill">{type}: {cnt}</span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* TAB 4: SCENARIO COMPARISON */}
            {activeTab === 'comparison' && (
              <div className="tab-pane">
                <div className="analytics-card">
                  <h3 className="card-title">Scenario Side-by-Side Differential</h3>
                  <p className="card-desc">
                    Compare two saved SQLite simulation runs to inspect shifts in risk scores, exposed populations, road disruptions, and resource demand coverage.
                  </p>

                  {savedScenarios.length >= 2 ? (
                    <div className="compare-picker-strip">
                      <div className="picker-col">
                        <label htmlFor="comp-1">Baseline Scenario (A):</label>
                        <select
                          id="comp-1"
                          className="analytics-select"
                          value={compareId1}
                          onChange={(e) => setCompareId1(e.target.value)}
                        >
                          {savedScenarios.map((s) => (
                            <option key={`a-${s.id}`} value={String(s.id)}>
                              #{s.id} — {s.name}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="picker-col">
                        <label htmlFor="comp-2">Comparison Scenario (B):</label>
                        <select
                          id="comp-2"
                          className="analytics-select"
                          value={compareId2}
                          onChange={(e) => setCompareId2(e.target.value)}
                        >
                          {savedScenarios.map((s) => (
                            <option key={`b-${s.id}`} value={String(s.id)}>
                              #{s.id} — {s.name}
                            </option>
                          ))}
                        </select>
                      </div>

                      <button
                        type="button"
                        className="btn-run-compare"
                        disabled={comparing || !compareId1 || !compareId2 || compareId1 === compareId2}
                        onClick={handleRunComparison}
                      >
                        {comparing ? 'Computing Diff...' : 'Compare Scenarios'}
                      </button>
                    </div>
                  ) : (
                    <div className="empty-card-msg">
                      At least 2 saved scenarios are required to perform comparative analysis. Currently {savedScenarios.length} scenario(s) saved in SQLite.
                    </div>
                  )}
                </div>

                {compareResult && (
                  <div className="compare-results-stack">
                    {/* High-level Differential Summary */}
                    <div className="deltas-summary-grid">
                      <div className="delta-card">
                        <span className="dc-label">Rainfall Delta</span>
                        <strong className="dc-num">
                          {compareResult.deltas.rainfall_delta_mmh > 0 ? '+' : ''}
                          {compareResult.deltas.rainfall_delta_mmh} mm/h
                        </strong>
                      </div>
                      <div className="delta-card">
                        <span className="dc-label">Water Surge Delta</span>
                        <strong className="dc-num">
                          {compareResult.deltas.water_level_delta_m > 0 ? '+' : ''}
                          {compareResult.deltas.water_level_delta_m} m
                        </strong>
                      </div>
                      <div className="delta-card">
                        <span className="dc-label">Exposed Population Delta</span>
                        <strong className={`dc-num ${compareResult.deltas.delta_exposed_population > 0 ? 'text-red' : 'text-green'}`}>
                          {compareResult.deltas.delta_exposed_population > 0 ? '+' : ''}
                          {compareResult.deltas.delta_exposed_population.toLocaleString()}
                        </strong>
                      </div>
                      <div className="delta-card">
                        <span className="dc-label">Disrupted Roads Shift</span>
                        <strong className={`dc-num ${compareResult.deltas.delta_disrupted_roads > 0 ? 'text-red' : 'text-green'}`}>
                          {compareResult.deltas.delta_disrupted_roads > 0 ? '+' : ''}
                          {compareResult.deltas.delta_disrupted_roads}
                        </strong>
                      </div>
                      <div className="delta-card">
                        <span className="dc-label">Demand Coverage Delta</span>
                        <strong className="dc-num text-green">
                          {compareResult.deltas.delta_demand_coverage_pct > 0 ? '+' : ''}
                          {compareResult.deltas.delta_demand_coverage_pct}%
                        </strong>
                      </div>
                    </div>

                    {/* Zone-by-Zone Differential Table */}
                    <div className="analytics-card">
                      <h3 className="card-title">Zone-by-Zone Comparative Risk Shift</h3>
                      <div className="table-wrapper">
                        <table className="analytics-table">
                          <thead>
                            <tr>
                              <th>Zone Sector</th>
                              <th>Scenario A Risk</th>
                              <th>Scenario B Risk</th>
                              <th>Risk Shift (B - A)</th>
                              <th>Scenario A Severity</th>
                              <th>Scenario B Severity</th>
                            </tr>
                          </thead>
                          <tbody>
                            {compareResult.zone_comparisons.map((z) => (
                              <tr key={z.zone_id}>
                                <td>
                                  <strong>{z.zone_name}</strong> ({z.zone_id})
                                </td>
                                <td>{z.scenario_1_risk.toFixed(1)}</td>
                                <td>{z.scenario_2_risk.toFixed(1)}</td>
                                <td className={z.delta_risk > 0 ? 'text-red font-bold' : 'text-green font-bold'}>
                                  {z.delta_risk > 0 ? '+' : ''}{z.delta_risk.toFixed(1)}
                                </td>
                                <td>
                                  <span className={`severity-tag sev-${z.scenario_1_severity.toLowerCase()}`}>
                                    {z.scenario_1_severity}
                                  </span>
                                </td>
                                <td>
                                  <span className={`severity-tag sev-${z.scenario_2_severity.toLowerCase()}`}>
                                    {z.scenario_2_severity}
                                  </span>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </main>
    </div>
  )
}
