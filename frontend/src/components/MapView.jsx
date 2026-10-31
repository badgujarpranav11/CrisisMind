import { useEffect, useMemo, useRef, useState } from 'react'
import { Circle, MapContainer, Marker, Popup, TileLayer, useMap } from 'react-leaflet'
import { divIcon } from 'leaflet'
import 'leaflet/dist/leaflet.css'
import './MapView.css'
import { fetchVolunteerServiceAreas } from '../services/apiService.js'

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

function createIncidentIcon(score, isActive, isSos = false) {
  return divIcon({
    className: `live-map-marker-wrapper${isSos ? ' live-map-marker-wrapper--sos' : ''}`,
    html: `<span class="live-map-marker${isActive ? ' live-map-marker--active' : ''}${isSos ? ' live-map-marker--sos' : ''}" style="--marker-color: ${isSos ? '#dc2626' : markerColor(Number(score) || 0)}"></span>`,
    iconSize: [32, 32],
    iconAnchor: [16, 32],
    popupAnchor: [0, -30],
  })
}

function createClusterIcon(cluster, isActive) {
  const count = cluster.report_count || (cluster.incidents ? cluster.incidents.length : 1)
  const score = cluster.crisis_score || 50
  return divIcon({
    className: 'live-map-cluster-marker-wrapper',
    html: `<span class="live-map-marker live-map-marker--cluster${isActive ? ' live-map-marker--active' : ''}" style="--marker-color: ${markerColor(Number(score) || 0)}; background-color: ${markerColor(Number(score) || 0)};"><span class="cluster-marker-num">${count}</span></span>`,
    iconSize: [36, 36],
    iconAnchor: [18, 36],
    popupAnchor: [0, -32],
  })
}

function createVolunteerHubIcon(hub) {
  const count = hub.available_count ?? hub.total_volunteers ?? 1
  return divIcon({
    className: 'live-map-volunteer-marker-wrapper',
    html: `<span class="live-map-marker live-map-marker--volunteer" style="--marker-color: #2ea043; background-color: #238636; border: 2px solid #58a6ff;"><span class="cluster-marker-num">${count}</span></span>`,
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

function MapView({ incidents, clusters = [], selectedIncidentId, activeIncidentId, onSelectIncident }) {
  const currentActiveId = selectedIncidentId !== undefined ? selectedIncidentId : activeIncidentId
  const mapRef = useRef(null)
  const canvasRef = useRef(null)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const [viewMode, setViewMode] = useState('individual') // 'individual' | 'clusters'
  const [showVolunteerHubs, setShowVolunteerHubs] = useState(true)
  const [volunteerHubs, setVolunteerHubs] = useState([])

  useEffect(() => {
    fetchVolunteerServiceAreas()
      .then((data) => setVolunteerHubs(data.service_areas || []))
      .catch(() => {})
  }, [])

  const mappableIncidents = useMemo(
    () => incidents.filter(isMappableIncident),
    [incidents],
  )

  const mappableClusters = useMemo(() => {
    return clusters.filter((c) => {
      if (Number.isFinite(Number(c.primary_latitude)) && Number.isFinite(Number(c.primary_longitude))) {
        return true
      }
      const firstMember = (c.incidents || []).find(isMappableIncident)
      return Boolean(firstMember)
    }).map((c) => {
      let lat = Number(c.primary_latitude)
      let lon = Number(c.primary_longitude)
      if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
        const first = (c.incidents || []).find(isMappableIncident)
        if (first) {
          lat = Number(first.latitude)
          lon = Number(first.longitude)
        }
      }
      return { ...c, latitude: lat, longitude: lon }
    })
  }, [clusters])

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
          <div className="map-view-toggle">
            <button
              type="button"
              className={viewMode === 'individual' ? 'active' : ''}
              onClick={() => setViewMode('individual')}
            >
              All Reports ({mappableIncidents.length})
            </button>
            <button
              type="button"
              className={viewMode === 'clusters' ? 'active' : ''}
              onClick={() => setViewMode('clusters')}
            >
              Incident Clusters ({mappableClusters.length})
            </button>
            <button
              type="button"
              className={showVolunteerHubs ? 'active' : ''}
              style={{
                background: showVolunteerHubs ? 'rgba(35, 134, 54, 0.25)' : 'transparent',
                borderColor: showVolunteerHubs ? '#2ea043' : '#30363d',
                color: showVolunteerHubs ? '#3fb950' : '#8b949e',
              }}
              onClick={() => setShowVolunteerHubs((prev) => !prev)}
              title="Toggle approximate volunteer service area centroids"
            >
              👥 Volunteer Hubs ({volunteerHubs.length})
            </button>
          </div>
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

          {/* Individual Report Markers */}
          {viewMode === 'individual' && mappableIncidents.map((incident) => (
            <Marker
              key={incident.id}
              position={[Number(incident.latitude), Number(incident.longitude)]}
              icon={createIncidentIcon(incident.crisis_score, String(incident.id) === String(selectedIncidentId), Boolean(incident.is_sos))}
              eventHandlers={{ click: () => onSelectIncident?.(incident.id) }}
            >
              <Popup>
                <article className="live-map-popup">
                  <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center', marginBottom: '0.3rem', flexWrap: 'wrap' }}>
                    <span className="live-map-popup__severity" style={{ backgroundColor: markerColor(Number(incident.crisis_score) || 0) }}>
                      {incident.severity || 'Moderate'}
                    </span>
                    {incident.is_sos && (
                      <span style={{ fontSize: '0.68rem', fontWeight: 800, backgroundColor: '#dc2626', color: '#ffffff', padding: '0.15rem 0.45rem', borderRadius: '4px' }}>
                        🚨 SOS BEACON
                      </span>
                    )}
                    <span style={{ fontSize: '0.75rem', fontWeight: 700, color: '#0f172a' }}>
                      {incident.disaster === 'Fire' && '🔥 Fire'}
                      {incident.disaster === 'Earthquake' && '🏚️ Earthquake'}
                      {incident.disaster === 'Cyclone' && '🌀 Cyclone'}
                      {(!incident.disaster || incident.disaster === 'Flood') && '🌊 Flood'}
                    </span>
                  </div>
                  <h3>{incident.location}</h3>
                  <p><b>Crisis score:</b> {incident.crisis_score ?? 0}/100</p>
                  <p><b>Reported:</b> {formatTimestamp(incident.created_at || incident.timestamp)}</p>
                  {incident.cluster_id && (
                    <p style={{ marginTop: '0.4rem', fontSize: '0.75rem', color: '#38bdf8' }}>
                      🔗 Linked to Cluster #{incident.cluster_id}
                    </p>
                  )}
                </article>
              </Popup>
            </Marker>
          ))}

          {/* Clustered Incident Markers */}
          {viewMode === 'clusters' && mappableClusters.map((cluster) => {
            const hasActive = (cluster.incidents || []).some((inc) => String(inc.id) === String(selectedIncidentId))
            return (
              <Marker
                key={cluster.id}
                position={[Number(cluster.latitude), Number(cluster.longitude)]}
                icon={createClusterIcon(cluster, hasActive)}
              >
                <Popup>
                  <article className="live-map-popup">
                    <span className="live-map-popup__severity" style={{ backgroundColor: markerColor(Number(cluster.crisis_score) || 0) }}>
                      {cluster.severity || 'Moderate'} ({cluster.report_count || 1} Reports)
                    </span>
                    <h3>{cluster.title}</h3>
                    <p><b>Cluster Code:</b> {cluster.cluster_code}</p>
                    <p><b>Max Priority:</b> {cluster.crisis_score ?? 0}/100</p>
                    <div style={{ marginTop: '0.6rem', borderTop: '1px solid #cbd5e1', paddingTop: '0.4rem' }}>
                      <p style={{ margin: '0 0 0.3rem', fontWeight: 700, fontSize: '0.78rem' }}>Member Reports:</p>
                      {(cluster.incidents || []).map((m) => (
                        <div key={m.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.3rem' }}>
                          <span style={{ fontSize: '0.74rem' }}>#{m.id} {m.location}</span>
                          <button
                            type="button"
                            style={{ fontSize: '0.7rem', padding: '0.1rem 0.35rem', cursor: 'pointer', background: '#0284c7', color: '#fff', border: 'none', borderRadius: '3px' }}
                            onClick={() => onSelectIncident?.(m.id)}
                          >
                            Inspect
                          </button>
                        </div>
                      ))}
                    </div>
                  </article>
                </Popup>
              </Marker>
            )
          })}

          {/* Approximate Volunteer Service Area Hubs (Fuzzed Centroids) */}
          {showVolunteerHubs && volunteerHubs.filter((h) => Number.isFinite(Number(h.latitude)) && Number.isFinite(Number(h.longitude))).map((hub, idx) => (
            <div key={`hub-wrapper-${idx}`}>
              <Circle
                center={[Number(hub.latitude), Number(hub.longitude)]}
                radius={1200}
                pathOptions={{
                  color: '#388bfd',
                  fillColor: '#238636',
                  fillOpacity: 0.12,
                  dashArray: '6, 6',
                  weight: 2,
                }}
              />
              <Marker
                position={[Number(hub.latitude), Number(hub.longitude)]}
                icon={createVolunteerHubIcon(hub)}
              >
                <Popup>
                  <article className="live-map-popup">
                    <span className="live-map-popup__severity" style={{ backgroundColor: '#238636' }}>
                      Volunteer Service Hub
                    </span>
                    <h3>{hub.service_area}</h3>
                    <p><b>Approved Corps:</b> {hub.total_volunteers} volunteers</p>
                    <p><b>Available On-Duty:</b> {hub.available_count} volunteers</p>
                    <p style={{ marginTop: '0.4rem', fontSize: '0.72rem', color: '#64748b', fontStyle: 'italic' }}>
                      🔒 Approximate service area centroid (~1.1 km). Private home addresses are never displayed.
                    </p>
                  </article>
                </Popup>
              </Marker>
            </div>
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
