import { useEffect, useState } from 'react'
import './SimulationPanel.css'

import { getApiUrl } from '../config.js'
import { getAuthHeaders } from '../services/authService.js'

const SIMULATE_API_URL = getApiUrl('/simulate')

const ALL_VULNERABLE_GROUPS = [
  'elderly',
  'children',
  'infants',
  'injured',
  'disabled people',
  'pregnant women',
]

const factorLabels = {
  severity: 'Severity',
  people_at_risk: 'People at risk',
  urgency: 'Urgency',
  vulnerable_people: 'Vulnerable people',
  accessibility: 'Hazard / Access',
  visual_adjustment: 'Visual Signal',
  sos_beacon: 'SOS Panic Beacon',
  operational_cap: 'Ceiling Calibration',
}

const HAZARD_OPTIONS = {
  Flood: ['Flooded homes', 'Rising water', 'Flooded', 'Waterlogged', 'Heavy rainfall', 'Not reported'],
  Fire: ['Active blaze', 'Heavy smoke', 'Contained fire', 'Smoldering', 'Not reported'],
  Earthquake: ['Building collapse', 'Severe structural damage', 'Aftershock threat', 'Minor shaking', 'Not reported'],
  Cyclone: ['Storm surge', 'Extreme gale winds', 'High winds', 'Squall', 'Not reported'],
}

const HAZARD_LABELS = {
  Flood: 'Water Condition',
  Fire: 'Fire / Smoke Condition',
  Earthquake: 'Structural Condition',
  Cyclone: 'Storm / Wind Condition',
}

const DISASTER_ICONS = {
  Flood: '🌊',
  Fire: '🔥',
  Earthquake: '🏚️',
  Cyclone: '🌀',
}

function SimulationPanel({ incidents, activeIncidentId, onSelectIncident }) {
  const [selectedId, setSelectedId] = useState('')
  const [simulationResult, setSimulationResult] = useState(null)
  const [isSimulating, setIsSimulating] = useState(false)
  const [simError, setSimError] = useState('')

  // Scenario form controls state
  const [disasterType, setDisasterType] = useState('Flood')
  const [peopleAtRisk, setPeopleAtRisk] = useState(20)
  const [urgency, setUrgency] = useState('Very High')
  const [severity, setSeverity] = useState('Critical')
  const [roadStatus, setRoadStatus] = useState('Blocked')
  const [hazardCondition, setHazardCondition] = useState('Flooded')
  const [vulnerablePeople, setVulnerablePeople] = useState(['elderly'])

  const selectedIncident = incidents.find((inc) => String(inc.id) === String(selectedId))

  // Sync selected ID with active incident prop if available
  useEffect(() => {
    if (activeIncidentId && incidents.some((inc) => String(inc.id) === String(activeIncidentId))) {
      setSelectedId(String(activeIncidentId))
    } else if (incidents.length > 0 && !selectedId) {
      setSelectedId(String(incidents[0].id))
    }
  }, [activeIncidentId, incidents, selectedId])

  // Reset controls to baseline whenever selected incident changes
  useEffect(() => {
    if (selectedIncident) {
      const analysis = selectedIncident.analysis || {}
      const dis = selectedIncident.disaster || analysis.disaster_type || 'Flood'
      setDisasterType(dis)
      setPeopleAtRisk(analysis.people_at_risk ?? 20)
      setUrgency(analysis.urgency || selectedIncident.severity || 'Moderate')
      setSeverity(selectedIncident.severity || 'Moderate')
      setRoadStatus(analysis.road_status || 'Not reported')
      setHazardCondition(
        analysis.hazard_condition
        || analysis.water_condition
        || (HAZARD_OPTIONS[dis] ? HAZARD_OPTIONS[dis][0] : 'Not reported'),
      )
      setVulnerablePeople(analysis.vulnerable_people || [])
      setSimulationResult(null)
    }
  }, [selectedIncident])

  function resetControls() {
    if (selectedIncident) {
      const analysis = selectedIncident.analysis || {}
      const dis = selectedIncident.disaster || analysis.disaster_type || 'Flood'
      setDisasterType(dis)
      setPeopleAtRisk(analysis.people_at_risk ?? 20)
      setUrgency(analysis.urgency || selectedIncident.severity || 'Moderate')
      setSeverity(selectedIncident.severity || 'Moderate')
      setRoadStatus(analysis.road_status || 'Not reported')
      setHazardCondition(
        analysis.hazard_condition
        || analysis.water_condition
        || (HAZARD_OPTIONS[dis] ? HAZARD_OPTIONS[dis][0] : 'Not reported'),
      )
      setVulnerablePeople(analysis.vulnerable_people || [])
      setSimulationResult(null)
      setSimError('')
    }
  }

  function handleVulnerableToggle(group) {
    setVulnerablePeople((prev) => (
      prev.includes(group) ? prev.filter((g) => g !== group) : [...prev, group]
    ))
  }

  async function runSimulation(overrides = {}) {
    if (!selectedId) return

    setIsSimulating(true)
    setSimError('')
    try {
      const targetDisaster = overrides.disasterType ?? disasterType
      const targetHazard = overrides.hazardCondition ?? hazardCondition
      const payload = {
        incident_id: Number(selectedId),
        disaster_type: targetDisaster,
        people_at_risk: overrides.peopleAtRisk ?? peopleAtRisk,
        urgency: overrides.urgency ?? urgency,
        severity: overrides.severity ?? severity,
        road_status: overrides.roadStatus ?? roadStatus,
        hazard_condition: targetHazard,
        water_condition: targetDisaster === 'Flood' ? targetHazard : 'Not reported',
        vulnerable_people: overrides.vulnerablePeople ?? vulnerablePeople,
      }

      const res = await fetch(SIMULATE_API_URL, {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          ...getAuthHeaders(),
        },
        body: JSON.stringify(payload),
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(data.detail || 'Simulation request failed.')
      }
      setSimulationResult(data)
    } catch (err) {
      setSimError(err.message)
    } finally {
      setIsSimulating(false)
    }
  }

  function applyPreset(preset) {
    if (preset.params.disasterType) setDisasterType(preset.params.disasterType)
    if (preset.params.peopleAtRisk !== undefined) setPeopleAtRisk(preset.params.peopleAtRisk)
    if (preset.params.urgency) setUrgency(preset.params.urgency)
    if (preset.params.severity) setSeverity(preset.params.severity)
    if (preset.params.roadStatus) setRoadStatus(preset.params.roadStatus)
    if (preset.params.hazardCondition) setHazardCondition(preset.params.hazardCondition)
    if (preset.params.vulnerablePeople) setVulnerablePeople(preset.params.vulnerablePeople)
    runSimulation(preset.params)
  }

  const scenarioPresets = {
    Flood: [
      {
        label: '🌊 Flash Surge',
        params: { peopleAtRisk: 45, severity: 'Critical', urgency: 'Very High', roadStatus: 'Blocked', hazardCondition: 'Rising water', vulnerablePeople: ['elderly', 'children'] },
      },
      {
        label: '🟢 Receding Waters',
        params: { peopleAtRisk: 4, severity: 'Low', urgency: 'Low', roadStatus: 'Not reported', hazardCondition: 'Waterlogged', vulnerablePeople: [] },
      },
    ],
    Fire: [
      {
        label: '🔥 Fire Spread',
        params: { peopleAtRisk: 35, severity: 'Critical', urgency: 'Very High', roadStatus: 'Blocked', hazardCondition: 'Active blaze', vulnerablePeople: ['elderly', 'injured'] },
      },
      {
        label: '🧯 Blaze Contained',
        params: { peopleAtRisk: 3, severity: 'Moderate', urgency: 'Moderate', roadStatus: 'Restricted', hazardCondition: 'Smoldering', vulnerablePeople: [] },
      },
    ],
    Earthquake: [
      {
        label: '🏚️ Aftershock Collapse',
        params: { peopleAtRisk: 50, severity: 'Critical', urgency: 'Very High', roadStatus: 'Blocked', hazardCondition: 'Building collapse', vulnerablePeople: ['injured', 'disabled people'] },
      },
      {
        label: '🔍 Minor Tremor',
        params: { peopleAtRisk: 5, severity: 'Low', urgency: 'Low', roadStatus: 'Not reported', hazardCondition: 'Minor shaking', vulnerablePeople: [] },
      },
    ],
    Cyclone: [
      {
        label: '🌀 Gale Storm Surge',
        params: { peopleAtRisk: 60, severity: 'Critical', urgency: 'Very High', roadStatus: 'Blocked', hazardCondition: 'Storm surge', vulnerablePeople: ['elderly', 'children'] },
      },
      {
        label: '⛅ Squall Subsiding',
        params: { peopleAtRisk: 6, severity: 'Moderate', urgency: 'Low', roadStatus: 'Restricted', hazardCondition: 'Squall', vulnerablePeople: [] },
      },
    ],
  }

  const currentPresets = scenarioPresets[disasterType] || scenarioPresets.Flood
  const hazardOptions = HAZARD_OPTIONS[disasterType] || HAZARD_OPTIONS.Flood
  const hazardLabel = HAZARD_LABELS[disasterType] || 'Hazard Condition'

  if (incidents.length === 0) {
    return (
      <section className="simulation-card" aria-labelledby="sim-title">
        <div className="section-heading">
          <p className="eyebrow">WHAT-IF CRISIS SIMULATION</p>
          <h2 id="sim-title">Scenario Modeling</h2>
          <p>Submit an emergency report to enable what-if scenario modeling.</p>
        </div>
      </section>
    )
  }

  return (
    <section className="simulation-card" aria-labelledby="sim-title">
      <div className="section-heading">
        <div className="heading-row">
          <div>
            <p className="eyebrow">TEMPORARY IN-MEMORY SIMULATION</p>
            <h2 id="sim-title">What-If Crisis Simulation</h2>
          </div>
          <span className="sim-badge">IN-MEMORY SCENARIO · NO DB MUTATION</span>
        </div>
        <p>Select an incident and test hypothetical condition changes to model priority score and resource shifts.</p>
      </div>

      <div className="simulation-selector">
        <label htmlFor="sim-incident-select">Target Incident:</label>
        <select
          id="sim-incident-select"
          value={selectedId}
          onChange={(e) => {
            setSelectedId(e.target.value)
            if (onSelectIncident) onSelectIncident(Number(e.target.value))
          }}
        >
          {incidents.map((inc) => (
            <option key={inc.id} value={inc.id}>
              #{inc.id} — {inc.location} ({DISASTER_ICONS[inc.disaster] || '⚠️'} {inc.disaster || 'Flood'} · {inc.severity} · Score: {inc.crisis_score})
            </option>
          ))}
        </select>
      </div>

      {/* Quick Scenario Preset Chips */}
      <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
        <span style={{ fontSize: '0.8rem', color: '#94a3b8', fontWeight: 600 }}>Quick Presets:</span>
        {currentPresets.map((preset) => (
          <button
            key={preset.label}
            type="button"
            className="quick-tag-chip"
            style={{ fontSize: '0.78rem', padding: '0.2rem 0.6rem' }}
            onClick={() => applyPreset(preset)}
          >
            {preset.label}
          </button>
        ))}
      </div>

      <div className="simulation-body">
        <form
          className="sim-controls"
          onSubmit={(e) => {
            e.preventDefault()
            runSimulation()
          }}
        >
          <h3>Scenario Controls</h3>

          <div className="control-row">
            <div className="control-group">
              <label htmlFor="sim-disaster">Disaster Category</label>
              <select
                id="sim-disaster"
                value={disasterType}
                onChange={(e) => {
                  const newDis = e.target.value
                  setDisasterType(newDis)
                  if (HAZARD_OPTIONS[newDis]) {
                    setHazardCondition(HAZARD_OPTIONS[newDis][0])
                  }
                }}
              >
                <option value="Flood">🌊 Flood</option>
                <option value="Fire">🔥 Fire</option>
                <option value="Earthquake">🏚️ Earthquake</option>
                <option value="Cyclone">🌀 Cyclone</option>
              </select>
            </div>

            <div className="control-group">
              <label htmlFor="sim-hazard">{hazardLabel}</label>
              <select
                id="sim-hazard"
                value={hazardCondition}
                onChange={(e) => setHazardCondition(e.target.value)}
              >
                {hazardOptions.map((opt) => (
                  <option key={opt} value={opt}>{opt}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="control-group">
            <label htmlFor="sim-people">People at Risk: <strong>{peopleAtRisk}</strong></label>
            <input
              id="sim-people"
              type="range"
              min="0"
              max="100"
              step="1"
              value={peopleAtRisk}
              onChange={(e) => setPeopleAtRisk(Number(e.target.value))}
            />
          </div>

          <div className="control-row">
            <div className="control-group">
              <label htmlFor="sim-urgency">Urgency</label>
              <select id="sim-urgency" value={urgency} onChange={(e) => setUrgency(e.target.value)}>
                <option value="Low">Low</option>
                <option value="Moderate">Moderate</option>
                <option value="High">High</option>
                <option value="Very High">Very High</option>
              </select>
            </div>

            <div className="control-group">
              <label htmlFor="sim-severity">Severity</label>
              <select id="sim-severity" value={severity} onChange={(e) => setSeverity(e.target.value)}>
                <option value="Low">Low</option>
                <option value="Moderate">Moderate</option>
                <option value="High">High</option>
                <option value="Critical">Critical</option>
              </select>
            </div>
          </div>

          <div className="control-group">
            <label htmlFor="sim-road">Road Status</label>
            <select id="sim-road" value={roadStatus} onChange={(e) => setRoadStatus(e.target.value)}>
              <option value="Not reported">Not reported</option>
              <option value="Restricted">Restricted</option>
              <option value="Blocked">Blocked</option>
            </select>
          </div>

          <div className="control-group">
            <label>Vulnerable Groups</label>
            <div className="checkbox-grid">
              {ALL_VULNERABLE_GROUPS.map((group) => (
                <label key={group} className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={vulnerablePeople.includes(group)}
                    onChange={() => handleVulnerableToggle(group)}
                  />
                  <span>{group}</span>
                </label>
              ))}
            </div>
          </div>

          <div className="button-row">
            <button type="submit" className="btn-simulate" disabled={isSimulating}>
              {isSimulating ? 'MODELING SCENARIO…' : 'RUN SIMULATION'}
            </button>
            <button type="button" className="btn-reset" onClick={resetControls}>
              RESET SIMULATION
            </button>
          </div>
        </form>

        <div className="sim-comparison">
          <h3>Baseline vs Scenario</h3>

          {simError && <p className="message error">{simError}</p>}

          {!simulationResult && !simError && (
            <div className="empty-sim-state">
              <p>Adjust scenario parameters and click <strong>RUN SIMULATION</strong> to compare priority scores.</p>
            </div>
          )}

          {simulationResult && (
            <div className="sim-results">
              <div className="score-compare-banner">
                <div className="score-box baseline">
                  <span>BASELINE SCORE</span>
                  <strong>{simulationResult.baseline.crisis_score}</strong>
                  <small>{simulationResult.baseline.severity}</small>
                </div>
                <div className="delta-box">
                  <span className={`delta-chip ${simulationResult.score_delta >= 0 ? 'positive' : 'negative'}`}>
                    {simulationResult.score_delta >= 0 ? `+${simulationResult.score_delta}` : simulationResult.score_delta}
                  </span>
                  <p>{simulationResult.severity_transition}</p>
                </div>
                <div className="score-box scenario">
                  <span>SCENARIO SCORE</span>
                  <strong>{simulationResult.scenario.crisis_score}</strong>
                  <small>{simulationResult.scenario.severity}</small>
                </div>
              </div>

              <div className="sim-section">
                <h4>Simulated Risk Factors</h4>
                <div className="factor-grid">
                  {Object.entries(simulationResult.scenario.factors).map(([factor, score]) => {
                    const baseScore = simulationResult.baseline.factors[factor] ?? 0
                    const diff = score - baseScore
                    return (
                      <div className="factor-item" key={factor}>
                        <span>{factorLabels[factor] || factor.replace('_', ' ')}</span>
                        <strong>
                          {score}{' '}
                          {diff !== 0 && (
                            <small className={diff > 0 ? 'diff-up' : 'diff-down'}>
                              ({diff > 0 ? `+${diff}` : diff})
                            </small>
                          )}
                        </strong>
                      </div>
                    )
                  })}
                </div>
              </div>

              <div className="sim-section">
                <h4>Simulated Response Plan</h4>
                <p className="resource-summary">{simulationResult.scenario.resource_summary}</p>
                <ul className="sim-explanation-list">
                  {simulationResult.scenario.explanation.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  )
}

export default SimulationPanel
