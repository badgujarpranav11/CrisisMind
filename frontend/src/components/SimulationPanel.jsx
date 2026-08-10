import { useEffect, useState } from 'react'
import './SimulationPanel.css'

const SIMULATE_API_URL = 'http://127.0.0.1:8000/simulate'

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
  accessibility: 'Road / access',
}

function SimulationPanel({ incidents, activeIncidentId, onSelectIncident }) {
  const [selectedId, setSelectedId] = useState('')
  const [simulationResult, setSimulationResult] = useState(null)
  const [isSimulating, setIsSimulating] = useState(false)
  const [simError, setSimError] = useState('')

  // Scenario form controls state
  const [peopleAtRisk, setPeopleAtRisk] = useState(20)
  const [urgency, setUrgency] = useState('Very High')
  const [severity, setSeverity] = useState('Critical')
  const [roadStatus, setRoadStatus] = useState('Blocked')
  const [waterCondition, setWaterCondition] = useState('Flooded')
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
      setPeopleAtRisk(analysis.people_at_risk ?? 20)
      setUrgency(analysis.urgency || selectedIncident.severity || 'Moderate')
      setSeverity(selectedIncident.severity || 'Moderate')
      setRoadStatus(analysis.road_status || 'Not reported')
      setWaterCondition(analysis.water_condition || 'Flooded')
      setVulnerablePeople(analysis.vulnerable_people || [])
      setSimulationResult(null)
    }
  }, [selectedIncident])

  function resetControls() {
    if (selectedIncident) {
      const analysis = selectedIncident.analysis || {}
      setPeopleAtRisk(analysis.people_at_risk ?? 20)
      setUrgency(analysis.urgency || selectedIncident.severity || 'Moderate')
      setSeverity(selectedIncident.severity || 'Moderate')
      setRoadStatus(analysis.road_status || 'Not reported')
      setWaterCondition(analysis.water_condition || 'Flooded')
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
      const payload = {
        incident_id: Number(selectedId),
        people_at_risk: overrides.peopleAtRisk ?? peopleAtRisk,
        urgency: overrides.urgency ?? urgency,
        severity: overrides.severity ?? severity,
        road_status: overrides.roadStatus ?? roadStatus,
        water_condition: overrides.waterCondition ?? waterCondition,
        vulnerable_people: overrides.vulnerablePeople ?? vulnerablePeople,
      }

      const res = await fetch(SIMULATE_API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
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
              #{inc.id} — {inc.location} ({inc.severity} · Score: {inc.crisis_score})
            </option>
          ))}
        </select>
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

          <div className="control-row">
            <div className="control-group">
              <label htmlFor="sim-road">Road Status</label>
              <select id="sim-road" value={roadStatus} onChange={(e) => setRoadStatus(e.target.value)}>
                <option value="Not reported">Not reported</option>
                <option value="Restricted">Restricted</option>
                <option value="Blocked">Blocked</option>
              </select>
            </div>

            <div className="control-group">
              <label htmlFor="sim-water">Water Condition</label>
              <select id="sim-water" value={waterCondition} onChange={(e) => setWaterCondition(e.target.value)}>
                <option value="Not reported">Not reported</option>
                <option value="Heavy rainfall">Heavy rainfall</option>
                <option value="Waterlogged">Waterlogged</option>
                <option value="Flooded">Flooded</option>
                <option value="Flooded homes">Flooded homes</option>
                <option value="Rising water">Rising water</option>
              </select>
            </div>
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
                        <span>{factorLabels[factor] || factor}</span>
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
                  {simulationResult.scenario.explanation.map((reason) => (
                    <li key={reason}>{reason}</li>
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
