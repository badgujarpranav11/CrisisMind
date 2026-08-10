import { useEffect, useMemo } from 'react'
import { MapContainer, Marker, Popup, TileLayer, useMap } from 'react-leaflet'
import { divIcon } from 'leaflet'
import 'leaflet/dist/leaflet.css'
import './CrisisMap.css'

const DEMO_MAP_CENTER = [28.6139, 77.2090]

const severityColors = {
  Low: '#2f9d70',
  Moderate: '#e0aa24',
  High: '#e77f24',
  Critical: '#d74754',
}

function createMarkerIcon(severity, isSelected) {
  const color = severityColors[severity] || severityColors.Moderate
  const selectedClass = isSelected ? ' crisis-marker--selected' : ''

  return divIcon({
    className: 'crisis-marker-wrapper',
    html: `<span class="crisis-marker${selectedClass}" style="--marker-color: ${color}"></span>`,
    iconSize: [30, 30],
    iconAnchor: [15, 30],
    popupAnchor: [0, -28],
  })
}

function createResourceMarkerIcon() {
  return divIcon({
    className: 'resource-marker-wrapper',
    html: '<span class="resource-marker">R</span>',
    iconSize: [28, 28],
    iconAnchor: [14, 14],
    popupAnchor: [0, -15],
  })
}

function MapViewport({ selectedIncident }) {
  const map = useMap()

  useEffect(() => {
    if (selectedIncident) {
      map.flyTo([selectedIncident.latitude, selectedIncident.longitude], 14, { duration: 0.6 })
    }
  }, [map, selectedIncident])

  return null
}

function CrisisMap({ incidents, resources, selectedIncidentId, onSelectIncident }) {
  const selectedIncident = incidents.find((incident) => incident.id === selectedIncidentId)
  const markers = useMemo(() => incidents.map((incident) => ({
    ...incident,
    markerIcon: createMarkerIcon(incident.severity, incident.id === selectedIncidentId),
  })), [incidents, selectedIncidentId])

  return (
    <section className="map-card" aria-labelledby="map-title">
      <div className="map-heading">
        <div>
          <p className="eyebrow">SIMULATED INCIDENT &amp; RESOURCE DATA</p>
          <h2 id="map-title">Crisis Map</h2>
        </div>
        <p className="map-disclaimer">Demo coordinates only — not a live emergency feed.</p>
      </div>

      <div className="map-canvas">
        <MapContainer center={DEMO_MAP_CENTER} zoom={13} scrollWheelZoom className="leaflet-map">
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <MapViewport selectedIncident={selectedIncident} />
          {markers.map((incident) => (
            <Marker
              key={incident.id}
              position={[incident.latitude, incident.longitude]}
              icon={incident.markerIcon}
              eventHandlers={{ click: () => onSelectIncident(incident.id) }}
            >
              <Popup>
                <div className="incident-popup">
                  <strong className={`popup-severity ${incident.severity.toLowerCase()}`}>{incident.severity}</strong>
                  <h3>{incident.location}</h3>
                  <p>{incident.disaster}</p>
                  <p><b>Score:</b> {incident.crisis_score}/100</p>
                  {incident.image_analysis?.image_analyzed && <p><b>Visual Risk:</b> {incident.image_analysis.visual_risk} (prototype)</p>}
                  <p><b>Recommendation:</b> {incident.recommendation}</p>
                </div>
              </Popup>
            </Marker>
          ))}
          {resources.map((resource) => (
            <Marker
              key={resource.resource_id}
              position={[resource.latitude, resource.longitude]}
              icon={createResourceMarkerIcon()}
            >
              <Popup>
                <div className="incident-popup resource-popup">
                  <strong className="popup-resource">SIMULATED RESOURCE</strong>
                  <h3>{resource.resource_name}</h3>
                  <p>{resource.resource_type}</p>
                  <p><b>Status:</b> {resource.status}</p>
                  <p><b>Demo coordinates:</b> {resource.latitude.toFixed(4)}, {resource.longitude.toFixed(4)}</p>
                </div>
              </Popup>
            </Marker>
          ))}
        </MapContainer>
        {incidents.length === 0 && (
          <div className="map-empty-message">Submit a report to add a simulated incident marker.</div>
        )}
      </div>
      <div className="map-legend" aria-label="Severity color legend">
        {Object.entries(severityColors).map(([severity, color]) => (
          <span key={severity}><i style={{ backgroundColor: color }} aria-hidden="true" />{severity}</span>
        ))}
        <span><i className="resource-legend" aria-hidden="true" />Recommended resource</span>
      </div>
    </section>
  )
}

export default CrisisMap
