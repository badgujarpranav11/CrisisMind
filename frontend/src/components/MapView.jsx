import { useEffect, useMemo, useRef, useState } from 'react'
import { MapContainer, Marker, Popup, TileLayer, useMap } from 'react-leaflet'
import { divIcon } from 'leaflet'
import 'leaflet/dist/leaflet.css'
import './MapView.css'

const INDIA_CENTER = [22.5937, 78.9629]
const INDIA_ZOOM = 5

function isMappableIncident(incident) {
  return incident.coordinates_available !== false
    && Number.isFinite(Number(incident.latitude))
    && Number.isFinite(Number(incident.longitude))
}

function markerColor(score) {
  if (score <= 25) return '#269d69'
  if (score <= 50) return '#d8ad1f'
  if (score <= 75) return '#e77f24'
  return '#d74754'
}

function createIncidentIcon(score, isActive) {
  return divIcon({
    className: 'live-map-marker-wrapper',
    html: `<span class="live-map-marker${isActive ? ' live-map-marker--active' : ''}" style="--marker-color: ${markerColor(Number(score) || 0)}"></span>`,
    iconSize: [32, 32],
    iconAnchor: [16, 32],
    popupAnchor: [0, -30],
  })
}

function MapViewport({ incident }) {
  const map = useMap()

  useEffect(() => {
    if (incident && isMappableIncident(incident)) {
      map.flyTo([Number(incident.latitude), Number(incident.longitude)], 15, {
        animate: true,
        duration: 0.8,
      })
    }
  }, [incident, map])

  return null
}

function formatTimestamp(timestamp) {
  if (!timestamp) return 'Just now'

  const date = new Date(timestamp)
  return Number.isNaN(date.getTime())
    ? 'Just now'
    : new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}

function MapView({ incidents, selectedIncidentId, activeIncidentId, onSelectIncident }) {
  const currentActiveId = selectedIncidentId !== undefined ? selectedIncidentId : activeIncidentId
  const mapRef = useRef(null)
  const canvasRef = useRef(null)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const mappableIncidents = useMemo(
    () => incidents.filter(isMappableIncident),
    [incidents],
  )
  const selectedIncident = incidents.find((incident) => String(incident.id) === String(currentActiveId))

  useEffect(() => {
    function handleFullscreenChange() {
      setIsFullscreen(document.fullscreenElement === canvasRef.current)
      window.setTimeout(() => mapRef.current?.invalidateSize(), 120)
    }

    document.addEventListener('fullscreenchange', handleFullscreenChange)
    return () => document.removeEventListener('fullscreenchange', handleFullscreenChange)
  }, [])

  async function toggleFullscreen() {
    const canvas = canvasRef.current
    if (!canvas) return

    if (document.fullscreenElement === canvas) {
      await document.exitFullscreen?.()
    } else {
      await canvas.requestFullscreen?.()
    }
  }

  return (
    <section className="live-map-card" aria-labelledby="live-map-title">
      <div className="live-map-heading">
        <div>
          <p className="eyebrow">LIVE EMERGENCY LOCATIONS</p>
          <h2 id="live-map-title">Live Crisis Map</h2>
        </div>
        <p>Map centers automatically on each geocoded report.</p>
      </div>

      <div className="live-map-canvas" ref={canvasRef}>
        <MapContainer
          ref={mapRef}
          center={INDIA_CENTER}
          zoom={INDIA_ZOOM}
          scrollWheelZoom
          className="live-map"
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <MapViewport incident={selectedIncident} />
          {mappableIncidents.map((incident) => (
            <Marker
              key={incident.id}
              position={[Number(incident.latitude), Number(incident.longitude)]}
              icon={createIncidentIcon(incident.crisis_score, String(incident.id) === String(selectedIncidentId))}
              eventHandlers={{ click: () => onSelectIncident?.(incident.id) }}
            >
              <Popup>
                <article className="live-map-popup">
                  <span className="live-map-popup__severity" style={{ backgroundColor: markerColor(Number(incident.crisis_score) || 0) }}>
                    {incident.severity || 'Moderate'}
                  </span>
                  <h3>{incident.location}</h3>
                  <p><b>Crisis score:</b> {incident.crisis_score ?? 0}/100</p>
                  <p><b>Reported:</b> {formatTimestamp(incident.created_at || incident.timestamp)}</p>
                </article>
              </Popup>
            </Marker>
          ))}
        </MapContainer>

        <button
          className="live-map-fullscreen"
          type="button"
          onClick={toggleFullscreen}
          aria-label={isFullscreen ? 'Exit fullscreen map' : 'View map fullscreen'}
        >
          {isFullscreen ? '⤢' : '⛶'}
        </button>

        {incidents.length === 0 && (
          <div className="live-map-message">Submit an emergency report to place it on the live map.</div>
        )}
        {incidents.length > 0 && mappableIncidents.length === 0 && (
          <div className="live-map-message">The submitted location could not be mapped. Try a more specific address.</div>
        )}
      </div>

      <div className="live-map-legend" aria-label="Crisis score color legend">
        <span><i className="green" aria-hidden="true" />0–25</span>
        <span><i className="yellow" aria-hidden="true" />26–50</span>
        <span><i className="orange" aria-hidden="true" />51–75</span>
        <span><i className="red" aria-hidden="true" />76–100</span>
      </div>
    </section>
  )
}

export default MapView
