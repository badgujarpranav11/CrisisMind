import { useCallback, useEffect, useMemo, useState } from 'react'
import { Circle, MapContainer, Marker, Popup, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import { divIcon } from 'leaflet'
import 'leaflet/dist/leaflet.css'
import Navbar from '../components/Navbar.jsx'
import {
  analyzeGeoClusters,
  calculateGeoDistance,
  fetchGeoContext,
  fetchGeoStatus,
  fetchNearbyIncidents,
} from '../services/apiService.js'
import { isAuthenticated } from '../services/authService.js'
import './GeospatialLab.css'

const PRESET_CITIES = [
  { name: 'Pune, Maharashtra', lat: 18.5204, lon: 73.8567 },
  { name: 'Mumbai, Maharashtra', lat: 19.0760, lon: 72.8777 },
  { name: 'Delhi NCR', lat: 28.6139, lon: 77.2090 },
  { name: 'Bengaluru, Karnataka', lat: 12.9716, lon: 77.5946 },
  { name: 'Chennai, Tamil Nadu', lat: 13.0827, lon: 80.2707 },
]

function getSeverityColor(score = 0) {
  const s = Number(score) || 0
  if (s >= 75) return '#dc2626' // critical / high
  if (s >= 50) return '#ea580c' // medium-high
  if (s >= 25) return '#d97706' // moderate
  return '#16a34a' // low
}

function createIncidentMarkerIcon(score, isSelected, privacyMasked) {
  const color = getSeverityColor(score)
  const pulseClass = isSelected ? 'geo-marker--selected' : ''
  const fuzzedClass = privacyMasked ? 'geo-marker--fuzzed' : ''
  return divIcon({
    className: 'geo-marker-wrapper',
    html: `<div class="geo-marker ${pulseClass} ${fuzzedClass}" style="background-color: ${color};">
             <span class="geo-marker-score">${Math.round(score)}</span>
           </div>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
    popupAnchor: [0, -14],
  })
}

function createFacilityMarkerIcon(type) {
  let iconSymbol = '🏥'
  let bg = '#0284c7'
  if (type === 'fire_station') {
    iconSymbol = '🚒'
    bg = '#b91c1c'
  } else if (type === 'shelter') {
    iconSymbol = '⛺'
    bg = '#059669'
  } else if (type === 'police') {
    iconSymbol = '🚓'
    bg = '#4f46e5'
  }
  return divIcon({
    className: 'geo-facility-marker-wrapper',
    html: `<div class="geo-facility-marker" style="background-color: ${bg};">${iconSymbol}</div>`,
    iconSize: [26, 26],
    iconAnchor: [13, 13],
    popupAnchor: [0, -13],
  })
}

function createClusterMarkerIcon(count, disaster) {
  return divIcon({
    className: 'geo-cluster-marker-wrapper',
    html: `<div class="geo-cluster-marker">
             <span class="geo-cluster-count">${count}</span>
             <span class="geo-cluster-badge">${(disaster || 'Alert').slice(0, 4)}</span>
           </div>`,
    iconSize: [38, 38],
    iconAnchor: [19, 19],
    popupAnchor: [0, -19],
  })
}

function MapController({ center, zoom }) {
  const map = useMap()
  useEffect(() => {
    map.setView([center.lat, center.lon], zoom)
  }, [center, zoom, map])
  return null
}

function MapClickHandler({ onMapClick }) {
  useMapEvents({
    click(e) {
      onMapClick(e.latlng)
    },
  })
  return null
}

export default function GeospatialLab() {
  const [selectedPreset, setSelectedPreset] = useState(PRESET_CITIES[0].name)
  const [center, setCenter] = useState({ lat: 18.5204, lon: 73.8567 })
  const [radiusKm, setRadiusKm] = useState(15)
  const [zoom] = useState(12)

  // Layers toggle state
  const [showIncidents, setShowIncidents] = useState(true)
  const [showClusters, setShowClusters] = useState(true)
  const [showFacilities, setShowFacilities] = useState(true)
  const [showWeather, setShowWeather] = useState(true)
  const [measuringDistance, setMeasuringDistance] = useState(false)

  // Distance tool state
  const [distancePoints, setDistancePoints] = useState([])
  const [calculatedDistance, setCalculatedDistance] = useState(null)

  // Data states
  const [incidents, setIncidents] = useState([])
  const [clusters, setClusters] = useState([])
  const [facilities, setFacilities] = useState([])
  const [weatherData, setWeatherData] = useState(null)
  const [geoStatus, setGeoStatus] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [selectedItem, setSelectedItem] = useState(null)

  const isResponder = isAuthenticated()

  // Load geospatial data for current center and radius
  const loadGeospatialData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [nearbyRes, contextRes, statusRes] = await Promise.all([
        fetchNearbyIncidents({
          latitude: center.lat,
          longitude: center.lon,
          radiusKm,
          limit: 100,
        }).catch((err) => {
          console.warn('Nearby incidents fetch error:', err)
          return { incidents: [] }
        }),
        fetchGeoContext({
          latitude: center.lat,
          longitude: center.lon,
          radiusKm: Math.min(radiusKm, 5.0),
          includeWeather: true,
        }).catch((err) => {
          console.warn('Geo context fetch error:', err)
          return { facilities: [], weather: null }
        }),
        fetchGeoStatus().catch(() => null),
      ])

      const fetchedIncidents = nearbyRes?.incidents || []
      setIncidents(fetchedIncidents)
      setFacilities(contextRes?.facilities || [])
      setWeatherData(contextRes?.weather || null)
      if (statusRes) setGeoStatus(statusRes)

      // Compute spatial clusters from the real-world incidents
      if (fetchedIncidents.length > 0) {
        const clusterRes = await analyzeGeoClusters(
          fetchedIncidents.map((inc) => ({
            id: inc.id,
            latitude: inc.latitude,
            longitude: inc.longitude,
            location: inc.location,
            disaster: inc.disaster,
            severity: inc.severity,
            crisis_score: inc.crisis_score,
          })),
          Math.max(1.5, Math.min(radiusKm / 5, 5.0))
        ).catch(() => ({ clusters: [] }))
        setClusters(clusterRes?.clusters || [])
      } else {
        setClusters([])
      }
    } catch (err) {
      setError(err.message || 'Failed to load geospatial data.')
    } finally {
      setLoading(false)
    }
  }, [center.lat, center.lon, radiusKm])

  useEffect(() => {
    loadGeospatialData()
  }, [loadGeospatialData])

  function handlePresetChange(e) {
    const cityName = e.target.value
    setSelectedPreset(cityName)
    const preset = PRESET_CITIES.find((c) => c.name === cityName)
    if (preset) {
      setCenter({ lat: preset.lat, lon: preset.lon })
      setSelectedItem(null)
    }
  }

  function handleMapClick(latlng) {
    if (measuringDistance) {
      if (distancePoints.length === 0) {
        setDistancePoints([{ lat: latlng.lat, lon: latlng.lng }])
        setCalculatedDistance(null)
      } else if (distancePoints.length === 1) {
        const pt2 = { lat: latlng.lat, lon: latlng.lng }
        setDistancePoints([distancePoints[0], pt2])
        calculateGeoDistance(
          distancePoints[0].lat,
          distancePoints[0].lon,
          pt2.lat,
          pt2.lon
        ).then(setCalculatedDistance).catch(() => {})
      } else {
        setDistancePoints([{ lat: latlng.lat, lon: latlng.lng }])
        setCalculatedDistance(null)
      }
    } else {
      // Re-center around clicked location
      setCenter({ lat: Number(latlng.lat.toFixed(5)), lon: Number(latlng.lng.toFixed(5)) })
    }
  }

  function resetDistanceTool() {
    setDistancePoints([])
    setCalculatedDistance(null)
    setMeasuringDistance(false)
  }

  const disasterSummary = useMemo(() => {
    const map = {}
    incidents.forEach((i) => {
      const d = i.disaster || 'Other'
      map[d] = (map[d] || 0) + 1
    })
    return Object.entries(map).sort((a, b) => b[1] - a[1])
  }, [incidents])

  return (
    <div className="geospatial-page">
      <Navbar />

      <main className="geospatial-container">
        {/* Research Disclaimer & Separation Notice */}
        <div className="geospatial-disclaimer-banner" role="alert">
          <div className="disclaimer-badge">CRISIS MIND 3.0 GEOSPATIAL INTELLIGENCE</div>
          <div className="disclaimer-content">
            <strong>RESEARCH & DECISION-SUPPORT TELEMETRY:</strong> Map layers show real-world incident coordinates,
            spatial clusters, and OpenStreetMap public infrastructure. This system is an educational decision-support
            prototype and does NOT generate certified evacuation corridors.
            <span className="separation-tag">SEPARATE FROM SYNTHETIC DIGITAL TWIN</span>
          </div>
        </div>

        {/* Toolbar Controls */}
        <section className="geospatial-toolbar">
          <div className="toolbar-group">
            <label htmlFor="city-preset-select" className="toolbar-label">
              Location Preset:
            </label>
            <select
              id="city-preset-select"
              className="toolbar-select"
              value={selectedPreset}
              onChange={handlePresetChange}
            >
              {PRESET_CITIES.map((c) => (
                <option key={c.name} value={c.name}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>

          <div className="toolbar-group">
            <label htmlFor="geo-radius-slider" className="toolbar-label">
              Search Radius: <span className="highlight-val">{radiusKm} km</span>
            </label>
            <input
              id="geo-radius-slider"
              type="range"
              min="1"
              max="50"
              step="1"
              value={radiusKm}
              onChange={(e) => setRadiusKm(Number(e.target.value))}
              className="toolbar-slider"
            />
          </div>

          <div className="toolbar-layers">
            <span className="layer-group-label">Map Layers:</span>
            <button
              type="button"
              className={`layer-btn ${showIncidents ? 'active' : ''}`}
              onClick={() => setShowIncidents(!showIncidents)}
            >
              🚨 Incidents ({incidents.length})
            </button>
            <button
              type="button"
              className={`layer-btn ${showClusters ? 'active' : ''}`}
              onClick={() => setShowClusters(!showClusters)}
            >
              ⭕ Clusters ({clusters.length})
            </button>
            <button
              type="button"
              className={`layer-btn ${showFacilities ? 'active' : ''}`}
              onClick={() => setShowFacilities(!showFacilities)}
            >
              🏥 Facilities ({facilities.length})
            </button>
            <button
              type="button"
              className={`layer-btn ${showWeather ? 'active' : ''}`}
              onClick={() => setShowWeather(!showWeather)}
            >
              🌦 Weather
            </button>
            <button
              type="button"
              className={`layer-btn tool-btn ${measuringDistance ? 'active-tool' : ''}`}
              onClick={() => {
                if (measuringDistance) resetDistanceTool()
                else setMeasuringDistance(true)
              }}
            >
              📏 {measuringDistance ? 'Exit Measuring' : 'Measure Distance'}
            </button>
          </div>

          <button
            type="button"
            className="btn-refresh-geo"
            onClick={loadGeospatialData}
            disabled={loading}
          >
            {loading ? 'Refreshing...' : '🔄 Refresh View'}
          </button>
        </section>

        {measuringDistance && (
          <div className="distance-measuring-banner">
            <span>
              ℹ️ Click two locations on the map to calculate exact Haversine distance.
              {distancePoints.length === 1 && ' (Point 1 set. Click Point 2.)'}
              {distancePoints.length === 2 && ' (Distance calculated below.)'}
            </span>
            <button type="button" className="btn-close-measure" onClick={resetDistanceTool}>
              Clear / Reset
            </button>
          </div>
        )}

        {error && <div className="geo-error-box">⚠️ {error}</div>}

        {/* Main Geospatial Workspace */}
        <div className="geospatial-workspace">
          {/* Map Viewer Canvas */}
          <div className="geo-map-frame">
            <MapContainer
              center={[center.lat, center.lon]}
              zoom={zoom}
              className="geo-leaflet-container"
              scrollWheelZoom={true}
            >
              <TileLayer
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
              />
              <MapController center={center} zoom={zoom} />
              <MapClickHandler
                onMapClick={handleMapClick}
              />

              {/* Radius Circle */}
              <Circle
                center={[center.lat, center.lon]}
                radius={radiusKm * 1000}
                pathOptions={{
                  color: '#38bdf8',
                  fillColor: '#0284c7',
                  fillOpacity: 0.08,
                  dashArray: '4, 4',
                }}
              />

              {/* Real-World Incidents Layer */}
              {showIncidents &&
                incidents.map((inc) => (
                  <Marker
                    key={inc.id}
                    position={[inc.latitude, inc.longitude]}
                    icon={createIncidentMarkerIcon(
                      inc.crisis_score,
                      selectedItem?.id === inc.id,
                      inc.privacy_masked
                    )}
                    eventHandlers={{
                      click: () => setSelectedItem({ type: 'incident', ...inc }),
                    }}
                  >
                    <Popup>
                      <div className="geo-popup">
                        <div className="popup-badge" style={{ backgroundColor: getSeverityColor(inc.crisis_score) }}>
                          {inc.severity?.toUpperCase() || 'EMERGENCY'} • Score: {inc.crisis_score}
                        </div>
                        <h4>{inc.location || 'Incident Location'}</h4>
                        <p>{inc.description?.slice(0, 100)}...</p>
                        <div className="popup-meta">
                          <span>Disaster: <strong>{inc.disaster}</strong></span>
                          {inc.distance_km !== undefined && (
                            <span>Dist: <strong>{inc.distance_km.toFixed(1)} km</strong></span>
                          )}
                        </div>
                        {inc.privacy_masked && (
                          <div className="popup-privacy-tag">
                            🛡 Coordinates fuzzed (~1.1km) for citizen privacy
                          </div>
                        )}
                      </div>
                    </Popup>
                  </Marker>
                ))}

              {/* Spatial Clusters Layer */}
              {showClusters &&
                clusters.map((c) => (
                  <Circle
                    key={c.cluster_id}
                    center={[c.center.latitude, c.center.longitude]}
                    radius={Math.max(c.spread_km * 1000, 300)}
                    pathOptions={{
                      color: '#f59e0b',
                      fillColor: '#d97706',
                      fillOpacity: 0.15,
                    }}
                  >
                    <Marker
                      position={[c.center.latitude, c.center.longitude]}
                      icon={createClusterMarkerIcon(c.incident_count, c.top_disaster)}
                      eventHandlers={{
                        click: () => setSelectedItem({ type: 'cluster', ...c }),
                      }}
                    >
                      <Popup>
                        <div className="geo-popup">
                          <div className="popup-badge" style={{ backgroundColor: '#d97706' }}>
                            CLUSTER: {c.incident_count} Incidents
                          </div>
                          <h4>{c.cluster_id}</h4>
                          <p>Top Threat: <strong>{c.top_disaster}</strong></p>
                          <p>Radius Spread: <strong>{c.spread_km} km</strong></p>
                          <p>Avg Crisis Score: <strong>{c.avg_crisis_score}</strong></p>
                        </div>
                      </Popup>
                    </Marker>
                  </Circle>
                ))}

              {/* Public Infrastructure / Facilities Layer */}
              {showFacilities &&
                facilities.map((fac, idx) => (
                  <Marker
                    key={`${fac.osm_id || idx}`}
                    position={[fac.latitude, fac.longitude]}
                    icon={createFacilityMarkerIcon(fac.type)}
                    eventHandlers={{
                      click: () => setSelectedItem({ type: 'facility', ...fac }),
                    }}
                  >
                    <Popup>
                      <div className="geo-popup">
                        <div className="popup-badge" style={{ backgroundColor: '#0284c7' }}>
                          OSM: {fac.type?.toUpperCase()}
                        </div>
                        <h4>{fac.name}</h4>
                        <p>Distance from center: <strong>{fac.distance_km?.toFixed(2)} km</strong></p>
                        {fac.emergency_capable && (
                          <span className="emergency-badge">✓ Emergency Capable</span>
                        )}
                      </div>
                    </Popup>
                  </Marker>
                ))}

              {/* Distance tool marker clicks */}
              {distancePoints.map((pt, i) => (
                <Marker
                  key={`dist-${i}`}
                  position={[pt.lat, pt.lon]}
                  icon={divIcon({
                    className: 'dist-pin-wrapper',
                    html: `<div class="dist-pin">P${i + 1}</div>`,
                    iconSize: [24, 24],
                  })}
                />
              ))}
            </MapContainer>
          </div>

          {/* Right Information & Telemetry Sidebar */}
          <aside className="geo-sidebar">
            {/* Live Weather Card */}
            {showWeather && (
              <div className="geo-card weather-overlay-card">
                <div className="card-header">
                  <span className="card-title">🌦 Coordinate Weather Telemetry</span>
                  <span className="badge-source">{weatherData?.data_source?.toUpperCase() || 'LIVE'}</span>
                </div>
                {weatherData ? (
                  <div className="weather-grid">
                    <div className="weather-metric">
                      <span className="metric-label">Temp</span>
                      <span className="metric-val">{weatherData.current?.temperature ?? '--'}°C</span>
                    </div>
                    <div className="weather-metric">
                      <span className="metric-label">Condition</span>
                      <span className="metric-val">{weatherData.current?.weather_condition ?? 'Clear'}</span>
                    </div>
                    <div className="weather-metric">
                      <span className="metric-label">Rainfall</span>
                      <span className="metric-val">{weatherData.current?.rainfall ?? 0} mm/h</span>
                    </div>
                    <div className="weather-metric">
                      <span className="metric-label">Wind</span>
                      <span className="metric-val">{weatherData.current?.wind_speed ?? 0} km/h</span>
                    </div>
                    <div className="weather-full-row">
                      <span className="alert-tag">Alert: {weatherData.current?.alert || 'Normal'}</span>
                    </div>
                  </div>
                ) : (
                  <div className="empty-subtext">Weather telemetry loading for coordinates...</div>
                )}
              </div>
            )}

            {/* Distance Tool Result Card */}
            {measuringDistance && (
              <div className="geo-card distance-tool-card">
                <div className="card-header">
                  <span className="card-title">📏 Distance Measurement</span>
                </div>
                <div className="distance-details">
                  <p><strong>Point 1:</strong> {distancePoints[0] ? `${distancePoints[0].lat.toFixed(4)}, ${distancePoints[0].lon.toFixed(4)}` : 'Click to select'}</p>
                  <p><strong>Point 2:</strong> {distancePoints[1] ? `${distancePoints[1].lat.toFixed(4)}, ${distancePoints[1].lon.toFixed(4)}` : 'Click to select'}</p>
                  {calculatedDistance && (
                    <div className="distance-result-badge">
                      <span>Haversine Great-Circle Distance:</span>
                      <h3>{calculatedDistance.kilometers} km ({calculatedDistance.meters.toLocaleString()} m)</h3>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Incident Summary Card */}
            <div className="geo-card summary-card">
              <div className="card-header">
                <span className="card-title">📍 Search Radius Telemetry</span>
                <span className="badge-count">{incidents.length} Records</span>
              </div>
              <div className="summary-body">
                <div className="summary-stat-row">
                  <span>Center Lat/Lon:</span>
                  <strong>{center.lat.toFixed(4)}, {center.lon.toFixed(4)}</strong>
                </div>
                <div className="summary-stat-row">
                  <span>Privacy Mode:</span>
                  <span className={isResponder ? 'badge-auth' : 'badge-privacy'}>
                    {isResponder ? '🔓 Responder View (Exact)' : '🛡 Citizen View (Fuzzed ~1.1km)'}
                  </span>
                </div>
                <div className="summary-stat-row">
                  <span>Cluster Zones:</span>
                  <strong>{clusters.length} active</strong>
                </div>

                <div className="disaster-tag-cloud">
                  {disasterSummary.map(([disaster, cnt]) => (
                    <span key={disaster} className="disaster-chip">
                      {disaster}: <strong>{cnt}</strong>
                    </span>
                  ))}
                  {disasterSummary.length === 0 && (
                    <span className="empty-subtext">No incidents recorded within {radiusKm} km.</span>
                  )}
                </div>
              </div>
            </div>

            {/* Selected Item Drawer */}
            {selectedItem && (
              <div className="geo-card inspector-card">
                <div className="card-header">
                  <span className="card-title">🔍 Selected {selectedItem.type?.toUpperCase()}</span>
                  <button type="button" className="btn-close-item" onClick={() => setSelectedItem(null)}>✕</button>
                </div>
                <div className="inspector-body">
                  {selectedItem.type === 'incident' && (
                    <>
                      <h4 className="item-title">{selectedItem.location}</h4>
                      <p className="item-desc">{selectedItem.description}</p>
                      <div className="item-meta-grid">
                        <div><span>Disaster:</span> <strong>{selectedItem.disaster}</strong></div>
                        <div><span>Severity:</span> <strong>{selectedItem.severity}</strong></div>
                        <div><span>Crisis Score:</span> <strong>{selectedItem.crisis_score}</strong></div>
                        <div><span>Status:</span> <strong>{selectedItem.status}</strong></div>
                      </div>
                      {selectedItem.privacy_masked && (
                        <div className="privacy-notice">
                          Coordinates fuzzed to protect citizen identity.
                        </div>
                      )}
                    </>
                  )}

                  {selectedItem.type === 'cluster' && (
                    <>
                      <h4 className="item-title">{selectedItem.cluster_id}</h4>
                      <p>Centroid: {selectedItem.center.latitude}, {selectedItem.center.longitude}</p>
                      <p>Total Incidents: <strong>{selectedItem.incident_count}</strong></p>
                      <p>Spread Radius: <strong>{selectedItem.spread_km} km</strong></p>
                      <p>Top Disaster: <strong>{selectedItem.top_disaster}</strong></p>
                      <p>Avg Crisis Score: <strong>{selectedItem.avg_crisis_score}</strong></p>
                    </>
                  )}

                  {selectedItem.type === 'facility' && (
                    <>
                      <h4 className="item-title">{selectedItem.name}</h4>
                      <p>Facility Type: <strong>{selectedItem.type}</strong></p>
                      <p>Distance: <strong>{selectedItem.distance_km?.toFixed(2)} km</strong></p>
                      <p>Emergency Support: <strong>{selectedItem.emergency_capable ? 'Yes' : 'Standard'}</strong></p>
                      <p className="osm-note">Source: OpenStreetMap public nodes</p>
                    </>
                  )}
                </div>
              </div>
            )}
          </aside>
        </div>

        {/* Telemetry and Attribution Footer */}
        <footer className="geo-telemetry-footer">
          <div className="telemetry-item">
            <span>Geospatial Engine:</span> <strong>v3.0 Operational</strong>
          </div>
          <div className="telemetry-item">
            <span>Cache Status:</span>{' '}
            <strong>
              {geoStatus?.cache_telemetry?.active_entries || 0} active ({geoStatus?.cache_telemetry?.cache_hits || 0} hits)
            </strong>
          </div>
          <div className="telemetry-item">
            <span>Attribution:</span>{' '}
            <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">
              © OpenStreetMap contributors
            </a>
          </div>
          <div className="telemetry-item">
            <span>Weather Provider:</span> <strong>Open-Meteo Telemetry</strong>
          </div>
        </footer>
      </main>
    </div>
  )
}
