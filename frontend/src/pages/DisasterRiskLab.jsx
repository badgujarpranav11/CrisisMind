import { useEffect, useState, useMemo } from 'react'
import { MapContainer, TileLayer, Circle, Marker, Polyline, Popup, useMap } from 'react-leaflet'
import { divIcon } from 'leaflet'
import 'leaflet/dist/leaflet.css'
import Navbar from '../components/Navbar.jsx'
import WeatherPanel from '../components/WeatherPanel.jsx'
import { simulateDisasterRisk } from '../services/apiService.js'
import './DisasterRiskLab.css'

const DEMO_CENTER = [18.518, 73.885]
const DEMO_ZOOM = 13

function getSeverityColor(score) {
  if (score >= 80) return '#f85149' // Critical - Red
  if (score >= 60) return '#db6d28' // High - Orange
  if (score >= 30) return '#d29922' // Moderate - Amber
  return '#2ea043' // Low - Green
}

function getSeverityBadgeClass(severity) {
  switch (severity?.toLowerCase()) {
    case 'critical':
      return 'badge-critical'
    case 'high':
      return 'badge-high'
    case 'moderate':
      return 'badge-moderate'
    default:
      return 'badge-low'
  }
}

function createZoneIcon(zone, isSelected) {
  const color = getSeverityColor(zone.simulated_risk)
  const isElevated = (zone.risk_delta || 0) > 4
  return divIcon({
    className: `risk-zone-marker-wrap${isSelected ? ' is-selected' : ''}`,
    html: `
      <div class="risk-zone-node" style="--zone-color: ${color};">
        <span class="risk-zone-score">${Math.round(zone.simulated_risk)}</span>
        ${isElevated ? '<span class="risk-diffused-pulse" aria-hidden="true"></span>' : ''}
      </div>
    `,
    iconSize: [38, 38],
    iconAnchor: [19, 19],
    popupAnchor: [0, -18],
  })
}

function MapRecenter({ coords }) {
  const map = useMap()
  useEffect(() => {
    if (coords && coords.length === 2) {
      map.flyTo(coords, 14, { animate: true, duration: 0.8 })
    }
  }, [coords, map])
  return null
}

const PRESET_SCENARIOS = [
  {
    name: 'Normal Monsoon Rain',
    rainfall: 40,
    drainage: 80,
    waterLevel: 0.8,
    diffusion: 1,
  },
  {
    name: 'Cloudburst Warning',
    rainfall: 95,
    drainage: 45,
    waterLevel: 2.2,
    diffusion: 3,
  },
  {
    name: 'Canal Sluice Failure',
    rainfall: 70,
    drainage: 30,
    waterLevel: 3.5,
    diffusion: 4,
  },
  {
    name: 'Dry Drainage Test',
    rainfall: 10,
    drainage: 95,
    waterLevel: 0.2,
    diffusion: 0,
  },
]

export default function DisasterRiskLab() {
  const [zones, setZones] = useState([])
  const [simulationData, setSimulationData] = useState(null)
  const [selectedZoneId, setSelectedZoneId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [simulating, setSimulating] = useState(false)
  const [error, setError] = useState(null)

  // Simulation parameters
  const [rainfall, setRainfall] = useState(55)
  const [drainage, setDrainage] = useState(65)
  const [waterLevel, setWaterLevel] = useState(1.4)
  const [diffusionSteps, setDiffusionSteps] = useState(2)

  // Initial load
  useEffect(() => {
    async function initLab() {
      try {
        setLoading(true)
        setError(null)
        const initialSim = await simulateDisasterRisk({
          scenario_name: 'Baseline Monsoon State',
          rainfall_mm_per_hour: 55,
          drainage_efficiency_pct: 65,
          water_level_meters: 1.4,
          diffusion_iterations: 2,
        })
        setSimulationData(initialSim)
        setZones(initialSim.zones)
        if (initialSim.zones.length > 0) {
          setSelectedZoneId(initialSim.zones[0].id)
        }
      } catch (err) {
        setError(err.message || 'Failed to initialize Disaster Risk Lab.')
      } finally {
        setLoading(false)
      }
    }
    initLab()
  }, [])

  async function handleRunSimulation() {
    try {
      setSimulating(true)
      setError(null)
      const result = await simulateDisasterRisk({
        scenario_name: `Custom Scenario (Rain: ${rainfall}mm/h)`,
        rainfall_mm_per_hour: Number(rainfall),
        drainage_efficiency_pct: Number(drainage),
        water_level_meters: Number(waterLevel),
        diffusion_iterations: Number(diffusionSteps),
      })
      setSimulationData(result)
      setZones(result.zones)
      // Keep selected zone or select highest
      if (selectedZoneId) {
        const stillExists = result.zones.some((z) => z.id === selectedZoneId)
        if (!stillExists && result.zones.length > 0) {
          setSelectedZoneId(result.zones[0].id)
        }
      } else if (result.zones.length > 0) {
        setSelectedZoneId(result.zones[0].id)
      }
    } catch (err) {
      setError(err.message || 'Simulation execution failed.')
    } finally {
      setSimulating(false)
    }
  }

  function handleApplyPreset(preset) {
    setRainfall(preset.rainfall)
    setDrainage(preset.drainage)
    setWaterLevel(preset.waterLevel)
    setDiffusionSteps(preset.diffusion)
  }

  function handleReset() {
    setRainfall(40)
    setDrainage(80)
    setWaterLevel(0.8)
    setDiffusionSteps(1)
  }

  const selectedZone = useMemo(() => {
    return zones.find((z) => z.id === selectedZoneId) || zones[0] || null
  }, [zones, selectedZoneId])

  // Build network lines between neighbor zones for visual graph topology
  const adjacencyLines = useMemo(() => {
    if (!zones || zones.length === 0) return []
    const zoneMap = new Map(zones.map((z) => [z.id, z]))
    const edges = []
    const visited = new Set()

    zones.forEach((z) => {
      z.neighbors.forEach((nid) => {
        const neighbor = zoneMap.get(nid)
        if (neighbor) {
          const edgeKey = [z.id, nid].sort().join('--')
          if (!visited.has(edgeKey)) {
            visited.add(edgeKey)
            edges.push({
              key: edgeKey,
              positions: [
                [z.latitude, z.longitude],
                [neighbor.latitude, neighbor.longitude],
              ],
            })
          }
        }
      })
    })
    return edges
  }, [zones])

  return (
    <div className="risk-lab-page">
      <Navbar />

      <main className="risk-lab-container">
        {/* Experimental Disclaimer Banner */}
        <section className="risk-lab-disclaimer-banner" role="region" aria-label="Simulation Disclaimer">
          <div className="disclaimer-badge">EXPERIMENTAL SIMULATION</div>
          <p className="disclaimer-text">
            <strong>NOT AN OFFICIAL DISASTER FORECAST.</strong> This simulation models deterministic urban hydrological risk and cellular neighbor diffusion for competition demonstration and emergency decision-support research.
          </p>
        </section>

        {/* Header Title */}
        <header className="risk-lab-header">
          <div className="header-titles">
            <span className="subtitle-tag">CRISISMIND 2.0 • ADVANCED ENGINE</span>
            <h1 className="main-title">Disaster Risk & Diffusion Lab</h1>
            <p className="description">
              Simulate localized runoff, drainage impairment, and downhill flood risk propagation across urban river basin sectors.
            </p>
          </div>

          <div className="preset-quick-pills">
            <span className="preset-label">Quick Presets:</span>
            {PRESET_SCENARIOS.map((preset) => (
              <button
                key={preset.name}
                type="button"
                className="preset-btn"
                onClick={() => handleApplyPreset(preset)}
              >
                {preset.name}
              </button>
            ))}
          </div>
        </header>

        {error && (
          <div className="risk-lab-error-alert" role="alert">
            <span className="error-icon" aria-hidden="true">⚠️</span>
            <div className="error-msg">
              <strong>Simulation Alert:</strong> {error}
            </div>
            <button
              type="button"
              className="btn-retry"
              onClick={handleRunSimulation}
            >
              Retry Simulation
            </button>
          </div>
        )}

        {/* Top Summary KPI Metrics */}
        {simulationData?.summary && (
          <section className="risk-lab-kpis-grid" aria-label="Risk Metrics Summary">
            <div className="kpi-card">
              <span className="kpi-label">Average Basin Risk</span>
              <div className="kpi-value-row">
                <span className="kpi-num" style={{ color: getSeverityColor(simulationData.summary.average_risk) }}>
                  {simulationData.summary.average_risk}
                </span>
                <span className="kpi-unit">/ 100</span>
              </div>
              <span className="kpi-subtext">Across {simulationData.summary.total_zones} Sectors</span>
            </div>

            <div className="kpi-card">
              <span className="kpi-label">Critical Threat Zones</span>
              <div className="kpi-value-row">
                <span className="kpi-num color-critical">
                  {simulationData.summary.critical_zones_count}
                </span>
                <span className="kpi-unit">Zones</span>
              </div>
              <span className="kpi-subtext">Score ≥ 80.0 (Immediate Evacuation)</span>
            </div>

            <div className="kpi-card">
              <span className="kpi-label">High Threat Zones</span>
              <div className="kpi-value-row">
                <span className="kpi-num color-high">
                  {simulationData.summary.high_zones_count}
                </span>
                <span className="kpi-unit">Zones</span>
              </div>
              <span className="kpi-subtext">Score 60.0–79.9 (Drainage Exceeded)</span>
            </div>

            <div className="kpi-card">
              <span className="kpi-label">Highest Impact Sector</span>
              <div className="kpi-value-row">
                <span className="kpi-name">
                  {simulationData.summary.highest_risk_zone_name || 'N/A'}
                </span>
              </div>
              <span className="kpi-subtext">Peak Score: {simulationData.summary.highest_risk_score}</span>
            </div>
          </section>
        )}

        {/* Main Work Area: Left Controls, Center Map, Right Explainable Detail */}
        <div className="risk-lab-layout">
          {/* Controls Column */}
          <aside className="risk-lab-controls-panel" aria-label="Simulation Controls">
            <h2 className="panel-title">Environmental Controls</h2>
            <p className="panel-subtitle">Tune hydrological variables to test flood resilience.</p>

            <div className="control-group">
              <div className="control-header">
                <label htmlFor="rainfall-input">Rainfall Intensity</label>
                <span className="control-value">{rainfall} mm/h</span>
              </div>
              <input
                id="rainfall-input"
                type="range"
                min="0"
                max="200"
                step="5"
                value={rainfall}
                onChange={(e) => setRainfall(Number(e.target.value))}
                className="slider-input"
              />
              <span className="control-hint">0 mm/h (Dry) to 200 mm/h (Cloudburst)</span>
            </div>

            <div className="control-group">
              <div className="control-header">
                <label htmlFor="drainage-input">Drainage Efficiency</label>
                <span className="control-value">{drainage}%</span>
              </div>
              <input
                id="drainage-input"
                type="range"
                min="0"
                max="100"
                step="5"
                value={drainage}
                onChange={(e) => setDrainage(Number(e.target.value))}
                className="slider-input"
              />
              <span className="control-hint">Stormwater drain & pump station throughput</span>
            </div>

            <div className="control-group">
              <div className="control-header">
                <label htmlFor="water-level-input">River Surge Level</label>
                <span className="control-value">{waterLevel.toFixed(1)} m</span>
              </div>
              <input
                id="water-level-input"
                type="range"
                min="0"
                max="5.0"
                step="0.1"
                value={waterLevel}
                onChange={(e) => setWaterLevel(Number(e.target.value))}
                className="slider-input"
              />
              <span className="control-hint">Baseline weir elevation above normal</span>
            </div>

            <div className="control-group">
              <div className="control-header">
                <label htmlFor="diffusion-input">Diffusion Iterations</label>
                <span className="control-value">{diffusionSteps} Steps</span>
              </div>
              <input
                id="diffusion-input"
                type="range"
                min="0"
                max="5"
                step="1"
                value={diffusionSteps}
                onChange={(e) => setDiffusionSteps(Number(e.target.value))}
                className="slider-input"
              />
              <span className="control-hint">Neighbor spillover and downhill risk propagation</span>
            </div>

            <div className="controls-actions">
              <button
                type="button"
                className="btn-run-simulation"
                disabled={simulating || loading}
                onClick={handleRunSimulation}
              >
                {simulating ? 'Calculating Diffusion...' : 'Run Risk Simulation'}
              </button>
              <button
                type="button"
                className="btn-reset-simulation"
                disabled={simulating}
                onClick={handleReset}
              >
                Reset
              </button>
            </div>
          </aside>

          {/* Interactive Map Center */}
          <section className="risk-lab-map-card" aria-label="Geospatial Risk Map">
            <div className="map-toolbar">
              <div className="map-legend">
                <span className="legend-item"><span className="legend-dot color-low" /> Low (&lt;30)</span>
                <span className="legend-item"><span className="legend-dot color-moderate" /> Moderate (30–59)</span>
                <span className="legend-item"><span className="legend-dot color-high" /> High (60–79)</span>
                <span className="legend-item"><span className="legend-dot color-critical" /> Critical (80+)</span>
              </div>
              <span className="map-hint">Click any zone circle to inspect factor breakdown</span>
            </div>

            <div className="map-canvas-wrapper">
              {loading ? (
                <div className="map-loading-overlay">
                  <div className="spinner" />
                  <span>Loading Basin Sectors...</span>
                </div>
              ) : (
                <MapContainer
                  center={DEMO_CENTER}
                  zoom={DEMO_ZOOM}
                  scrollWheelZoom={false}
                  className="risk-leaflet-map"
                >
                  <TileLayer
                    attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                    url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                  />
                  <MapRecenter coords={selectedZone ? [selectedZone.latitude, selectedZone.longitude] : null} />

                  {/* Adjacency Flow Lines */}
                  {adjacencyLines.map((edge) => (
                    <Polyline
                      key={edge.key}
                      positions={edge.positions}
                      pathOptions={{
                        color: '#58a6ff',
                        weight: 2,
                        dashArray: '4, 8',
                        opacity: 0.6,
                      }}
                    />
                  ))}

                  {/* Zone Circles & Markers */}
                  {zones.map((zone) => {
                    const isSelected = zone.id === selectedZoneId
                    const color = getSeverityColor(zone.simulated_risk)
                    return (
                      <div key={zone.id}>
                        <Circle
                          center={[zone.latitude, zone.longitude]}
                          radius={650}
                          pathOptions={{
                            color: color,
                            fillColor: color,
                            fillOpacity: isSelected ? 0.45 : 0.25,
                            weight: isSelected ? 3 : 1.5,
                          }}
                          eventHandlers={{
                            click: () => setSelectedZoneId(zone.id),
                          }}
                        >
                          <Popup>
                            <div className="zone-popup">
                              <h4>{zone.name}</h4>
                              <p className="popup-desc">{zone.description}</p>
                              <div className="popup-stats">
                                <span>Risk: <strong>{zone.simulated_risk}</strong> ({zone.severity})</span>
                                <span>Elevation: <strong>{zone.elevation_m}m</strong></span>
                                <span>Diffused: <strong>+{zone.risk_delta}</strong></span>
                              </div>
                            </div>
                          </Popup>
                        </Circle>
                        <Marker
                          position={[zone.latitude, zone.longitude]}
                          icon={createZoneIcon(zone, isSelected)}
                          eventHandlers={{
                            click: () => setSelectedZoneId(zone.id),
                          }}
                        />
                      </div>
                    )
                  })}
                </MapContainer>
              )}
            </div>
          </section>

          {/* Explainable Factor Breakdown Right Column */}
          <aside className="risk-lab-details-panel" aria-label="Zone Factor Breakdown">
            {selectedZone ? (
              <div className="zone-detail-card">
                <div className="zone-detail-header">
                  <div>
                    <span className="zone-id-tag">{selectedZone.id}</span>
                    <h3 className="zone-name">{selectedZone.name}</h3>
                  </div>
                  <span className={`severity-badge ${getSeverityBadgeClass(selectedZone.severity)}`}>
                    {selectedZone.severity}
                  </span>
                </div>

                <p className="zone-desc">{selectedZone.description}</p>

                {/* Before / After Propagation Comparison */}
                <div className="propagation-comparison">
                  <div className="score-block">
                    <span className="score-label">Baseline Local Risk</span>
                    <span className="score-val">{selectedZone.baseline_risk}</span>
                    <span className="score-sub">Local rainfall & runoff</span>
                  </div>
                  <div className="score-arrow">➔</div>
                  <div className="score-block">
                    <span className="score-label">Diffused Final Risk</span>
                    <span className="score-val highlighted" style={{ color: getSeverityColor(selectedZone.simulated_risk) }}>
                      {selectedZone.simulated_risk}
                    </span>
                    <span className="score-sub">
                      {selectedZone.risk_delta > 0 ? `+${selectedZone.risk_delta} from neighbors` : 'No spillover'}
                    </span>
                  </div>
                </div>

                {/* Factor Contribution Bars */}
                <div className="factor-breakdown-section">
                  <h4 className="section-title">Factor Contribution Breakdown</h4>
                  <div className="factors-list">
                    <div className="factor-row">
                      <div className="factor-info">
                        <span>Inundation Surge</span>
                        <strong>{selectedZone.factors?.inundation_surge || 0} pts</strong>
                      </div>
                      <div className="factor-track">
                        <div
                          className="factor-fill fill-inundation"
                          style={{ width: `${Math.min(100, ((selectedZone.factors?.inundation_surge || 0) / 40) * 100)}%` }}
                        />
                      </div>
                    </div>

                    <div className="factor-row">
                      <div className="factor-info">
                        <span>Elevation Deficit ({selectedZone.elevation_m}m)</span>
                        <strong>{selectedZone.factors?.elevation_deficit || 0} pts</strong>
                      </div>
                      <div className="factor-track">
                        <div
                          className="factor-fill fill-elevation"
                          style={{ width: `${Math.min(100, ((selectedZone.factors?.elevation_deficit || 0) / 25) * 100)}%` }}
                        />
                      </div>
                    </div>

                    <div className="factor-row">
                      <div className="factor-info">
                        <span>Drainage Bottleneck</span>
                        <strong>{selectedZone.factors?.drainage_deficit || 0} pts</strong>
                      </div>
                      <div className="factor-track">
                        <div
                          className="factor-fill fill-drainage"
                          style={{ width: `${Math.min(100, ((selectedZone.factors?.drainage_deficit || 0) / 20) * 100)}%` }}
                        />
                      </div>
                    </div>

                    <div className="factor-row">
                      <div className="factor-info">
                        <span>Population Exposure ({selectedZone.population_density?.toLocaleString()}/km²)</span>
                        <strong>{selectedZone.factors?.population_exposure || 0} pts</strong>
                      </div>
                      <div className="factor-track">
                        <div
                          className="factor-fill fill-population"
                          style={{ width: `${Math.min(100, ((selectedZone.factors?.population_exposure || 0) / 15) * 100)}%` }}
                        />
                      </div>
                    </div>

                    <div className="factor-row">
                      <div className="factor-info">
                        <span>Neighbor Spillover Diffusion</span>
                        <strong>+{selectedZone.factors?.diffusion_spillover || 0} pts</strong>
                      </div>
                      <div className="factor-track">
                        <div
                          className="factor-fill fill-diffusion"
                          style={{ width: `${Math.min(100, ((selectedZone.factors?.diffusion_spillover || 0) / 30) * 100)}%` }}
                        />
                      </div>
                    </div>
                  </div>
                </div>

                {/* Operational Advisory */}
                <div className="zone-advisory-box">
                  <span className="advisory-title">Tactical Advisory</span>
                  <p className="advisory-text">{selectedZone.advisory}</p>
                </div>
              </div>
            ) : (
              <div className="empty-zone-state">
                <p>Select a sector on the map or table to inspect its factor breakdown.</p>
              </div>
            )}

            {/* Real-Time External Weather Integration (Phase 2) */}
            <WeatherPanel
              selectedZoneId={selectedZoneId || 'ZONE_RIV_01'}
              onApplyRainfall={(observedRain) => {
                const rounded = Math.round(observedRain)
                setRainfall(rounded > 0 ? rounded : 40)
              }}
            />
          </aside>
        </div>

        {/* Sectors Data Table */}
        <section className="risk-lab-table-section" aria-label="All Basin Sectors Overview">
          <div className="table-header">
            <h3>All Demonstration Sectors ({zones.length})</h3>
            <span className="table-hint">Click row to focus sector on map</span>
          </div>

          <div className="table-wrapper">
            <table className="risk-table">
              <thead>
                <tr>
                  <th>Sector ID</th>
                  <th>Name</th>
                  <th>Elevation</th>
                  <th>Pop. Density</th>
                  <th>Baseline Risk</th>
                  <th>Simulated Risk</th>
                  <th>Spillover (Δ)</th>
                  <th>Severity</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {zones.map((z) => {
                  const isSelected = z.id === selectedZoneId
                  return (
                    <tr
                      key={z.id}
                      className={isSelected ? 'selected-row' : ''}
                      onClick={() => setSelectedZoneId(z.id)}
                    >
                      <td className="zone-id-cell">{z.id}</td>
                      <td className="zone-name-cell">{z.name}</td>
                      <td>{z.elevation_m}m</td>
                      <td>{z.population_density?.toLocaleString()}/km²</td>
                      <td>{z.baseline_risk}</td>
                      <td className="sim-risk-cell" style={{ color: getSeverityColor(z.simulated_risk) }}>
                        <strong>{z.simulated_risk}</strong>
                      </td>
                      <td>
                        {z.risk_delta > 0 ? (
                          <span className="delta-badge positive">+{z.risk_delta}</span>
                        ) : (
                          <span className="delta-badge neutral">0.0</span>
                        )}
                      </td>
                      <td>
                        <span className={`severity-badge ${getSeverityBadgeClass(z.severity)}`}>
                          {z.severity}
                        </span>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn-inspect-zone"
                          onClick={(e) => {
                            e.stopPropagation()
                            setSelectedZoneId(z.id)
                          }}
                        >
                          Inspect
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </section>
      </main>
    </div>
  )
}
