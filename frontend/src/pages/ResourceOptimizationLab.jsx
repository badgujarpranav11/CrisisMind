import { useEffect, useState, useMemo } from 'react'
import { MapContainer, TileLayer, Circle, Marker, Popup, useMap } from 'react-leaflet'
import { divIcon } from 'leaflet'
import 'leaflet/dist/leaflet.css'
import Navbar from '../components/Navbar.jsx'
import { optimizeEmergencyResources } from '../services/apiService.js'
import './ResourceOptimizationLab.css'

const DEMO_CENTER = [18.518, 73.885]
const DEMO_ZOOM = 13

function getRiskColor(score) {
  if (score >= 80) return '#f85149' // Critical
  if (score >= 60) return '#db6d28' // High
  if (score >= 30) return '#d29922' // Moderate
  return '#2ea043' // Low
}

function createHubIcon(hub) {
  const iconSymbol = hub.id === 'HUB_RIVER' ? '🚤' : hub.id === 'HUB_HIGHLAND' ? '📦' : '🚒'
  return divIcon({
    className: 'resource-hub-marker-wrap',
    html: `
      <div class="resource-hub-node">
        <span class="hub-icon">${iconSymbol}</span>
      </div>
    `,
    iconSize: [36, 36],
    iconAnchor: [18, 18],
    popupAnchor: [0, -18],
  })
}

function createZoneAllocationBadge(zoneAlloc, isSelected) {
  const boats = zoneAlloc.allocated.rescue_boats
  const ambulances = zoneAlloc.allocated.ambulances
  const teams = zoneAlloc.allocated.rescue_teams
  const total = boats + ambulances + teams

  return divIcon({
    className: `zone-allocation-badge-wrap${isSelected ? ' is-selected' : ''}`,
    html: `
      <div class="zone-allocation-badge">
        <span class="alloc-total">${total}</span>
        <div class="alloc-breakdown">
          ${boats > 0 ? `<span class="pill-boat">🚤${boats}</span>` : ''}
          ${ambulances > 0 ? `<span class="pill-amb">🚑${ambulances}</span>` : ''}
          ${teams > 0 ? `<span class="pill-team">👥${teams}</span>` : ''}
        </div>
      </div>
    `,
    iconSize: [70, 44],
    iconAnchor: [35, 22],
    popupAnchor: [0, -22],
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
    name: 'Monsoon Alert Load',
    rainfall: 45,
    waterLevel: 1.2,
    drainage: 70,
    diffusion: 1,
  },
  {
    name: 'Flash River Surge Crisis',
    rainfall: 85,
    waterLevel: 2.6,
    drainage: 45,
    diffusion: 3,
  },
  {
    name: 'Catastrophic Inundation',
    rainfall: 130,
    waterLevel: 3.8,
    drainage: 25,
    diffusion: 4,
  },
  {
    name: 'Dry Weather Baseline',
    rainfall: 10,
    waterLevel: 0.2,
    drainage: 95,
    diffusion: 0,
  },
]

export default function ResourceOptimizationLab() {
  const [optimizationData, setOptimizationData] = useState(null)
  const [selectedZoneId, setSelectedZoneId] = useState('ZONE_RIV_01')
  const [activeStrategyView, setActiveStrategyView] = useState('optimized') // 'optimized' | 'baseline'
  const [loading, setLoading] = useState(true)
  const [optimizing, setOptimizing] = useState(false)
  const [error, setError] = useState(null)

  // Simulation parameters
  const [rainfall, setRainfall] = useState(65)
  const [waterLevel, setWaterLevel] = useState(1.9)
  const [drainage, setDrainage] = useState(55)
  const [diffusionSteps, setDiffusionSteps] = useState(2)

  // Initial load
  useEffect(() => {
    async function loadInitial() {
      try {
        setLoading(true)
        setError(null)
        const result = await optimizeEmergencyResources({
          rainfall_mm_per_hour: 65,
          water_level_meters: 1.9,
          drainage_efficiency_pct: 55,
          diffusion_iterations: 2,
        })
        setOptimizationData(result)
        if (result.zones_demand?.length > 0) {
          setSelectedZoneId(result.zones_demand[0].zone_id)
        }
      } catch (err) {
        setError(err.message || 'Failed to load Resource Optimization engine.')
      } finally {
        setLoading(false)
      }
    }
    loadInitial()
  }, [])

  async function handleRunOptimization() {
    try {
      setOptimizing(true)
      setError(null)
      const result = await optimizeEmergencyResources({
        rainfall_mm_per_hour: Number(rainfall),
        water_level_meters: Number(waterLevel),
        drainage_efficiency_pct: Number(drainage),
        diffusion_iterations: Number(diffusionSteps),
      })
      setOptimizationData(result)
    } catch (err) {
      setError(err.message || 'Resource optimization run failed.')
    } finally {
      setOptimizing(false)
    }
  }

  function handleApplyPreset(preset) {
    setRainfall(preset.rainfall)
    setWaterLevel(preset.waterLevel)
    setDrainage(preset.drainage)
    setDiffusionSteps(preset.diffusion)
  }

  function handleReset() {
    setRainfall(45)
    setWaterLevel(1.2)
    setDrainage(70)
    setDiffusionSteps(1)
  }

  const selectedZoneData = useMemo(() => {
    if (!optimizationData?.zones_demand) return null
    const demandObj = optimizationData.zones_demand.find((z) => z.zone_id === selectedZoneId)
    const optAlloc = optimizationData.optimized_strategy.allocations.find((a) => a.zone_id === selectedZoneId)
    const baseAlloc = optimizationData.baseline_strategy.allocations.find((a) => a.zone_id === selectedZoneId)
    return {
      demand: demandObj,
      optimized: optAlloc,
      baseline: baseAlloc,
    }
  }, [optimizationData, selectedZoneId])

  const activeStrategy = useMemo(() => {
    if (!optimizationData) return null
    return activeStrategyView === 'optimized'
      ? optimizationData.optimized_strategy
      : optimizationData.baseline_strategy
  }, [optimizationData, activeStrategyView])

  return (
    <div className="resource-optimizer-page">
      <Navbar />

      <main className="ro-container">
        {/* Educational Disclaimer Banner */}
        <section className="ro-disclaimer-banner" role="region" aria-label="Educational Disclaimer">
          <div className="disclaimer-badge">SIMULATED RESOURCE ALLOCATION</div>
          <p className="disclaimer-text">
            <strong>NOT AN OPERATIONAL DISPATCH OR VERIFIED RESCUE ROUTE.</strong> Multi-objective priority knapsack and bipartite matching simulation designed for research and Avishkar competition evaluation.
          </p>
        </section>

        {/* Header */}
        <header className="ro-header">
          <div className="header-titles">
            <span className="subtitle-tag">CRISISMIND 2.0 • AI DISPATCH SANDBOX</span>
            <h1 className="main-title">AI Resource Optimization & Dispatch</h1>
            <p className="description">
              Compare naive population-proportional allocation against constrained multi-objective optimization balancing risk priority, road passability, and specialized vehicle suitability.
            </p>
          </div>

          <div className="strategy-toggle-box">
            <span className="toggle-label">Active Strategy View:</span>
            <div className="toggle-buttons">
              <button
                type="button"
                className={`btn-toggle-strat ${activeStrategyView === 'optimized' ? 'active-opt' : ''}`}
                onClick={() => setActiveStrategyView('optimized')}
              >
                ✨ AI Constrained Optimization
              </button>
              <button
                type="button"
                className={`btn-toggle-strat ${activeStrategyView === 'baseline' ? 'active-base' : ''}`}
                onClick={() => setActiveStrategyView('baseline')}
              >
                📊 Baseline Naive Strategy
              </button>
            </div>
          </div>
        </header>

        {error && (
          <div className="ro-error-alert" role="alert">
            <span className="error-icon" aria-hidden="true">⚠️</span>
            <div className="error-msg">{error}</div>
            <button
              type="button"
              className="btn-retry"
              onClick={handleRunOptimization}
            >
              Retry
            </button>
          </div>
        )}

        {/* Quick Presets Strip */}
        <div className="ro-presets-strip">
          <span className="presets-label">Quick Scenario Presets:</span>
          {PRESET_SCENARIOS.map((p) => (
            <button
              key={p.name}
              type="button"
              className="ro-preset-pill"
              onClick={() => handleApplyPreset(p)}
            >
              {p.name}
            </button>
          ))}
        </div>

        {/* Top 4 Summary KPI Cards with Comparisons */}
        {optimizationData?.comparison && (
          <section className="ro-kpi-grid" aria-label="Comparative KPI Metrics">
            <div className="ro-kpi-card">
              <span className="kpi-label">Demand Coverage Gain</span>
              <div className="kpi-value-row">
                <span className="kpi-num color-boost">
                  +{optimizationData.comparison.coverage_improvement_pct}%
                </span>
                <span className="kpi-unit">Coverage</span>
              </div>
              <span className="kpi-subtext">
                AI: {optimizationData.optimized_strategy.demand_coverage_pct}% vs Baseline: {optimizationData.baseline_strategy.demand_coverage_pct}%
              </span>
            </div>

            <div className="ro-kpi-card">
              <span className="kpi-label">Transit Cost Reduction</span>
              <div className="kpi-value-row">
                <span className="kpi-num color-saved">
                  -{optimizationData.comparison.travel_km_saved} km
                </span>
                <span className="kpi-unit">Detour Delay</span>
              </div>
              <span className="kpi-subtext">
                Avoids flooded roads & bridges leading to lowlands
              </span>
            </div>

            <div className="ro-kpi-card">
              <span className="kpi-label">Unmet Critical Demand</span>
              <div className="kpi-value-row">
                <span className="kpi-num color-unmet">
                  {Object.values(optimizationData.optimized_strategy.unmet_demand).reduce((a, b) => a + b, 0)}
                </span>
                <span className="kpi-unit">Units</span>
              </div>
              <span className="kpi-subtext">
                Down from {Object.values(optimizationData.baseline_strategy.unmet_demand).reduce((a, b) => a + b, 0)} in baseline allocation
              </span>
            </div>

            <div className="ro-kpi-card">
              <span className="kpi-label">Safe Shelter Placement</span>
              <div className="kpi-value-row">
                <span className="kpi-num color-shelter">
                  {optimizationData.optimized_strategy.shelter_coverage_pct}%
                </span>
                <span className="kpi-unit">Evacuee Placed</span>
              </div>
              <span className="kpi-subtext">
                100% placed into verified dry non-flooded facilities
              </span>
            </div>
          </section>
        )}

        {/* Main Work Area: Left Sliders, Center Map, Right Comparison */}
        <div className="ro-work-layout">
          {/* Controls Aside */}
          <aside className="ro-controls-panel" aria-label="Simulation Environmental Sliders">
            <h2 className="panel-title">Environmental Drivers</h2>
            <p className="panel-desc">Modify surge conditions to see dynamic resource demand recalculate.</p>

            <div className="slider-group">
              <div className="slider-header">
                <label htmlFor="ro-rainfall">Rainfall Intensity</label>
                <span className="slider-val">{rainfall} mm/h</span>
              </div>
              <input
                id="ro-rainfall"
                type="range"
                min="0"
                max="200"
                step="5"
                value={rainfall}
                onChange={(e) => setRainfall(Number(e.target.value))}
                className="ro-range"
              />
              <span className="slider-hint">Drives flash runoff load and casualty estimates</span>
            </div>

            <div className="slider-group">
              <div className="slider-header">
                <label htmlFor="ro-water-level">River Water Surge</label>
                <span className="slider-val">{waterLevel.toFixed(1)} m</span>
              </div>
              <input
                id="ro-water-level"
                type="range"
                min="0"
                max="5.0"
                step="0.1"
                value={waterLevel}
                onChange={(e) => setWaterLevel(Number(e.target.value))}
                className="ro-range"
              />
              <span className="slider-hint">Controls bridge overtopping and rescue boat demand</span>
            </div>

            <div className="slider-group">
              <div className="slider-header">
                <label htmlFor="ro-drainage">Drainage Capacity</label>
                <span className="slider-val">{drainage}%</span>
              </div>
              <input
                id="ro-drainage"
                type="range"
                min="0"
                max="100"
                step="5"
                value={drainage}
                onChange={(e) => setDrainage(Number(e.target.value))}
                className="ro-range"
              />
              <span className="slider-hint">Pumping station clearance efficiency</span>
            </div>

            <div className="slider-group">
              <div className="slider-header">
                <label htmlFor="ro-diffusion">Diffusion Steps</label>
                <span className="slider-val">{diffusionSteps} Steps</span>
              </div>
              <input
                id="ro-diffusion"
                type="range"
                min="0"
                max="5"
                step="1"
                value={diffusionSteps}
                onChange={(e) => setDiffusionSteps(Number(e.target.value))}
                className="ro-range"
              />
              <span className="slider-hint">Downhill spillover into adjacent sectors</span>
            </div>

            <div className="ro-actions-row">
              <button
                type="button"
                className="btn-run-ro"
                disabled={optimizing || loading}
                onClick={handleRunOptimization}
              >
                {optimizing ? 'Calculating Allocation...' : 'Run Optimization'}
              </button>
              <button
                type="button"
                className="btn-reset-ro"
                disabled={optimizing}
                onClick={handleReset}
              >
                Reset
              </button>
            </div>

            {/* Total Resource Pool Utilization Bar */}
            {optimizationData?.resource_pool && (
              <div className="ro-pool-summary-box">
                <span className="pool-title">Stockpile Utilization ({activeStrategyView.toUpperCase()})</span>
                <div className="pool-items">
                  <div className="pool-row">
                    <span>Rescue Boats (Cap: {optimizationData.resource_pool.rescue_boats})</span>
                    <strong>{activeStrategy?.total_allocated.rescue_boats} ({activeStrategy?.utilization.rescue_boats_pct}%)</strong>
                  </div>
                  <div className="pool-row">
                    <span>Ambulances (Cap: {optimizationData.resource_pool.ambulances})</span>
                    <strong>{activeStrategy?.total_allocated.ambulances} ({activeStrategy?.utilization.ambulances_pct}%)</strong>
                  </div>
                  <div className="pool-row">
                    <span>Rescue Teams (Cap: {optimizationData.resource_pool.rescue_teams})</span>
                    <strong>{activeStrategy?.total_allocated.rescue_teams} ({activeStrategy?.utilization.rescue_teams_pct}%)</strong>
                  </div>
                  <div className="pool-row">
                    <span>Supply Units (Cap: {optimizationData.resource_pool.supply_units})</span>
                    <strong>{activeStrategy?.total_allocated.supply_units} ({activeStrategy?.utilization.supply_units_pct}%)</strong>
                  </div>
                </div>
              </div>
            )}
          </aside>

          {/* Interactive Leaflet Map */}
          <section className="ro-map-card" aria-label="Geospatial Resource Dispatch Map">
            <div className="ro-map-toolbar">
              <div className="ro-map-legend">
                <span className="legend-tag"><span className="legend-dot color-low" /> Low Risk</span>
                <span className="legend-tag"><span className="legend-dot color-moderate" /> Moderate</span>
                <span className="legend-tag"><span className="legend-dot color-high" /> High</span>
                <span className="legend-tag"><span className="legend-dot color-critical" /> Critical</span>
                <span className="legend-divider">|</span>
                <span className="legend-tag">🚒 EMS Hub</span>
                <span className="legend-tag">🚤 Boat Base</span>
                <span className="legend-tag">📦 Highland Base</span>
              </div>
              <span className="map-hint">Click zone badge to inspect demand vs allocation</span>
            </div>

            <div className="ro-map-wrapper">
              {loading ? (
                <div className="ro-map-loading">
                  <div className="spinner" />
                  <span>Loading Dispatch Map...</span>
                </div>
              ) : (
                <MapContainer
                  center={DEMO_CENTER}
                  zoom={DEMO_ZOOM}
                  scrollWheelZoom={false}
                  className="ro-leaflet-canvas"
                >
                  <TileLayer
                    attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                    url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                  />
                  <MapRecenter coords={DEMO_CENTER} />

                  {/* 8 Zones Overlay Circles */}
                  {optimizationData?.zones_demand?.map((zd) => {
                    const color = getRiskColor(zd.simulated_risk)
                    const isSelected = zd.zone_id === selectedZoneId
                    const zoneAlloc = activeStrategy?.allocations.find((a) => a.zone_id === zd.zone_id)
                    const zoneMeta = zd

                    return (
                      <div key={zd.zone_id}>
                        <Circle
                          center={[
                            zoneMeta.zone_id === 'ZONE_RIV_01' ? 18.5285 :
                            zoneMeta.zone_id === 'ZONE_OLD_02' ? 18.5167 :
                            zoneMeta.zone_id === 'ZONE_BRG_03' ? 18.5362 :
                            zoneMeta.zone_id === 'ZONE_TECH_04' ? 18.5510 :
                            zoneMeta.zone_id === 'ZONE_SUB_05' ? 18.4980 :
                            zoneMeta.zone_id === 'ZONE_IND_06' ? 18.5190 :
                            zoneMeta.zone_id === 'ZONE_CNL_07' ? 18.5020 : 18.4750,
                            zoneMeta.zone_id === 'ZONE_RIV_01' ? 73.8742 :
                            zoneMeta.zone_id === 'ZONE_OLD_02' ? 73.8562 :
                            zoneMeta.zone_id === 'ZONE_BRG_03' ? 73.8821 :
                            zoneMeta.zone_id === 'ZONE_TECH_04' ? 73.9350 :
                            zoneMeta.zone_id === 'ZONE_SUB_05' ? 73.8340 :
                            zoneMeta.zone_id === 'ZONE_IND_06' ? 73.9280 :
                            zoneMeta.zone_id === 'ZONE_CNL_07' ? 73.8950 : 73.8500,
                          ]}
                          radius={650}
                          pathOptions={{
                            color: color,
                            fillColor: color,
                            fillOpacity: isSelected ? 0.38 : 0.18,
                            weight: isSelected ? 3 : 1.5,
                          }}
                          eventHandlers={{
                            click: () => setSelectedZoneId(zd.zone_id),
                          }}
                        >
                          <Popup>
                            <div className="ro-popup">
                              <h4>{zd.zone_name}</h4>
                              <p>Risk: <strong>{zd.simulated_risk}</strong> | Priority: <strong>{zd.priority_score}</strong></p>
                              <p>Exposed Pop: <strong>{zd.exposed_population.toLocaleString()}</strong></p>
                              <div className="popup-alloc-row">
                                <span>Allocated ({activeStrategyView}):</span>
                                <strong>🚤 {zoneAlloc?.allocated.rescue_boats || 0} | 🚑 {zoneAlloc?.allocated.ambulances || 0} | 👥 {zoneAlloc?.allocated.rescue_teams || 0}</strong>
                              </div>
                            </div>
                          </Popup>
                        </Circle>

                        {/* Zone Allocation Badge Marker */}
                        {zoneAlloc && (
                          <Marker
                            position={[
                              zoneMeta.zone_id === 'ZONE_RIV_01' ? 18.5285 :
                              zoneMeta.zone_id === 'ZONE_OLD_02' ? 18.5167 :
                              zoneMeta.zone_id === 'ZONE_BRG_03' ? 18.5362 :
                              zoneMeta.zone_id === 'ZONE_TECH_04' ? 18.5510 :
                              zoneMeta.zone_id === 'ZONE_SUB_05' ? 18.4980 :
                              zoneMeta.zone_id === 'ZONE_IND_06' ? 18.5190 :
                              zoneMeta.zone_id === 'ZONE_CNL_07' ? 18.5020 : 18.4750,
                              zoneMeta.zone_id === 'ZONE_RIV_01' ? 73.8742 :
                              zoneMeta.zone_id === 'ZONE_OLD_02' ? 73.8562 :
                              zoneMeta.zone_id === 'ZONE_BRG_03' ? 73.8821 :
                              zoneMeta.zone_id === 'ZONE_TECH_04' ? 73.9350 :
                              zoneMeta.zone_id === 'ZONE_SUB_05' ? 73.8340 :
                              zoneMeta.zone_id === 'ZONE_IND_06' ? 73.9280 :
                              zoneMeta.zone_id === 'ZONE_CNL_07' ? 73.8950 : 73.8500,
                            ]}
                            icon={createZoneAllocationBadge(zoneAlloc, isSelected)}
                            eventHandlers={{
                              click: () => setSelectedZoneId(zd.zone_id),
                            }}
                          />
                        )}
                      </div>
                    )
                  })}

                  {/* 3 Dispatch Staging Hubs */}
                  {optimizationData?.hubs?.map((hub) => (
                    <Marker
                      key={hub.id}
                      position={[hub.latitude, hub.longitude]}
                      icon={createHubIcon(hub)}
                    >
                      <Popup>
                        <div className="ro-popup">
                          <h4>🏢 {hub.name}</h4>
                          <p>Staging: <strong>{hub.primary_assets.join(', ')}</strong></p>
                          <p>Zone: <strong>{hub.zone_id}</strong></p>
                        </div>
                      </Popup>
                    </Marker>
                  ))}
                </MapContainer>
              )}
            </div>
          </section>

          {/* Right Column: Comparative Zone Details & Demand Deficit */}
          <aside className="ro-details-panel" aria-label="Zone Allocation Inspector">
            {selectedZoneData ? (
              <div className="zone-details-card">
                <div className="zone-card-header">
                  <div>
                    <span className="zone-code">{selectedZoneData.demand.zone_id}</span>
                    <h3 className="zone-title">{selectedZoneData.demand.zone_name}</h3>
                  </div>
                  <div className="priority-badge">
                    <span>Priority:</span>
                    <strong>{selectedZoneData.demand.priority_score}</strong>
                  </div>
                </div>

                <div className="zone-metrics-strip">
                  <span>Risk: <strong>{selectedZoneData.demand.simulated_risk}</strong></span>
                  <span>Exposed: <strong>{selectedZoneData.demand.exposed_population.toLocaleString()}</strong></span>
                  <span>Elev: <strong>{selectedZoneData.demand.elevation_m}m</strong></span>
                </div>

                {/* Side by Side Comparison for this Zone */}
                <div className="zone-alloc-comparison-table">
                  <div className="alloc-col-header">
                    <span>Resource</span>
                    <span>Demand</span>
                    <span className="header-base">Baseline</span>
                    <span className="header-opt">AI Optimized</span>
                  </div>

                  <div className="alloc-row">
                    <span>🚤 Rescue Boats</span>
                    <strong>{selectedZoneData.demand.demand.rescue_boats}</strong>
                    <span className="val-base">{selectedZoneData.baseline?.allocated.rescue_boats}</span>
                    <span className="val-opt">{selectedZoneData.optimized?.allocated.rescue_boats}</span>
                  </div>

                  <div className="alloc-row">
                    <span>🚑 Ambulances</span>
                    <strong>{selectedZoneData.demand.demand.ambulances}</strong>
                    <span className="val-base">{selectedZoneData.baseline?.allocated.ambulances}</span>
                    <span className="val-opt">{selectedZoneData.optimized?.allocated.ambulances}</span>
                  </div>

                  <div className="alloc-row">
                    <span>👥 Rescue Teams</span>
                    <strong>{selectedZoneData.demand.demand.rescue_teams}</strong>
                    <span className="val-base">{selectedZoneData.baseline?.allocated.rescue_teams}</span>
                    <span className="val-opt">{selectedZoneData.optimized?.allocated.rescue_teams}</span>
                  </div>

                  <div className="alloc-row">
                    <span>📦 Supply Units</span>
                    <strong>{selectedZoneData.demand.demand.supply_units}</strong>
                    <span className="val-base">{selectedZoneData.baseline?.allocated.supply_units}</span>
                    <span className="val-opt">{selectedZoneData.optimized?.allocated.supply_units}</span>
                  </div>

                  <div className="alloc-row">
                    <span>⛺ Shelter Beds</span>
                    <strong>{selectedZoneData.demand.demand.shelter_capacity.toLocaleString()}</strong>
                    <span className="val-base">{selectedZoneData.baseline?.allocated.shelter_capacity.toLocaleString()}</span>
                    <span className="val-opt">{selectedZoneData.optimized?.allocated.shelter_capacity.toLocaleString()}</span>
                  </div>
                </div>

                <div className="travel-cost-box">
                  <span className="tc-title">Simulated Dispatch Travel Cost</span>
                  <div className="tc-row">
                    <span>Baseline Transit (Road Disrupted):</span>
                    <strong>{selectedZoneData.baseline?.simulated_travel_km} km</strong>
                  </div>
                  <div className="tc-row">
                    <span>Optimized Detour (Multi-Hub Routing):</span>
                    <strong className="text-green">{selectedZoneData.optimized?.simulated_travel_km} km</strong>
                  </div>
                </div>
              </div>
            ) : (
              <div className="empty-ro-state">
                <p>Select a zone circle or allocation badge on the map to inspect allocation details.</p>
              </div>
            )}

            {/* Strategy Benchmark Summary Card */}
            {optimizationData?.comparison && (
              <div className="benchmark-card">
                <span className="bench-title">Algorithm Evaluation</span>
                <p className="bench-text">{optimizationData.comparison.summary_statement}</p>
                <div className="bench-pills">
                  <span className="pill-metric">Total Transit: {activeStrategy?.total_simulated_travel_km} km</span>
                  <span className="pill-metric">Overall Coverage: {activeStrategy?.demand_coverage_pct}%</span>
                </div>
              </div>
            )}
          </aside>
        </div>

        {/* All Sectors Comparative Table */}
        <section className="ro-table-section" aria-label="Comparative Zone Allocations">
          <div className="table-header">
            <h3>Full Sector Dispatch Breakdown (8 Zones)</h3>
            <span className="table-sub">Click any row to focus zone on map</span>
          </div>

          <div className="table-wrapper">
            <table className="ro-table">
              <thead>
                <tr>
                  <th>Zone ID</th>
                  <th>Sector Name</th>
                  <th>Priority</th>
                  <th>Exposed Pop</th>
                  <th>Boats (Opt / Base)</th>
                  <th>Ambulance (Opt / Base)</th>
                  <th>Teams (Opt / Base)</th>
                  <th>Supplies (Opt / Base)</th>
                  <th>Shelter Allocated</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {optimizationData?.zones_demand?.map((zd) => {
                  const isSelected = zd.zone_id === selectedZoneId
                  const opt = optimizationData.optimized_strategy.allocations.find((a) => a.zone_id === zd.zone_id)
                  const base = optimizationData.baseline_strategy.allocations.find((a) => a.zone_id === zd.zone_id)

                  return (
                    <tr
                      key={zd.zone_id}
                      className={isSelected ? 'selected-row' : ''}
                      onClick={() => setSelectedZoneId(zd.zone_id)}
                    >
                      <td className="zone-id-cell">{zd.zone_id}</td>
                      <td className="zone-name-cell">{zd.zone_name}</td>
                      <td><strong>{zd.priority_score}</strong></td>
                      <td>{zd.exposed_population.toLocaleString()}</td>
                      <td>
                        <span className="opt-highlight">{opt?.allocated.rescue_boats}</span> / <span className="base-sub">{base?.allocated.rescue_boats}</span>
                      </td>
                      <td>
                        <span className="opt-highlight">{opt?.allocated.ambulances}</span> / <span className="base-sub">{base?.allocated.ambulances}</span>
                      </td>
                      <td>
                        <span className="opt-highlight">{opt?.allocated.rescue_teams}</span> / <span className="base-sub">{base?.allocated.rescue_teams}</span>
                      </td>
                      <td>
                        <span className="opt-highlight">{opt?.allocated.supply_units}</span> / <span className="base-sub">{base?.allocated.supply_units}</span>
                      </td>
                      <td>{opt?.allocated.shelter_capacity.toLocaleString()} beds</td>
                      <td>
                        <button
                          type="button"
                          className="btn-inspect-ro"
                          onClick={(e) => {
                            e.stopPropagation()
                            setSelectedZoneId(zd.zone_id)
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
