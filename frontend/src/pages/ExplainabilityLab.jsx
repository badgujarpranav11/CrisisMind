import { useState, useEffect } from 'react'
import Navbar from '../components/Navbar.jsx'
import { analyzeExplainability, fetchExplainabilitySummary } from '../services/apiService.js'
import './ExplainabilityLab.css'

const SAMPLE_INCIDENTS = [
  {
    name: '🌊 Flash Flood Basement Inundation',
    description: 'Flash flood water rising in residential basement. 12 people trapped on upper floors including 3 elderly citizens. Main access road completely submerged.',
    location: 'Deccan Riverside, Sector 1',
    disaster: 'Flood',
  },
  {
    name: '🔥 Chemical Factory Inferno',
    description: 'Industrial blaze spreading rapidly toward fuel storage. Thick toxic smoke inhalation hazard. 18 workers unaccounted for, exit staircase blocked by fire.',
    location: 'Industrial East Park, Sector 6',
    disaster: 'Fire',
  },
  {
    name: '🏚️ Earthquake Structural Collapse',
    description: 'Multi-story apartment building partially collapsed after heavy tremors. Victims trapped under concrete rubble, gas line leak detected, roads blocked by debris.',
    location: 'Old City Core, Sector 2',
    disaster: 'Earthquake',
  },
  {
    name: '🌀 Cyclone Flying Debris & Storm Surge',
    description: 'Extreme gale force winds uprooted massive banyan trees blocking arterial roads. Power lines down, roofs blown away, 6 families stranded near canal breach.',
    location: 'Canal Junction, Sector 7',
    disaster: 'Cyclone',
  },
]

const FICTIONAL_ZONES = [
  { id: 'ZONE_RIV_01', name: 'Riverfront Lowlands (510m)' },
  { id: 'ZONE_OLD_02', name: 'Old City Core (530m)' },
  { id: 'ZONE_BRG_03', name: 'Bund Garden Confluence (512m)' },
  { id: 'ZONE_TECH_04', name: 'Tech Park Basin (525m)' },
  { id: 'ZONE_SUB_05', name: 'Suburban Ridge (580m)' },
  { id: 'ZONE_IND_06', name: 'Industrial East (518m)' },
  { id: 'ZONE_CNL_07', name: 'Canal Junction (522m)' },
  { id: 'ZONE_HILL_08', name: 'Foothill Slopes (620m)' },
]

export default function ExplainabilityLab() {
  const [activeTab, setActiveTab] = useState('incident') // 'incident' | 'prediction' | 'resources' | 'what_if'
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [summaryMeta, setSummaryMeta] = useState(null)

  // Incident Tab State
  const [incidentDesc, setIncidentDesc] = useState(SAMPLE_INCIDENTS[0].description)
  const [incidentLocation, setIncidentLocation] = useState(SAMPLE_INCIDENTS[0].location)
  const [incidentDisaster, setIncidentDisaster] = useState(SAMPLE_INCIDENTS[0].disaster)
  const [incidentResult, setIncidentResult] = useState(null)

  // Prediction Tab State
  const [selectedPredZone, setSelectedPredZone] = useState('ZONE_RIV_01')
  const [predRainfall, setPredRainfall] = useState(85)
  const [predDrainage, setPredDrainage] = useState(40)
  const [predWaterLevel, setPredWaterLevel] = useState(2.5)
  const [predDiffusion, setPredDiffusion] = useState(2)
  const [predResult, setPredResult] = useState(null)

  // Resources Tab State
  const [selectedResZone, setSelectedResZone] = useState('ZONE_RIV_01')
  const [resRainfall, setResRainfall] = useState(85)
  const [resWaterLevel, setResWaterLevel] = useState(2.6)
  const [resDrainage, setResDrainage] = useState(45)
  const [resResult, setResResult] = useState(null)

  // What-If Tab State
  const [baseRainfall, setBaseRainfall] = useState(40)
  const [modRainfall, setModRainfall] = useState(95)
  const [baseDrainage, setBaseDrainage] = useState(75)
  const [modDrainage, setModDrainage] = useState(35)
  const [baseWaterLevel, setBaseWaterLevel] = useState(1.2)
  const [modWaterLevel, setModWaterLevel] = useState(2.8)
  const [whatIfResult, setWhatIfResult] = useState(null)

  useEffect(() => {
    fetchExplainabilitySummary()
      .then((data) => setSummaryMeta(data))
      .catch(() => {})
  }, [])

  // Auto-run initial analysis for the active tab
  useEffect(() => {
    if (activeTab === 'incident' && !incidentResult) {
      runIncidentExplanation()
    } else if (activeTab === 'prediction' && !predResult) {
      runPredictionExplanation()
    } else if (activeTab === 'resources' && !resResult) {
      runResourceExplanation()
    } else if (activeTab === 'what_if' && !whatIfResult) {
      runWhatIfExplanation()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTab])

  async function runIncidentExplanation() {
    setLoading(true)
    setError('')
    try {
      const res = await analyzeExplainability({
        target: 'incident',
        incident: {
          description: incidentDesc,
          location: incidentLocation,
          disaster_hint: incidentDisaster,
        },
      })
      setIncidentResult(res)
    } catch (err) {
      setError(err.message || 'Failed to explain incident triage.')
    } finally {
      setLoading(false)
    }
  }

  async function runPredictionExplanation() {
    setLoading(true)
    setError('')
    try {
      const res = await analyzeExplainability({
        target: 'prediction',
        prediction: {
          zone_id: selectedPredZone,
          rainfall_mmh: Number(predRainfall),
          drainage_efficiency_pct: Number(predDrainage),
          water_level_m: Number(predWaterLevel),
          diffusion_iterations: Number(predDiffusion),
        },
      })
      setPredResult(res)
    } catch (err) {
      setError(err.message || 'Failed to explain disaster prediction.')
    } finally {
      setLoading(false)
    }
  }

  async function runResourceExplanation() {
    setLoading(true)
    setError('')
    try {
      const res = await analyzeExplainability({
        target: 'resources',
        resources: {
          zone_id: selectedResZone,
          rainfall_mm_per_hour: Number(resRainfall),
          water_level_meters: Number(resWaterLevel),
          drainage_efficiency_pct: Number(resDrainage),
          diffusion_iterations: 3,
        },
      })
      setResResult(res)
    } catch (err) {
      setError(err.message || 'Failed to explain resource allocation.')
    } finally {
      setLoading(false)
    }
  }

  async function runWhatIfExplanation() {
    setLoading(true)
    setError('')
    try {
      const res = await analyzeExplainability({
        target: 'what_if',
        what_if: {
          baseline_rainfall: Number(baseRainfall),
          modified_rainfall: Number(modRainfall),
          baseline_drainage: Number(baseDrainage),
          modified_drainage: Number(modDrainage),
          baseline_water_level: Number(baseWaterLevel),
          modified_water_level: Number(modWaterLevel),
        },
      })
      setWhatIfResult(res)
    } catch (err) {
      setError(err.message || 'Failed to analyze what-if comparison.')
    } finally {
      setLoading(false)
    }
  }

  function handleSelectIncidentPreset(preset) {
    setIncidentDesc(preset.description)
    setIncidentLocation(preset.location)
    setIncidentDisaster(preset.disaster)
  }

  return (
    <div className="explainability-page">
      <Navbar />

      <main className="xai-container">
        {/* Educational Disclaimer Banner */}
        <section className="xai-disclaimer-banner" role="region" aria-label="Educational Disclaimer">
          <div className="disclaimer-badge">EXPLAINABLE AI PROTOTYPE {summaryMeta?.version ? `v${summaryMeta.version}` : ''}</div>
          <p className="disclaimer-text">
            <strong>DETERMINISTIC RULE ATTRIBUTION — NOT BLACK-BOX MACHINE LEARNING.</strong> All factor breakdowns, weights, and priority scores are computed via documented heuristic formulas and geometric constraints for transparency and decision auditability.
          </p>
        </section>

        {/* Header */}
        <header className="xai-header">
          <div className="header-titles">
            <span className="subtitle-tag">CRISISMIND 2.0 • DECISION INSIGHTS & AUDITABILITY</span>
            <h1 className="main-title">Explainable AI (XAI) Studio</h1>
            <p className="description">
              Inspect transparent factor attributions behind incident priority scores, runoff flood predictions, emergency dispatch constraints, and counterfactual What-If weather shifts.
            </p>
          </div>

          {/* Tab Navigation */}
          <div className="xai-tab-buttons" role="tablist">
            <button
              type="button"
              className={`btn-xai-tab ${activeTab === 'incident' ? 'active-tab' : ''}`}
              onClick={() => setActiveTab('incident')}
            >
              🔍 Incident Triage
            </button>
            <button
              type="button"
              className={`btn-xai-tab ${activeTab === 'prediction' ? 'active-tab' : ''}`}
              onClick={() => setActiveTab('prediction')}
            >
              🌊 Flood Risk Factors
            </button>
            <button
              type="button"
              className={`btn-xai-tab ${activeTab === 'resources' ? 'active-tab' : ''}`}
              onClick={() => setActiveTab('resources')}
            >
              🚒 Dispatch Justification
            </button>
            <button
              type="button"
              className={`btn-xai-tab ${activeTab === 'what_if' ? 'active-tab' : ''}`}
              onClick={() => setActiveTab('what_if')}
            >
              ⚖️ What-If Sensitivity
            </button>
          </div>
        </header>

        {error && (
          <div className="xai-error-alert" role="alert">
            <span className="error-icon" aria-hidden="true">⚠️</span>
            <span className="error-msg">{error}</span>
            <button type="button" className="btn-error-dismiss" onClick={() => setError('')}>Dismiss</button>
          </div>
        )}

        {/* TAB 1: INCIDENT TRIAGE EXPLANATION */}
        {activeTab === 'incident' && (
          <div className="xai-tab-content">
            <div className="xai-split-grid">
              {/* Left Controls & Preset Input */}
              <aside className="xai-controls-card">
                <h2 className="xai-card-title">Incident Scenario Input</h2>

                <div className="preset-strip">
                  <span className="preset-label">Load Incident Presets:</span>
                  <div className="preset-chips">
                    {SAMPLE_INCIDENTS.map((preset) => (
                      <button
                        key={preset.name}
                        type="button"
                        className="btn-preset-chip"
                        onClick={() => handleSelectIncidentPreset(preset)}
                      >
                        {preset.name}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="xai-form-group">
                  <label htmlFor="inc-desc">Emergency Report Description</label>
                  <textarea
                    id="inc-desc"
                    className="xai-textarea"
                    rows={4}
                    value={incidentDesc}
                    onChange={(e) => setIncidentDesc(e.target.value)}
                  />
                </div>

                <div className="xai-form-row">
                  <div className="xai-form-group">
                    <label htmlFor="inc-loc">Location</label>
                    <input
                      id="inc-loc"
                      type="text"
                      className="xai-input"
                      value={incidentLocation}
                      onChange={(e) => setIncidentLocation(e.target.value)}
                    />
                  </div>
                  <div className="xai-form-group">
                    <label htmlFor="inc-dis">Disaster Category</label>
                    <select
                      id="inc-dis"
                      className="xai-select"
                      value={incidentDisaster}
                      onChange={(e) => setIncidentDisaster(e.target.value)}
                    >
                      <option value="Auto-Detect">Auto-Detect</option>
                      <option value="Flood">Flood</option>
                      <option value="Fire">Fire</option>
                      <option value="Earthquake">Earthquake</option>
                      <option value="Cyclone">Cyclone</option>
                    </select>
                  </div>
                </div>

                <button
                  type="button"
                  className="btn-run-xai"
                  disabled={loading || !incidentDesc.trim()}
                  onClick={runIncidentExplanation}
                >
                  {loading ? 'Decomposing Score Factors...' : 'Explain Incident Score'}
                </button>
              </aside>

              {/* Right Results & Visualizations */}
              <section className="xai-results-panel">
                {incidentResult ? (
                  <div className="xai-results-stack">
                    {/* Hero Score Banner */}
                    <div className="score-hero-card">
                      <div className="hero-left">
                        <span className="hero-label">Priority Triage Score</span>
                        <div className="hero-score-badge">
                          <strong className="score-num">{incidentResult.incident_summary.total_score}</strong>
                          <span className="score-max">/100</span>
                        </div>
                        <span className={`severity-tag sev-${incidentResult.incident_summary.severity_level.toLowerCase()}`}>
                          {incidentResult.incident_summary.severity_level} Severity
                        </span>
                      </div>
                      <div className="hero-right">
                        <span className="top-driver-label">Primary Score Driver:</span>
                        <strong className="top-driver-name">{incidentResult.top_driver?.display_name || 'Baseline'}</strong>
                        <p className="hero-summary-text">{incidentResult.plain_language_summary}</p>
                      </div>
                    </div>

                    {/* SVG Factor Contribution Bar Chart */}
                    <div className="xai-chart-card">
                      <div className="chart-header">
                        <h3 className="chart-title">5-Factor Attribution Share (%)</h3>
                        <span className="reconciliation-badge">
                          ✓ Reconciled: Sum = {incidentResult.score_reconciliation.sum_of_factors} pts
                        </span>
                      </div>

                      <div className="factor-bars-list">
                        {incidentResult.factors_breakdown.map((factor) => (
                          <div key={factor.factor_key} className="factor-bar-row">
                            <div className="factor-meta-col">
                              <span className="factor-name">{factor.display_name}</span>
                              <span className="factor-pts">{factor.points_awarded} / {factor.max_possible_points} pts</span>
                            </div>
                            <div className="bar-track">
                              <div
                                className="bar-fill"
                                style={{ width: `${Math.min(100, factor.utilization_pct)}%` }}
                              />
                            </div>
                            <span className="factor-share-pct">{factor.percentage_of_score}%</span>
                          </div>
                        ))}
                      </div>
                    </div>

                    {/* Detailed Factor Cards Grid */}
                    <div className="factors-detail-grid">
                      {incidentResult.factors_breakdown.map((f) => (
                        <div key={f.factor_key} className="factor-detail-card">
                          <div className="fd-top">
                            <span className="fd-title">{f.display_name}</span>
                            <strong className="fd-pts">+{f.points_awarded} pts</strong>
                          </div>
                          <p className="fd-reason">{f.explanation}</p>
                          <div className="fd-bottom">
                            <span>Max Weight: {f.max_possible_points}</span>
                            <span>Utilization: {f.utilization_pct}%</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="xai-empty-state">Click 'Explain Incident Score' to decompose triage factors.</div>
                )}
              </section>
            </div>
          </div>
        )}

        {/* TAB 2: DISASTER RISK PREDICTION EXPLANATION */}
        {activeTab === 'prediction' && (
          <div className="xai-tab-content">
            <div className="xai-split-grid">
              <aside className="xai-controls-card">
                <h2 className="xai-card-title">Hydrological Simulation Inputs</h2>

                <div className="xai-form-group">
                  <label htmlFor="pred-zone">Select Target City Zone</label>
                  <select
                    id="pred-zone"
                    className="xai-select"
                    value={selectedPredZone}
                    onChange={(e) => setSelectedPredZone(e.target.value)}
                  >
                    {FICTIONAL_ZONES.map((z) => (
                      <option key={z.id} value={z.id}>{z.name}</option>
                    ))}
                  </select>
                </div>

                <div className="xai-form-group">
                  <div className="slider-label-row">
                    <label htmlFor="pred-rain">Rainfall Intensity</label>
                    <span className="val-tag">{predRainfall} mm/h</span>
                  </div>
                  <input
                    id="pred-rain"
                    type="range"
                    min="10"
                    max="180"
                    value={predRainfall}
                    onChange={(e) => setPredRainfall(Number(e.target.value))}
                    className="xai-slider"
                  />
                </div>

                <div className="xai-form-group">
                  <div className="slider-label-row">
                    <label htmlFor="pred-drain">Drainage Capacity</label>
                    <span className="val-tag">{predDrainage}%</span>
                  </div>
                  <input
                    id="pred-drain"
                    type="range"
                    min="10"
                    max="100"
                    value={predDrainage}
                    onChange={(e) => setPredDrainage(Number(e.target.value))}
                    className="xai-slider"
                  />
                </div>

                <div className="xai-form-group">
                  <div className="slider-label-row">
                    <label htmlFor="pred-water">River Crest Surge</label>
                    <span className="val-tag">{predWaterLevel} m</span>
                  </div>
                  <input
                    id="pred-water"
                    type="range"
                    min="0.2"
                    max="5.0"
                    step="0.1"
                    value={predWaterLevel}
                    onChange={(e) => setPredWaterLevel(Number(e.target.value))}
                    className="xai-slider"
                  />
                </div>

                <div className="xai-form-group">
                  <div className="slider-label-row">
                    <label htmlFor="pred-diff">Spillover Diffusion Hops</label>
                    <span className="val-tag">{predDiffusion} hops</span>
                  </div>
                  <input
                    id="pred-diff"
                    type="range"
                    min="1"
                    max="4"
                    value={predDiffusion}
                    onChange={(e) => setPredDiffusion(Number(e.target.value))}
                    className="xai-slider"
                  />
                </div>

                <button
                  type="button"
                  className="btn-run-xai"
                  disabled={loading}
                  onClick={runPredictionExplanation}
                >
                  {loading ? 'Evaluating Runoff Model...' : 'Explain Zone Risk Factors'}
                </button>
              </aside>

              <section className="xai-results-panel">
                {predResult ? (
                  <div className="xai-results-stack">
                    <div className="zone-narrative-card">
                      <div className="zn-header">
                        <h3>{predResult.zone_name} ({predResult.zone_id})</h3>
                        <span className={`severity-tag sev-${predResult.severity_level.toLowerCase()}`}>
                          {predResult.final_risk_score}/100 • {predResult.severity_level}
                        </span>
                      </div>
                      <p className="zn-text">{predResult.plain_language_explanation}</p>
                    </div>

                    <div className="components-breakdown-card">
                      <h3 className="comp-title">Topographic & Hydraulic Components</h3>
                      <div className="components-list">
                        {predResult.components_breakdown.map((comp) => (
                          <div key={comp.component} className="comp-item">
                            <div className="comp-top">
                              <span className="comp-name">{comp.component}</span>
                              <strong className="comp-pts">+{comp.contribution_points.toFixed(1)} / {comp.max_points} pts</strong>
                            </div>
                            <p className="comp-reason">{comp.reason}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="xai-empty-state">Select parameters and click Explain Zone Risk.</div>
                )}
              </section>
            </div>
          </div>
        )}

        {/* TAB 3: RESOURCE DISPATCH JUSTIFICATION */}
        {activeTab === 'resources' && (
          <div className="xai-tab-content">
            <div className="xai-split-grid">
              <aside className="xai-controls-card">
                <h2 className="xai-card-title">Dispatch Scenario Configuration</h2>

                <div className="xai-form-group">
                  <label htmlFor="res-zone">Select Target City Zone</label>
                  <select
                    id="res-zone"
                    className="xai-select"
                    value={selectedResZone}
                    onChange={(e) => setSelectedResZone(e.target.value)}
                  >
                    {FICTIONAL_ZONES.map((z) => (
                      <option key={z.id} value={z.id}>{z.name}</option>
                    ))}
                  </select>
                </div>

                <div className="xai-form-group">
                  <div className="slider-label-row">
                    <label htmlFor="res-rain">Rainfall Intensity</label>
                    <span className="val-tag">{resRainfall} mm/h</span>
                  </div>
                  <input
                    id="res-rain"
                    type="range"
                    min="20"
                    max="150"
                    value={resRainfall}
                    onChange={(e) => setResRainfall(Number(e.target.value))}
                    className="xai-slider"
                  />
                </div>

                <div className="xai-form-group">
                  <div className="slider-label-row">
                    <label htmlFor="res-water">River Level Surge</label>
                    <span className="val-tag">{resWaterLevel} m</span>
                  </div>
                  <input
                    id="res-water"
                    type="range"
                    min="0.5"
                    max="4.5"
                    step="0.1"
                    value={resWaterLevel}
                    onChange={(e) => setResWaterLevel(Number(e.target.value))}
                    className="xai-slider"
                  />
                </div>

                <div className="xai-form-group">
                  <div className="slider-label-row">
                    <label htmlFor="res-drain">Drainage Capacity</label>
                    <span className="val-tag">{resDrainage}%</span>
                  </div>
                  <input
                    id="res-drain"
                    type="range"
                    min="10"
                    max="100"
                    value={resDrainage}
                    onChange={(e) => setResDrainage(Number(e.target.value))}
                    className="xai-slider"
                  />
                </div>

                <button
                  type="button"
                  className="btn-run-xai"
                  disabled={loading}
                  onClick={runResourceExplanation}
                >
                  {loading ? 'Evaluating Dispatch Constraints...' : 'Justify Resource Allocations'}
                </button>
              </aside>

              <section className="xai-results-panel">
                {resResult ? (
                  <div className="xai-results-stack">
                    <div className="priority-formula-card">
                      <span className="formula-label">Zone Dispatch Priority Score:</span>
                      <strong className="priority-num">{resResult.priority_score} pts</strong>
                      <p className="formula-code"><code>{resResult.priority_formula}</code></p>
                      <p className="formula-explanation">{resResult.priority_explanation}</p>
                    </div>

                    <div className="resource-justifications-grid">
                      {resResult.resource_explanations.map((item) => (
                        <div key={item.resource} className="justification-card">
                          <div className="jc-header">
                            <span className="jc-name">{item.resource}</span>
                            <span className="jc-counts">
                              Opt: <strong>{item.allocated_optimized}</strong> (vs Base: {item.allocated_baseline}) • Demand: {item.demand}
                            </span>
                          </div>
                          <div className="jc-rule">
                            <span className="rule-tag">Constraint Rule:</span> {item.suitability_rule}
                          </div>
                          <p className="jc-text">{item.explanation}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="xai-empty-state">Click 'Justify Resource Allocations' to review vehicle suitability.</div>
                )}
              </section>
            </div>
          </div>
        )}

        {/* TAB 4: WHAT-IF SCENARIO SENSITIVITY */}
        {activeTab === 'what_if' && (
          <div className="xai-tab-content">
            <div className="xai-split-grid">
              <aside className="xai-controls-card">
                <h2 className="xai-card-title">Scenario Comparison Sliders</h2>

                <div className="what-if-inputs-block">
                  <span className="block-title">Baseline Weather</span>
                  <div className="xai-form-group">
                    <div className="slider-label-row">
                      <label htmlFor="b-rain">Rainfall</label>
                      <span className="val-tag">{baseRainfall} mm/h</span>
                    </div>
                    <input
                      id="b-rain"
                      type="range"
                      min="10"
                      max="120"
                      value={baseRainfall}
                      onChange={(e) => setBaseRainfall(Number(e.target.value))}
                      className="xai-slider"
                    />
                  </div>
                  <div className="xai-form-group">
                    <div className="slider-label-row">
                      <label htmlFor="b-drain">Drainage</label>
                      <span className="val-tag">{baseDrainage}%</span>
                    </div>
                    <input
                      id="b-drain"
                      type="range"
                      min="10"
                      max="100"
                      value={baseDrainage}
                      onChange={(e) => setBaseDrainage(Number(e.target.value))}
                      className="xai-slider"
                    />
                  </div>
                  <div className="xai-form-group">
                    <div className="slider-label-row">
                      <label htmlFor="b-water">River Level</label>
                      <span className="val-tag">{baseWaterLevel} m</span>
                    </div>
                    <input
                      id="b-water"
                      type="range"
                      min="0.5"
                      max="4.0"
                      step="0.1"
                      value={baseWaterLevel}
                      onChange={(e) => setBaseWaterLevel(Number(e.target.value))}
                      className="xai-slider"
                    />
                  </div>
                </div>

                <div className="what-if-inputs-block mod-block">
                  <span className="block-title">Modified (What-If) Weather</span>
                  <div className="xai-form-group">
                    <div className="slider-label-row">
                      <label htmlFor="m-rain">Rainfall</label>
                      <span className="val-tag">{modRainfall} mm/h</span>
                    </div>
                    <input
                      id="m-rain"
                      type="range"
                      min="10"
                      max="180"
                      value={modRainfall}
                      onChange={(e) => setModRainfall(Number(e.target.value))}
                      className="xai-slider"
                    />
                  </div>
                  <div className="xai-form-group">
                    <div className="slider-label-row">
                      <label htmlFor="m-drain">Drainage</label>
                      <span className="val-tag">{modDrainage}%</span>
                    </div>
                    <input
                      id="m-drain"
                      type="range"
                      min="10"
                      max="100"
                      value={modDrainage}
                      onChange={(e) => setModDrainage(Number(e.target.value))}
                      className="xai-slider"
                    />
                  </div>
                  <div className="xai-form-group">
                    <div className="slider-label-row">
                      <label htmlFor="m-water">River Level</label>
                      <span className="val-tag">{modWaterLevel} m</span>
                    </div>
                    <input
                      id="m-water"
                      type="range"
                      min="0.5"
                      max="4.5"
                      step="0.1"
                      value={modWaterLevel}
                      onChange={(e) => setModWaterLevel(Number(e.target.value))}
                      className="xai-slider"
                    />
                  </div>
                </div>

                <button
                  type="button"
                  className="btn-run-xai"
                  disabled={loading}
                  onClick={runWhatIfExplanation}
                >
                  {loading ? 'Evaluating Counterfactual...' : 'Compare Scenarios'}
                </button>
              </aside>

              <section className="xai-results-panel">
                {whatIfResult ? (
                  <div className="xai-results-stack">
                    <div className="narrative-hero-card">
                      <span className="narrative-tag">Counterfactual Sensitivity Insight</span>
                      <p className="narrative-body">{whatIfResult.plain_language_narrative}</p>
                      <div className="deltas-strip">
                        <span className="delta-pill">
                          Rainfall: {whatIfResult.input_deltas.rainfall_delta_mmh > 0 ? '+' : ''}
                          {whatIfResult.input_deltas.rainfall_delta_mmh} mm/h
                        </span>
                        <span className="delta-pill">
                          Drainage: {whatIfResult.input_deltas.drainage_delta_pct > 0 ? '+' : ''}
                          {whatIfResult.input_deltas.drainage_delta_pct}%
                        </span>
                        <span className="delta-pill delta-risk">
                          City Avg Risk: {whatIfResult.aggregate_impact.delta_avg_risk > 0 ? '+' : ''}
                          {whatIfResult.aggregate_impact.delta_avg_risk} pts
                        </span>
                      </div>
                    </div>

                    <div className="shifts-table-card">
                      <h3 className="shifts-title">Sector-by-Sector Vulnerability Shifts</h3>
                      <div className="shifts-table-wrap">
                        <table className="shifts-table">
                          <thead>
                            <tr>
                              <th>Sector Name</th>
                              <th>Baseline</th>
                              <th>Modified</th>
                              <th>Score Delta</th>
                              <th>Severity Shift</th>
                              <th>Primary Driver</th>
                            </tr>
                          </thead>
                          <tbody>
                            {whatIfResult.zone_comparisons.map((z) => (
                              <tr key={z.zone_id}>
                                <td className="zone-cell"><strong>{z.zone_name}</strong></td>
                                <td>{z.baseline_score.toFixed(1)}</td>
                                <td>{z.modified_score.toFixed(1)}</td>
                                <td className={`delta-cell ${z.delta_score > 0 ? 'text-red' : 'text-green'}`}>
                                  {z.delta_score > 0 ? '+' : ''}{z.delta_score.toFixed(1)}
                                </td>
                                <td>{z.severity_shift}</td>
                                <td className="driver-cell">{z.primary_driver}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="xai-empty-state">Click 'Compare Scenarios' to evaluate What-If counterfactual shifts.</div>
                )}
              </section>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
