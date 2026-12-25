import { useCallback, useEffect, useState } from 'react'
import { fetchCurrentWeather } from '../services/apiService.js'
import './WeatherPanel.css'

const DEMO_ZONES = [
  { id: 'ZONE_RIV_01', name: 'Riverfront Lowlands', lat: 18.5285, lon: 73.8742 },
  { id: 'ZONE_OLD_02', name: 'Old City Core', lat: 18.5167, lon: 73.8562 },
  { id: 'ZONE_BRG_03', name: 'Confluence Bridge Sector', lat: 18.5312, lon: 73.8618 },
  { id: 'ZONE_COM_04', name: 'Central Commercial District', lat: 18.5365, lon: 73.8821 },
  { id: 'ZONE_SUB_05', name: 'Eastern Suburban Outskirts', lat: 18.5089, lon: 73.9145 },
  { id: 'ZONE_HIL_06', name: 'Western Ridge Foothills', lat: 18.5441, lon: 73.8290 },
  { id: 'ZONE_IND_07', name: 'Southern Industrial Belt', lat: 18.4892, lon: 73.8610 },
  { id: 'ZONE_RES_08', name: 'University Heights', lat: 18.5520, lon: 73.8295 },
]

function getWeatherIcon(condition, alert) {
  const cond = String(condition || '').toLowerCase()
  const alt = String(alert || '').toLowerCase()
  if (alt.includes('red') || cond.includes('thunder') || cond.includes('violent')) return '⛈️'
  if (cond.includes('heavy') || cond.includes('rain')) return '🌧️'
  if (cond.includes('drizzle') || cond.includes('shower')) return '🌦️'
  if (cond.includes('cloud') || cond.includes('overcast')) return '☁️'
  if (cond.includes('fog')) return '🌫️'
  return '☀️'
}

function getStatusBadge(status) {
  const norm = String(status || 'unknown').toLowerCase()
  switch (norm) {
    case 'live':
      return { label: 'LIVE OBSERVATION', className: 'status-live', tooltip: 'Direct live query from Open-Meteo' }
    case 'cached':
      return { label: 'CACHED (FRESH)', className: 'status-cached', tooltip: 'Served from low-latency memory cache within TTL' }
    case 'stale':
      return { label: 'STALE CACHE', className: 'status-stale', tooltip: 'Provider unreachable; serving preserved prior observation' }
    case 'mock':
      return { label: 'PROTOTYPE DEMO', className: 'status-mock', tooltip: 'Simulated baseline values for demonstration' }
    case 'unavailable':
    default:
      return { label: 'UNAVAILABLE', className: 'status-unavailable', tooltip: 'Weather telemetry currently offline' }
  }
}

export default function WeatherPanel({
  selectedZoneId = 'ZONE_RIV_01',
  onApplyRainfall = null,
  compact = false,
}) {
  const [activeZoneId, setActiveZoneId] = useState(selectedZoneId)
  const [customLat, setCustomLat] = useState('')
  const [customLon, setCustomLon] = useState('')
  const [isCustom, setIsCustom] = useState(false)
  const [weatherData, setWeatherData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [lastRefreshed, setLastRefreshed] = useState(null)

  useEffect(() => {
    if (selectedZoneId && selectedZoneId !== activeZoneId && !isCustom) {
      setActiveZoneId(selectedZoneId)
    }
  }, [selectedZoneId, activeZoneId, isCustom])

  const loadWeatherData = useCallback(async (forceRefresh = false) => {
    try {
      setLoading(true)
      setError(null)

      let res
      if (isCustom) {
        const lat = parseFloat(customLat)
        const lon = parseFloat(customLon)
        if (Number.isNaN(lat) || Number.isNaN(lon) || lat < -90 || lat > 90 || lon < -180 || lon > 180) {
          throw new Error('Please enter valid coordinates (-90 to +90 lat, -180 to +180 lon).')
        }
        res = await fetchCurrentWeather({ latitude: lat, longitude: lon, forceRefresh })
      } else {
        res = await fetchCurrentWeather({ zoneId: activeZoneId, forceRefresh })
      }

      setWeatherData(res)
      setLastRefreshed(new Date().toLocaleTimeString())
    } catch (err) {
      setError(err.message || 'Unable to resolve external weather telemetry.')
    } finally {
      setLoading(false)
    }
  }, [activeZoneId, isCustom, customLat, customLon])

  useEffect(() => {
    loadWeatherData()
  }, [loadWeatherData])

  function handleZoneSelect(e) {
    const val = e.target.value
    if (val === 'custom') {
      setIsCustom(true)
      const currentZone = DEMO_ZONES.find((z) => z.id === activeZoneId) || DEMO_ZONES[0]
      setCustomLat(String(currentZone.lat))
      setCustomLon(String(currentZone.lon))
    } else {
      setIsCustom(false)
      setActiveZoneId(val)
    }
  }

  const current = weatherData?.current || {}
  const location = weatherData?.location || {}
  const statusInfo = getStatusBadge(weatherData?.data_status)
  const icon = getWeatherIcon(current.weather_condition, current.alert)

  return (
    <section className={`weather-panel-card ${compact ? 'is-compact' : ''}`} aria-labelledby="weather-panel-heading">
      {/* Header with Title and Status Badge */}
      <div className="weather-panel-header">
        <div className="weather-panel-title-area">
          <span className="weather-panel-eyebrow">EXTERNAL TELEMETRY • PHASE 2</span>
          <h3 id="weather-panel-heading" className="weather-panel-title">
            <span aria-hidden="true">🌦️</span> Real-Time Weather Intelligence
          </h3>
        </div>

        <div className="weather-panel-header-actions">
          <span
            className={`weather-status-badge ${statusInfo.className}`}
            title={statusInfo.tooltip}
          >
            {statusInfo.label}
          </span>
          <button
            type="button"
            className="weather-refresh-btn"
            onClick={() => loadWeatherData(true)}
            disabled={loading}
            title="Query fresh data from Open-Meteo"
            aria-label="Refresh weather data"
          >
            {loading ? '⏳' : '🔄'}
          </button>
        </div>
      </div>

      {/* Zone / Location Selector Bar */}
      <div className="weather-location-bar">
        <label htmlFor="weather-zone-select" className="weather-select-label">
          Monitoring Location:
        </label>
        <select
          id="weather-zone-select"
          className="weather-zone-dropdown"
          value={isCustom ? 'custom' : activeZoneId}
          onChange={handleZoneSelect}
          disabled={loading}
        >
          {DEMO_ZONES.map((z) => (
            <option key={z.id} value={z.id}>
              {z.name} ({z.lat.toFixed(2)}°, {z.lon.toFixed(2)}°)
            </option>
          ))}
          <option value="custom">📍 Custom GPS Coordinates...</option>
        </select>
      </div>

      {/* Custom Coordinate Form */}
      {isCustom && (
        <form
          className="weather-custom-coords-form"
          onSubmit={(e) => {
            e.preventDefault()
            loadWeatherData(true)
          }}
        >
          <div className="coord-input-group">
            <label htmlFor="custom-lat">Latitude:</label>
            <input
              id="custom-lat"
              type="number"
              step="0.0001"
              value={customLat}
              onChange={(e) => setCustomLat(e.target.value)}
              placeholder="e.g. 18.5285"
              required
            />
          </div>
          <div className="coord-input-group">
            <label htmlFor="custom-lon">Longitude:</label>
            <input
              id="custom-lon"
              type="number"
              step="0.0001"
              value={customLon}
              onChange={(e) => setCustomLon(e.target.value)}
              placeholder="e.g. 73.8742"
              required
            />
          </div>
          <button type="submit" className="btn-coord-apply" disabled={loading}>
            Fetch Weather
          </button>
        </form>
      )}

      {/* Error View */}
      {error && !loading && (
        <div className="weather-error-banner" role="alert">
          <span className="error-icon" aria-hidden="true">⚠️</span>
          <div className="error-content">
            <strong>Weather Service Notice:</strong>
            <p>{error}</p>
          </div>
          <button
            type="button"
            className="weather-retry-btn"
            onClick={() => loadWeatherData(true)}
          >
            Retry
          </button>
        </div>
      )}

      {/* Main Weather Metrics Grid */}
      {weatherData && (
        <div className={`weather-metrics-body ${loading ? 'is-refreshing' : ''}`}>
          <div className="weather-primary-row">
            <div className="weather-hero">
              <span className="weather-hero-icon" aria-hidden="true">{icon}</span>
              <div className="weather-hero-temps">
                <span className="weather-temp-value">
                  {current.temperature !== null ? `${current.temperature}°C` : '--'}
                </span>
                <span className="weather-condition-label">
                  {current.weather_condition || 'Overcast'}
                </span>
              </div>
            </div>

            <div className={`weather-alert-pill alert-${(current.alert || 'none').toLowerCase().replace(' ', '-')}`}>
              <span className="alert-dot" aria-hidden="true"></span>
              {current.alert || 'No Warning'}
            </div>
          </div>

          <div className="weather-grid">
            <div className="weather-grid-item">
              <span className="grid-label">Precipitation / Rain</span>
              <strong className="grid-value text-accent-blue">
                {current.rainfall ?? current.precipitation ?? 0} mm/h
              </strong>
            </div>

            <div className="weather-grid-item">
              <span className="grid-label">Relative Humidity</span>
              <strong className="grid-value">
                {current.humidity !== null ? `${current.humidity}%` : '--'}
              </strong>
            </div>

            <div className="weather-grid-item">
              <span className="grid-label">Wind Velocity</span>
              <strong className="grid-value">
                {current.wind_speed !== null ? `${current.wind_speed} km/h` : '--'}
              </strong>
            </div>

            <div className="weather-grid-item">
              <span className="grid-label">Next 24h Rain Accum.</span>
              <strong className="grid-value text-accent-cyan">
                {weatherData.forecast?.expected_next_24h_precipitation_mm ?? 0} mm
              </strong>
            </div>
          </div>

          {/* Integration Action (if simulation callback provided) */}
          {typeof onApplyRainfall === 'function' && (
            <div className="weather-action-row">
              <button
                type="button"
                className="btn-apply-rainfall"
                onClick={() => onApplyRainfall(current.rainfall ?? current.precipitation ?? 0)}
                title="Populate simulation rainfall parameter with observed value"
              >
                <span aria-hidden="true">🌧️</span> Apply Observed Rainfall ({current.rainfall ?? current.precipitation ?? 0} mm/h) to Simulation
              </button>
            </div>
          )}

          {/* Stale / Fallback Notice Note if present */}
          {weatherData.note && (
            <div className="weather-notice-note">
              <span aria-hidden="true">ℹ️</span> {weatherData.note}
            </div>
          )}

          {/* Telemetry Metadata Footer */}
          <footer className="weather-meta-footer">
            <span className="meta-item">
              <strong>Source:</strong> {weatherData.provider || weatherData.source || 'Open-Meteo'}
            </span>
            <span className="meta-item">
              <strong>Coords:</strong> {location.latitude?.toFixed(3)}°N, {location.longitude?.toFixed(3)}°E
            </span>
            {lastRefreshed && (
              <span className="meta-item">
                <strong>Updated:</strong> {lastRefreshed}
              </span>
            )}
          </footer>
        </div>
      )}

      {/* Mandatory Transparency Disclaimer */}
      <div className="weather-disclaimer-box">
        <small>
          <strong>DISCLAIMER:</strong> Weather observations from Open-Meteo for simulation demonstration. Does not represent official emergency warnings or ground-truth rainfall measurements.
        </small>
      </div>
    </section>
  )
}
