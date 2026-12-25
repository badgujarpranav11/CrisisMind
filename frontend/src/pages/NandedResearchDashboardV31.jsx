import { useEffect, useState } from 'react'
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import './NandedResearchDashboardV31.css'

const API_BASE = 'http://127.0.0.1:8031'

export default function NandedResearchDashboardV31() {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetch(`${API_BASE}/api/v31/research/nanded-dashboard`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json()
      })
      .then((json) => setData(json))
      .catch((err) => setError(err.message))
  }, [])

  if (error) {
    return (
      <div className="cm31-shell">
        <div className="cm31-banner cm31-banner-warn">
          <strong>Research API Unavailable ({error}):</strong> Start isolated research backend via{' '}
          <code>uvicorn backend.research_app_v31:app --port 8031</code>.
        </div>
      </div>
    )
  }

  if (!data) {
    return <div className="cm31-shell">Loading CrisisMind 3.1 Nanded Research Dashboard...</div>
  }

  const cwc = data.measured_cwc_nanded_context
  const core = data.nanded_core_geographic_summaries
  const fcst = data.experimental_forecast_benchmarks

  return (
    <div className="cm31-shell">
      <header className="cm31-header">
        <div>
          <span className="cm31-badge">RESEARCH-ONLY OFFLINE BENCHMARK</span>
          <h1>CrisisMind 3.1 — Nanded Flood Research Dashboard</h1>
          <p>
            Verified existing data only. Not an operational flood-warning system; not a household or
            district-wide risk model.
          </p>
        </div>
      </header>

      <div className="cm31-banner cm31-banner-warn">
        <strong>Scientific Safeguard:</strong> {data.scientific_disclaimers.summary_notice}
      </div>

      <section className="cm31-grid">
        <div className="cm31-card cm31-map-card">
          <h2>1. Five Verified CWC Gauge Sites (Plotted)</h2>
          <p className="cm31-sub">
            Only federal CWC gauges with verified coordinates are plotted. All 17 unresolved
            locations are excluded from the map below.
          </p>
          <div className="cm31-map-wrap">
            <MapContainer center={[19.1, 77.45]} zoom={9} style={{ height: '380px', width: '100%' }}>
              <TileLayer
                attribution="&copy; OpenStreetMap contributors"
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              {data.verified_gauges
                .filter((g) => g.plotted_on_map)
                .map((g) => (
                  <CircleMarker
                    key={g.location_id}
                    center={[g.latitude, g.longitude]}
                    radius={8}
                    pathOptions={{ color: '#38bdf8', fillColor: '#0284c7', fillOpacity: 0.85 }}
                  >
                    <Popup>
                      <strong>{g.location_name}</strong> ({g.taluka})<br />
                      Mechanism: {g.flood_mechanism}<br />
                      Point DEM: {g.local_1km_summary.point_elevation_m} m<br />
                      1 km Built-up: {g.local_1km_summary.buf1km_built_up_pct}% | Crop:{' '}
                      {g.local_1km_summary.buf1km_cropland_pct}%<br />
                      3x3 km WorldPop (est.): {g.local_1km_summary.est_pop_3x3km_window}<br />
                      Dist to 1:10M Godavari: {g.local_1km_summary.dist_ne10m_godavari_km} km
                    </Popup>
                  </CircleMarker>
                ))}
            </MapContainer>
          </div>
        </div>

        <div className="cm31-card">
          <h2>2. Measured CWC Nanded Stage Context</h2>
          <span className="cm31-tag">MEASURED FEDERAL SENSOR DATA</span>
          <ul className="cm31-list">
            <li>Zero-Gauge Elevation: {cwc.rl_zero_gauge_m} m MSL</li>
            <li>CWC Warning / Danger Level: {cwc.warning_level_m} m / {cwc.danger_level_m} m</li>
            <li>Official HFL ({cwc.hfl_date}): {cwc.hfl_m} m</li>
            <li>Clean Hourly Series (2014–2025): {cwc.clean_hourly_timestamps_2014_2025} timestamps</li>
            {cwc.verified_test_peaks.map((pk) => (
              <li key={pk.event_id}>
                Test Peak {pk.event_id} ({pk.date}): <strong>{pk.peak_m} m</strong>
              </li>
            ))}
          </ul>

          <h3>Nanded Core Derived Summaries (18.50–19.65°N, 77.00–78.00°E)</h3>
          <span className="cm31-tag">DERIVED GEOGRAPHIC SUMMARY</span>
          <ul className="cm31-list">
            <li>
              Copernicus DEM ({core.elevation.vertical_datum}): {core.elevation.min_m}–
              {core.elevation.max_m} m (mean {core.elevation.mean_m} m)
            </li>
            <li>
              Slope: mean {core.slope.mean_deg}° ({core.slope.flat_lt_2deg_pct}% flat &lt; 2°)
            </li>
            <li>
              WorldPop 2020 (rect. box ~13,440 km²): {core.population.estimated_total_in_core_box}{' '}
              <em>({core.population.caveat})</em>
            </li>
          </ul>
        </div>
      </section>

      <section className="cm31-card">
        <h2>3. Experimental Offline Stage Forecast Benchmarks (2024–2025 Test)</h2>
        <span className="cm31-tag cm31-tag-exp">EXPERIMENTAL — NOT AN OPERATIONAL WARNING</span>
        <p className="cm31-sub">
          Phase 2H Verdict: <strong>{fcst.phase2h_verdict}</strong> | Phase 2I Audit:{' '}
          <strong>{fcst.phase2i_verdict}</strong> | Phase 2K NASA POWER Rainfall:{' '}
          <strong>{fcst.phase2k_rainfall_verdict}</strong>
        </p>
        <table className="cm31-table">
          <thead>
            <tr>
              <th>Horizon</th>
              <th>Subset (n)</th>
              <th>Config</th>
              <th>MAE (m)</th>
              <th>RMSE (m)</th>
              <th>Bias (m)</th>
              <th>NSE</th>
            </tr>
          </thead>
          <tbody>
            {fcst.metrics.map((m, i) => (
              <tr key={i}>
                <td>t+{m.horizon_hours}h</td>
                <td>{m.subset} ({m.sample_count})</td>
                <td>{m.config}</td>
                <td>{m.mae_m}</td>
                <td>{m.rmse_m}</td>
                <td>{m.bias_m}</td>
                <td>{m.nse}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="cm31-card">
        <h2>4. Data Provenance & Key Scientific Limitations</h2>
        <ul className="cm31-list">
          <li><strong>Missing Reservoir Releases:</strong> {data.provenance_and_limitations.missing_reservoir_releases}</li>
          <li><strong>Rainfall Limitation:</strong> {data.provenance_and_limitations.rainfall_limitation}</li>
          <li><strong>Satellite SAR Status:</strong> {data.provenance_and_limitations.satellite_sar_status}</li>
          <li><strong>Administrative Boundaries:</strong> {data.provenance_and_limitations.boundary_status}</li>
        </ul>
      </section>

      <section className="cm31-card">
        <h2>5. Unresolved Locations ({data.unresolved_locations.length} Excluded from Map)</h2>
        <p className="cm31-sub">
          These locations lack verified official coordinates or ward/village polygons and are never
          plotted using guessed positions.
        </p>
        <table className="cm31-table">
          <thead>
            <tr>
              <th>Location</th>
              <th>Mechanism</th>
              <th>Status</th>
              <th>Best Authoritative Source</th>
            </tr>
          </thead>
          <tbody>
            {data.unresolved_locations.map((u) => (
              <tr key={u.location_id}>
                <td>{u.original_name}</td>
                <td>{u.flood_mechanism}</td>
                <td>{u.current_status}</td>
                <td>{u.best_authoritative_source}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  )
}
