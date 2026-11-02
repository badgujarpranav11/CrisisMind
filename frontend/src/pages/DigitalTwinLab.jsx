import { useEffect, useState, useMemo } from 'react'
import { MapContainer, TileLayer, Circle, Polyline, Marker, Popup, useMap } from 'react-leaflet'
import { divIcon } from 'leaflet'
import 'leaflet/dist/leaflet.css'
import Navbar from '../components/Navbar.jsx'
import WeatherPanel from '../components/WeatherPanel.jsx'
import {
  fetchSavedScenarios,
  saveDigitalTwinScenario,
  simulateDigitalTwin,
} from '../services/apiService.js'
import './DigitalTwinLab.css'

const DEMO_CENTER = [18.518, 73.885]
const DEMO_ZOOM = 13

function getRiskColor(score) {
  if (score >= 80) return '#f85149' // Critical
  if (score >= 60) return '#db6d28' // High
  if (score >= 30) return '#d29922' // Moderate
  return '#2ea043' // Low
}

function getRoadColor(status) {
  if (status === 'disrupted') return '#f85149'
  if (status === 'caution') return '#d29922'
  return '#2ea043'
}

function getAssetIconSymbol(category) {
  switch (category) {
    case 'hospital':
      return '🏥'
    case 'shelter':
      return '⛺'
    case 'bridge':
      return '🌉'
    case 'fire_station':
      return '🚒'
    case 'rescue_center':
      return '🚤'
    default:
      return '📍'
  }
}

function getAssetStatusColor(status) {
  if (status === 'compromised' || status === 'closed_submerged' || status === 'inaccessible_or_flooded') {
    return '#f85149'
  }
  if (status === 'strained' || status === 'relocated_staged') {
    return '#d29922'
  }
  return '#2ea043'
}

function createAssetMarkerIcon(asset, isSelected) {
  const symbol = getAssetIconSymbol(asset.category)
  const statusColor = getAssetStatusColor(asset.status)
  return divIcon({
    className: `dt-asset-marker-wrap${isSelected ? ' is-selected' : ''}`,
    html: `
      <div class="dt-asset-marker-node" style="--status-color: ${statusColor};">
        <span class="dt-asset-icon">${symbol}</span>
      </div>
    `,
    iconSize: [32, 32],
    iconAnchor: [16, 16],
    popupAnchor: [0, -16],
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
    name: 'Normal Monsoon State',
    rainfall: 35,
    waterLevel: 0.8,
    drainage: 80,
    diffusion: 1,
  },
  {
    name: 'Flash River Surge (Overtopping)',
    rainfall: 90,
    waterLevel: 2.8,
    drainage: 45,
    diffusion: 3,
  },
  {
    name: 'Culvert & Weir Barrier Breach',
    rainfall: 130,
    waterLevel: 3.8,
    drainage: 25,
    diffusion: 4,
  },
  {
    name: 'Dry Weather Reference',
    rainfall: 10,
    waterLevel: 0.2,
    drainage: 95,
    diffusion: 0,
  },
]

export default function DigitalTwinLab() {
  const [simulationData, setSimulationData] = useState(null)
  const [savedScenariosList, setSavedScenariosList] = useState([])
  const [selectedScenarioId, setSelectedScenarioId] = useState('')
  const [activeInspectorTab, setActiveInspectorTab] = useState('assets') // 'assets' | 'roads' | 'zones'
  const [selectedAssetId, setSelectedAssetId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [simulating, setSimulating] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)
  const [saveSuccessMsg, setSaveSuccessMsg] = useState(null)

  // Simulation parameters
  const [rainfall, setRainfall] = useState(60)
  const [waterLevel, setWaterLevel] = useState(1.8)
  const [drainage, setDrainage] = useState(60)
  const [diffusionSteps, setDiffusionSteps] = useState(2)

  // Save Modal/Input states
  const [showSaveModal, setShowSaveModal] = useState(false)
  const [scenarioNameInput, setScenarioNameInput] = useState('')
  const [scenarioDescInput, setScenarioDescInput] = useState('')

  // Initial load
  useEffect(() => {
    async function loadInitial() {
      try {
        setLoading(true)
        setError(null)
        const [simResult, savedList] = await Promise.all([
          simulateDigitalTwin({
            scenario_name: 'Baseline Urban Sandbox',
            rainfall_mm_per_hour: 60,
            water_level_meters: 1.8,
            drainage_efficiency_pct: 60,
            diffusion_iterations: 2,
          }),
          fetchSavedScenarios().catch(() => ({ scenarios: [] })),
        ])
        setSimulationData(simResult)
        setSavedScenariosList(savedList.scenarios || [])
        if (simResult.infrastructure?.length > 0) {
          setSelectedAssetId(simResult.infrastructure[0].id)
        }
      } catch (err) {
        setError(err.message || 'Failed to initialize Digital Twin City Sandbox.')
      } finally {
        setLoading(false)
      }
    }
    loadInitial()
  }, [])

  async function handleRunSimulation() {
    try {
      setSimulating(true)
      setError(null)
      setSaveSuccessMsg(null)
      const result = await simulateDigitalTwin({
        scenario_name: `Custom Sandbox (Rain: ${rainfall}mm/h, Surge: ${waterLevel}m)`,
        rainfall_mm_per_hour: Number(rainfall),
        water_level_meters: Number(waterLevel),
        drainage_efficiency_pct: Number(drainage),
        diffusion_iterations: Number(diffusionSteps),
      })
      setSimulationData(result)
    } catch (err) {
      setError(err.message || 'Digital Twin simulation failed.')
    } finally {
      setSimulating(false)
    }
  }

  function handleApplyPreset(preset) {
    setRainfall(preset.rainfall)
    setWaterLevel(preset.waterLevel)
    setDrainage(preset.drainage)
    setDiffusionSteps(preset.diffusion)
  }

  function handleReset() {
    setRainfall(35)
    setWaterLevel(0.8)
    setDrainage(80)
    setDiffusionSteps(1)
    setSelectedScenarioId('')
    setSaveSuccessMsg(null)
  }

  async function handleLoadSavedScenario(e) {
    const scId = e.target.value
    setSelectedScenarioId(scId)
    if (!scId) return

    const sc = savedScenariosList.find((s) => String(s.id) === String(scId))
    if (sc) {
      setRainfall(sc.rainfall_mm_per_hour)
      setWaterLevel(sc.water_level_meters)
      setDrainage(sc.drainage_efficiency_pct)
      setDiffusionSteps(sc.diffusion_iterations)

      // Re-run simulation with loaded params
      try {
        setSimulating(true)
        const result = await simulateDigitalTwin({
          scenario_name: sc.name,
          rainfall_mm_per_hour: sc.rainfall_mm_per_hour,
          water_level_meters: sc.water_level_meters,
          drainage_efficiency_pct: sc.drainage_efficiency_pct,
          diffusion_iterations: sc.diffusion_iterations,
        })
        setSimulationData(result)
      } catch (err) {
        setError(err.message || 'Failed to execute loaded scenario.')
      } finally {
        setSimulating(false)
      }
    }
  }

  async function handleSaveScenarioSubmit(e) {
    e.preventDefault()
    if (!scenarioNameInput.trim()) return

    try {
      setSaving(true)
      setError(null)
      const saveRes = await saveDigitalTwinScenario({
        name: scenarioNameInput.trim(),
        description: scenarioDescInput.trim(),
        rainfall_mm_per_hour: Number(rainfall),
        water_level_meters: Number(waterLevel),
        drainage_efficiency_pct: Number(drainage),
        diffusion_iterations: Number(diffusionSteps),
        results_summary: simulationData?.summary || {},
      })
      setShowSaveModal(false)
      setScenarioNameInput('')
      setScenarioDescInput('')
      setSaveSuccessMsg(`Scenario "${saveRes.scenario.name}" saved to SQLite database.`)
      // Refresh list
      const updatedList = await fetchSavedScenarios()
      setSavedScenariosList(updatedList.scenarios || [])
      setSelectedScenarioId(String(saveRes.scenario.id))
    } catch (err) {
      setError(err.message || 'Failed to save scenario.')
    } finally {
      setSaving(false)
    }
  }

  const selectedAsset = useMemo(() => {
    if (!simulationData?.infrastructure) return null
    return (
      simulationData.infrastructure.find((a) => a.id === selectedAssetId)
      || simulationData.infrastructure[0]
      || null
    )
  }, [simulationData, selectedAssetId])

  return (
    <div className="digital-twin-page">
      <Navbar />

      <main className="dt-container">
        {/* Prominent Educational Notice */}
        <section className="dt-disclaimer-banner" role="region" aria-label="Educational Disclaimer">
          <div className="disclaimer-badge">FICTIONAL DIGITAL TWIN</div>
          <p className="disclaimer-text">
            <strong>EDUCATIONAL SIMULATION ONLY.</strong> NOT REAL-TIME FLOOD DATA OR VERIFIED EVACUATION GUIDANCE. Models synthetic urban topology and cascading infrastructure failure for research and competition presentation.
          </p>
        </section>

        {/* Header Title & Scenario Selector */}
        <header className="dt-header">
          <div className="header-titles">
            <span className="subtitle-tag">CRISISMIND 2.0 • URBAN RESILIENCE SANDBOX</span>
            <h1 className="main-title">Digital Twin City Simulation</h1>
            <p className="description">
              Analyze cascading flood vulnerability across 8 zones, 11 road links, and 15 critical infrastructure assets under variable surge loads.
            </p>
          </div>

          <div className="header-scenario-actions">
            <div className="scenario-select-box">
              <label htmlFor="scenario-dropdown">Saved Scenarios:</label>
              <select
                id="scenario-dropdown"
                value={selectedScenarioId}
                onChange={handleLoadSavedScenario}
                className="scenario-select"
              >
                <option value="">-- Load Saved Scenario ({savedScenariosList.length}) --</option>
                {savedScenariosList.map((sc) => (
                  <option key={sc.id} value={sc.id}>
                    {sc.name} (Rain: {sc.rainfall_mm_per_hour}mm/h)
                  </option>
                ))}
              </select>
            </div>

            <button
              type="button"
              className="btn-save-scenario-open"
              onClick={() => setShowSaveModal(true)}
            >
              💾 Save Scenario
            </button>
          </div>
        </header>

        {saveSuccessMsg && (
          <div className="dt-success-alert" role="status">
            <span className="success-icon" aria-hidden="true">✓</span>
            <span>{saveSuccessMsg}</span>
          </div>
        )}

        {error && (
          <div className="dt-error-alert" role="alert">
            <span className="error-icon" aria-hidden="true">⚠️</span>
            <div className="error-msg">{error}</div>
            <button
              type="button"
              className="btn-retry"
              onClick={handleRunSimulation}
            >
              Retry
            </button>
          </div>
        )}

        {/* Preset Quick Actions */}
        <div className="dt-presets-strip">
          <span className="presets-label">Quick Scenario Presets:</span>
          {PRESET_SCENARIOS.map((p) => (
            <button
              key={p.name}
              type="button"
              className="dt-preset-pill"
              onClick={() => handleApplyPreset(p)}
            >
              {p.name}
            </button>
          ))}
        </div>

        {/* Top 5 Summary Metrics Cards */}
        {simulationData?.summary && (
          <section className="dt-summary-grid" aria-label="Digital Twin Summary Metrics">
            <div className="dt-kpi-card">
              <span className="kpi-label">Affected Zones</span>
              <div className="kpi-value-row">
                <span className="kpi-num color-affected">
                  {simulationData.summary.affected_zones_count}
                </span>
                <span className="kpi-unit">/ {simulationData.summary.total_zones}</span>
              </div>
              <span className="kpi-subtext">Sectors with simulated risk ≥ 60.0</span>
            </div>

            <div className="dt-kpi-card">
              <span className="kpi-label">Exposed Population</span>
              <div className="kpi-value-row">
                <span className="kpi-num color-exposed">
                  {simulationData.summary.simulated_exposed_population.toLocaleString()}
                </span>
                <span className="kpi-unit">Citizens</span>
              </div>
              <span className="kpi-subtext">
                {Math.round((simulationData.summary.simulated_exposed_population / simulationData.summary.total_population) * 100)}% of Basin Pop ({simulationData.summary.total_population.toLocaleString()})
              </span>
            </div>

            <div className="dt-kpi-card">
              <span className="kpi-label">Disrupted Roads</span>
              <div className="kpi-value-row">
                <span className="kpi-num color-roads">
                  {simulationData.summary.disrupted_roads_count}
                </span>
                <span className="kpi-unit">/ {simulationData.summary.total_roads} Links</span>
              </div>
              <span className="kpi-subtext">
                {simulationData.summary.caution_roads_count} under cautionary transit
              </span>
            </div>

            <div className="dt-kpi-card">
              <span className="kpi-label">Impaired Infrastructure</span>
              <div className="kpi-value-row">
                <span className="kpi-num color-infra">
                  {simulationData.summary.affected_infrastructure_count}
                </span>
                <span className="kpi-unit">Assets</span>
              </div>
              <span className="kpi-subtext">
                {simulationData.summary.compromised_hospitals_count} compromised hospitals • {simulationData.summary.closed_bridges_count} closed bridges
              </span>
            </div>

            <div className="dt-kpi-card">
              <span className="kpi-label">Available Shelters</span>
              <div className="kpi-value-row">
                <span className="kpi-num color-shelter">
                  {simulationData.summary.available_shelters_count}
                </span>
                <span className="kpi-unit">Shelters</span>
              </div>
              <span className="kpi-subtext">
                {simulationData.summary.available_shelter_capacity.toLocaleString()} cot spaces remaining
              </span>
            </div>
          </section>
        )}

        {/* Main Work Area: Left Controls, Center Map, Right Details */}
        <div className="dt-work-layout">
          {/* Controls Aside */}
          <aside className="dt-controls-panel" aria-label="Simulation Sliders">
            <h2 className="panel-title">Environmental Variables</h2>
            <p className="panel-desc">Test city resilience against extreme multi-variable flood events.</p>

            <div className="slider-group">
              <div className="slider-header">
                <label htmlFor="dt-rainfall">Rainfall Intensity</label>
                <span className="slider-val">{rainfall} mm/h</span>
              </div>
              <input
                id="dt-rainfall"
                type="range"
                min="0"
                max="200"
                step="5"
                value={rainfall}
                onChange={(e) => setRainfall(Number(e.target.value))}
                className="dt-range"
              />
              <span className="slider-hint">Precipitation runoff over impervious asphalt</span>
            </div>

            <div className="slider-group">
              <div className="slider-header">
                <label htmlFor="dt-water-level">River Water Surge</label>
                <span className="slider-val">{waterLevel.toFixed(1)} m</span>
              </div>
              <input
                id="dt-water-level"
                type="range"
                min="0"
                max="5.0"
                step="0.1"
                value={waterLevel}
                onChange={(e) => setWaterLevel(Number(e.target.value))}
                className="dt-range"
              />
              <span className="slider-hint">Weir & canal elevation relative to bridge decks</span>
            </div>

            <div className="slider-group">
              <div className="slider-header">
                <label htmlFor="dt-drainage">Drainage Capacity</label>
                <span className="slider-val">{drainage}%</span>
              </div>
              <input
                id="dt-drainage"
                type="range"
                min="0"
                max="100"
                step="5"
                value={drainage}
                onChange={(e) => setDrainage(Number(e.target.value))}
                className="dt-range"
              />
              <span className="slider-hint">Sluice pump operation and culvert maintenance</span>
            </div>

            <div className="slider-group">
              <div className="slider-header">
                <label htmlFor="dt-diffusion">Diffusion Steps</label>
                <span className="slider-val">{diffusionSteps} Iterations</span>
              </div>
              <input
                id="dt-diffusion"
                type="range"
                min="0"
                max="5"
                step="1"
                value={diffusionSteps}
                onChange={(e) => setDiffusionSteps(Number(e.target.value))}
                className="dt-range"
              />
              <span className="slider-hint">Downhill water and risk propagation</span>
            </div>

            <div className="dt-actions-row">
              <button
                type="button"
                className="btn-run-dt"
                disabled={simulating || loading}
                onClick={handleRunSimulation}
              >
                {simulating ? 'Simulating Cascades...' : 'Run Simulation'}
              </button>
              <button
                type="button"
                className="btn-reset-dt"
                disabled={simulating}
                onClick={handleReset}
              >
                Reset
              </button>
            </div>

            {/* Before-and-After Delta Card */}
            {simulationData?.comparison && (
              <div className="dt-comparison-box">
                <span className="comp-title">Vs. Baseline Scenario</span>
                <div className="comp-row">
                  <span>Exposed Population</span>
                  <strong className={simulationData.comparison.delta_exposed_population > 0 ? 'text-red' : 'text-green'}>
                    {simulationData.comparison.delta_exposed_population > 0 ? '+' : ''}
                    {simulationData.comparison.delta_exposed_population.toLocaleString()}
                  </strong>
                </div>
                <div className="comp-row">
                  <span>Disrupted Roads</span>
                  <strong className={simulationData.comparison.delta_disrupted_roads > 0 ? 'text-red' : 'text-green'}>
                    {simulationData.comparison.delta_disrupted_roads > 0 ? '+' : ''}
                    {simulationData.comparison.delta_disrupted_roads} Roads
                  </strong>
                </div>
                <div className="comp-row">
                  <span>Available Shelter Beds</span>
                  <strong className={simulationData.comparison.delta_available_shelter_capacity < 0 ? 'text-red' : 'text-green'}>
                    {simulationData.comparison.delta_available_shelter_capacity > 0 ? '+' : ''}
                    {simulationData.comparison.delta_available_shelter_capacity.toLocaleString()} Beds
                  </strong>
                </div>
              </div>
            )}

            {/* Real-Time External Weather Telemetry (Phase 2) */}
            <WeatherPanel
              selectedZoneId="ZONE_RIV_01"
              onApplyRainfall={(observedRain) => {
                const rounded = Math.round(observedRain)
                setRainfall(rounded > 0 ? rounded : 55)
              }}
              compact
            />
          </aside>

          {/* Interactive Leaflet Map */}
          <section className="dt-map-card" aria-label="Digital Twin Geospatial Sandbox">
            <div className="dt-map-toolbar">
              <div className="dt-map-legend">
                <span className="legend-entry"><span className="legend-line color-open" /> Open Road</span>
                <span className="legend-entry"><span className="legend-line color-caution" /> Caution (50%)</span>
                <span className="legend-entry"><span className="legend-line color-disrupted" /> Disrupted (0%)</span>
                <span className="legend-divider">|</span>
                <span className="legend-entry">🏥 Hospital</span>
                <span className="legend-entry">⛺ Shelter</span>
                <span className="legend-entry">🌉 Bridge</span>
              </div>
              <span className="legend-instruction">Click road or asset to inspect cascade</span>
            </div>

            <div className="dt-map-wrapper">
              {loading ? (
                <div className="dt-map-loading">
                  <div className="spinner" />
                  <span>Loading City Infrastructure Model...</span>
                </div>
              ) : (
                <MapContainer
                  center={DEMO_CENTER}
                  zoom={DEMO_ZOOM}
                  scrollWheelZoom={false}
                  className="dt-leaflet-canvas"
                >
                  <TileLayer
                    attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                    url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                  />
                  <MapRecenter coords={selectedAsset ? [selectedAsset.latitude, selectedAsset.longitude] : null} />

                  {/* 8 City Zones (Circle Overlays) */}
                  {simulationData?.zones?.map((zone) => {
                    const color = getRiskColor(zone.simulated_risk)
                    return (
                      <Circle
                        key={zone.id}
                        center={[zone.latitude, zone.longitude]}
                        radius={680}
                        pathOptions={{
                          color: color,
                          fillColor: color,
                          fillOpacity: 0.22,
                          weight: 1.5,
                        }}
                      >
                        <Popup>
                          <div className="dt-popup">
                            <h4>{zone.name}</h4>
                            <p>Elevation: <strong>{zone.elevation_m}m</strong> | Pop: <strong>{zone.population_density.toLocaleString()}</strong></p>
                            <p>Risk Index: <strong style={{ color }}>{zone.simulated_risk}</strong> ({zone.severity})</p>
                          </div>
                        </Popup>
                      </Circle>
                    )
                  })}

                  {/* 11 Road Segments (Polylines) */}
                  {simulationData?.roads?.map((road) => {
                    const color = getRoadColor(road.status)
                    const isDisrupted = road.status === 'disrupted'
                    const isCaution = road.status === 'caution'
                    return (
                      <Polyline
                        key={road.id}
                        positions={[road.source_coords, road.target_coords]}
                        pathOptions={{
                          color: color,
                          weight: isDisrupted ? 5 : isCaution ? 3.5 : 2.5,
                          dashArray: isCaution ? '6, 6' : undefined,
                          opacity: 0.85,
                        }}
                      >
                        <Popup>
                          <div className="dt-popup">
                            <h4>{road.name}</h4>
                            <p>Class: <strong>{road.road_class}</strong> | Length: <strong>{road.distance_km} km</strong></p>
                            <p>Status: <strong style={{ color }}>{road.status.toUpperCase()}</strong> ({road.passability_pct}% passability)</p>
                            <p className="popup-reason">{road.reason}</p>
                          </div>
                        </Popup>
                      </Polyline>
                    )
                  })}

                  {/* 15 Infrastructure Assets (Markers) */}
                  {simulationData?.infrastructure?.map((asset) => {
                    const isSelected = asset.id === selectedAssetId
                    return (
                      <Marker
                        key={asset.id}
                        position={[asset.latitude, asset.longitude]}
                        icon={createAssetMarkerIcon(asset, isSelected)}
                        eventHandlers={{
                          click: () => setSelectedAssetId(asset.id),
                        }}
                      >
                        <Popup>
                          <div className="dt-popup">
                            <h4>{getAssetIconSymbol(asset.category)} {asset.name}</h4>
                            <p>Category: <strong>{asset.category.toUpperCase()}</strong> | Zone: <strong>{asset.zone_id}</strong></p>
                            <p>Status: <strong style={{ color: getAssetStatusColor(asset.status) }}>{asset.status.toUpperCase()}</strong></p>
                            <p>Effective Capacity: <strong>{asset.effective_capacity}</strong> / {asset.base_capacity}</p>
                            <p className="popup-desc">{asset.status_description}</p>
                          </div>
                        </Popup>
                      </Marker>
                    )
                  })}
                </MapContainer>
              )}
            </div>
          </section>

          {/* Right Column: Asset Details & Cascade Inspector */}
          <aside className="dt-details-panel" aria-label="Infrastructure Cascade Inspector">
            <div className="inspector-tabs">
              <button
                type="button"
                className={`tab-btn ${activeInspectorTab === 'assets' ? 'active' : ''}`}
                onClick={() => setActiveInspectorTab('assets')}
              >
                Assets ({simulationData?.infrastructure?.length || 0})
              </button>
              <button
                type="button"
                className={`tab-btn ${activeInspectorTab === 'roads' ? 'active' : ''}`}
                onClick={() => setActiveInspectorTab('roads')}
              >
                Roads ({simulationData?.roads?.length || 0})
              </button>
              <button
                type="button"
                className={`tab-btn ${activeInspectorTab === 'zones' ? 'active' : ''}`}
                onClick={() => setActiveInspectorTab('zones')}
              >
                Sectors (8)
              </button>
            </div>

            {/* Tab 1: Critical Assets */}
            {activeInspectorTab === 'assets' && (
              <div className="inspector-content">
                {selectedAsset && (
                  <div className="selected-asset-card">
                    <div className="asset-header">
                      <div>
                        <span className="asset-id">{selectedAsset.id} • {selectedAsset.zone_id}</span>
                        <h3 className="asset-title">{getAssetIconSymbol(selectedAsset.category)} {selectedAsset.name}</h3>
                      </div>
                      <span
                        className="status-pill"
                        style={{
                          background: `${getAssetStatusColor(selectedAsset.status)}22`,
                          color: getAssetStatusColor(selectedAsset.status),
                          borderColor: getAssetStatusColor(selectedAsset.status),
                        }}
                      >
                        {selectedAsset.status.replace('_', ' ')}
                      </span>
                    </div>

                    <div className="asset-capacity-meter">
                      <div className="cap-label-row">
                        <span>Operational Capacity</span>
                        <strong>{selectedAsset.effective_capacity} / {selectedAsset.base_capacity}</strong>
                      </div>
                      <div className="cap-track">
                        <div
                          className="cap-fill"
                          style={{
                            width: `${Math.round((selectedAsset.effective_capacity / (selectedAsset.base_capacity || 1)) * 100)}%`,
                            backgroundColor: getAssetStatusColor(selectedAsset.status),
                          }}
                        />
                      </div>
                    </div>

                    <div className="asset-status-desc-box">
                      <span className="box-title">Simulated Operational State</span>
                      <p className="box-text">{selectedAsset.status_description}</p>
                    </div>
                  </div>
                )}

                <div className="assets-scroll-list">
                  <span className="list-heading">All Infrastructure Assets</span>
                  {simulationData?.infrastructure?.map((a) => {
                    const isSelected = a.id === selectedAssetId
                    return (
                      <button
                        key={a.id}
                        type="button"
                        className={`asset-list-item ${isSelected ? 'is-selected' : ''}`}
                        onClick={() => setSelectedAssetId(a.id)}
                      >
                        <span className="item-icon">{getAssetIconSymbol(a.category)}</span>
                        <div className="item-info">
                          <span className="item-name">{a.name}</span>
                          <span className="item-zone">{a.zone_id} • Elev: {a.elevation_m}m</span>
                        </div>
                        <span
                          className="item-status"
                          style={{ color: getAssetStatusColor(a.status) }}
                        >
                          {a.status.replace('_', ' ')}
                        </span>
                      </button>
                    )
                  })}
                </div>
              </div>
            )}

            {/* Tab 2: Road Corridors */}
            {activeInspectorTab === 'roads' && (
              <div className="inspector-content">
                <span className="list-heading">Simulated Road Segments (11)</span>
                <div className="roads-scroll-list">
                  {simulationData?.roads?.map((r) => (
                    <div key={r.id} className="road-list-item">
                      <div className="road-header-row">
                        <span className="road-name">{r.name}</span>
                        <span className="road-status" style={{ color: getRoadColor(r.status) }}>
                          {r.status.toUpperCase()} ({r.passability_pct}%)
                        </span>
                      </div>
                      <div className="road-meta-row">
                        <span>{r.source_zone_id} ➔ {r.target_zone_id}</span>
                        <span>{r.distance_km} km • Avg Risk: {r.average_risk}</span>
                      </div>
                      <p className="road-reason-text">{r.reason}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Tab 3: Zone Sector Impacts */}
            {activeInspectorTab === 'zones' && (
              <div className="inspector-content">
                <span className="list-heading">Basin Sector Exposure</span>
                <div className="zones-scroll-list">
                  {simulationData?.zones?.map((z) => (
                    <div key={z.id} className="zone-impact-item">
                      <div className="zone-impact-header">
                        <span className="zone-name">{z.name}</span>
                        <span className="zone-score" style={{ color: getRiskColor(z.simulated_risk) }}>
                          {z.simulated_risk} ({z.severity})
                        </span>
                      </div>
                      <div className="zone-impact-details">
                        <span>Elevation: {z.elevation_m}m</span>
                        <span>Pop: {z.population_density?.toLocaleString()}</span>
                        <span>Runoff: {Math.round(z.impervious_ratio * 100)}%</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </aside>
        </div>

        {/* Save Scenario Modal */}
        {showSaveModal && (
          <div className="dt-modal-backdrop" role="dialog" aria-modal="true">
            <div className="dt-modal-card">
              <div className="modal-header">
                <h3>Save Digital Twin Simulation Scenario</h3>
                <button
                  type="button"
                  className="modal-close"
                  onClick={() => setShowSaveModal(false)}
                >
                  ✕
                </button>
              </div>

              <form onSubmit={handleSaveScenarioSubmit}>
                <div className="form-group">
                  <label htmlFor="scenario-name-input">Scenario Name *</label>
                  <input
                    id="scenario-name-input"
                    type="text"
                    required
                    placeholder="e.g. 100-Year Cloudburst Stress Test"
                    value={scenarioNameInput}
                    onChange={(e) => setScenarioNameInput(e.target.value)}
                    className="modal-text-input"
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="scenario-desc-input">Description / Assumptions</label>
                  <textarea
                    id="scenario-desc-input"
                    rows={3}
                    placeholder="Notes on flood wall integrity, pump failure, or casualty evacuation routing..."
                    value={scenarioDescInput}
                    onChange={(e) => setScenarioDescInput(e.target.value)}
                    className="modal-textarea"
                  />
                </div>

                <div className="modal-summary-preview">
                  <span>Current Parameters:</span>
                  <strong>Rain: {rainfall}mm/h • Water: {waterLevel}m • Drainage: {drainage}% • Diffusion: {diffusionSteps}</strong>
                </div>

                <div className="modal-actions">
                  <button
                    type="button"
                    className="btn-cancel"
                    onClick={() => setShowSaveModal(false)}
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="btn-confirm-save"
                    disabled={saving || !scenarioNameInput.trim()}
                  >
                    {saving ? 'Saving...' : 'Save Scenario'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
