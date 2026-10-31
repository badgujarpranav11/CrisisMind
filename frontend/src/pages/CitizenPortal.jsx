import { useState } from 'react'
import Navbar from '../components/Navbar.jsx'
import ImageUpload from '../components/ImageUpload.jsx'
import { submitEmergencyReport, trackEmergencyReport } from '../services/apiService.js'
import './CitizenPortal.css'

export default function CitizenPortal() {
  const [activeTab, setActiveTab] = useState('report') // 'report' | 'track'
  const [location, setLocation] = useState('')
  const [description, setDescription] = useState('')
  const [imageFile, setImageFile] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')
  const [isDetectingGps, setIsDetectingGps] = useState(false)

  // Report submission result state
  const [submissionResult, setSubmissionResult] = useState(null)

  // Status tracking state
  const [trackingIdInput, setTrackingIdInput] = useState('')
  const [trackedReport, setTrackedReport] = useState(null)
  const [isTrackingLoading, setIsTrackingLoading] = useState(false)
  const [trackingError, setTrackingError] = useState('')
  const [disasterType, setDisasterType] = useState('Auto-Detect')

  const quickPhrasesByDisaster = {
    'Auto-Detect': [
      'People trapped and need rescue',
      'Elderly or children present',
      'Road access blocked',
      'Critical medical emergency',
      'Power lines down',
    ],
    Flood: [
      'Rising floodwater',
      'People trapped on roof',
      'Elderly residents need help',
      'Road completely submerged',
      'Water entered homes',
    ],
    Fire: [
      'Flames spreading fast',
      'Dense smoke inhalation hazard',
      'Trapped on upper floors',
      'Exit staircase blocked by fire',
      'Chemical fumes / burn victims',
    ],
    Earthquake: [
      'Building partially collapsed',
      'Victims trapped under rubble',
      'Strong aftershocks shaking',
      'Gas leak / smell detected',
      'Deep fissures on road',
    ],
    Cyclone: [
      'Roofs blown off',
      'Uprooted trees blocking roads',
      'Power poles and wires down',
      'Extreme wind gusts & debris',
      'Storm surge coastal flooding',
    ],
  }

  const currentQuickPhrases = quickPhrasesByDisaster[disasterType] || quickPhrasesByDisaster['Auto-Detect']

  function appendQuickPhrase(phrase) {
    setDescription((prev) => (prev ? `${prev}, ${phrase}` : phrase))
  }

  function handleAutoGps() {
    if (!navigator.geolocation) {
      setError('Geolocation is not supported by your browser.')
      return
    }

    setIsDetectingGps(true)
    setError('')

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude, longitude } = pos.coords
        setLocation(`GPS: ${latitude.toFixed(5)}, ${longitude.toFixed(5)}`)
        setIsDetectingGps(false)
      },
      (err) => {
        setIsDetectingGps(false)
        setError(`Unable to retrieve GPS coordinates: ${err.message}`)
      },
      { timeout: 8000, enableHighAccuracy: true },
    )
  }

  // Auto-refresh tracked report status without exposing any private information or sockets
  useEffect(() => {
    const token = trackedReport?.tracking_token || submissionResult?.tracking_token
    if (!token) return

    const interval = setInterval(async () => {
      try {
        const data = await trackEmergencyReport(token)
        if (data.incident) {
          setTrackedReport(data.incident)
        }
      } catch {
        // Silently preserve current status on transient network glitch
      }
    }, 10000)

    return () => clearInterval(interval)
  }, [trackedReport?.tracking_token, submissionResult?.tracking_token])

  async function handleReportSubmit(e) {
    e.preventDefault()
    if (location.trim().length < 2) {
      setError('Please provide a valid location or landmark.')
      return
    }
    if (description.trim().length < 10) {
      setError('Please describe the emergency in at least 10 characters.')
      return
    }

    setIsLoading(true)
    setError('')

    try {
      const data = await submitEmergencyReport(location.trim(), description.trim(), imageFile, disasterType)
      setSubmissionResult(data)
      setLocation('')
      setDescription('')
      setImageFile(null)
    } catch (err) {
      setError(err.message || 'Unable to submit emergency report. Please try again.')
    } finally {
      setIsLoading(false)
    }
  }

  async function handleTrackSubmit(e) {
    e.preventDefault()
    if (!trackingIdInput.trim()) {
      setTrackingError('Enter your tracking ID.')
      return
    }

    setIsTrackingLoading(true)
    setTrackingError('')
    setTrackedReport(null)

    try {
      const data = await trackEmergencyReport(trackingIdInput.trim())
      setTrackedReport(data.incident)
    } catch (err) {
      setTrackingError(err.message || 'Report not found. Check your tracking ID.')
    } finally {
      setIsTrackingLoading(false)
    }
  }

  return (
    <div className="citizen-portal-shell">
      <Navbar />

      <div className="citizen-hotline-notice">
        <span>🚨</span>
        <p>
          <strong>Immediate Life Threat?</strong> Call <strong>112 / 911</strong> immediately.
          This portal transmits your report directly into the Command Center triage queue.
        </p>
      </div>

      <main className="citizen-content-container">
        <div className="citizen-tabs-header">
          <button
            type="button"
            className={`tab-btn ${activeTab === 'report' ? 'active' : ''}`}
            onClick={() => setActiveTab('report')}
          >
            Report Emergency
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === 'track' ? 'active' : ''}`}
            onClick={() => setActiveTab('track')}
          >
            Track My Report
          </button>
        </div>

        {activeTab === 'report' && (
          <section className="portal-card" aria-labelledby="report-form-title">
            {!submissionResult ? (
              <>
                <div className="card-header-clean">
                  <span className="portal-tag">CITIZEN EMERGENCY REPORT</span>
                  <h1 id="report-form-title">Submit Incident Report</h1>
                  <p>Provide verified on-the-ground details to assist dispatch triage.</p>
                </div>

                {error && <div className="alert-message error" role="alert">{error}</div>}

                <form onSubmit={handleReportSubmit} className="citizen-form">
                  <div className="form-group">
                    <label htmlFor="citizen-disaster">Disaster Category</label>
                    <select
                      id="citizen-disaster"
                      className="form-input"
                      value={disasterType}
                      onChange={(e) => setDisasterType(e.target.value)}
                    >
                      <option value="Auto-Detect">Auto-Detect (AI Classification)</option>
                      <option value="Flood">🌊 Flood (Water / Inundation)</option>
                      <option value="Fire">🔥 Fire (Structural / Wildfire)</option>
                      <option value="Earthquake">🏚️ Earthquake (Tremors / Collapse)</option>
                      <option value="Cyclone">🌀 Cyclone (Gale Storm / Flying Debris)</option>
                    </select>
                  </div>

                  <div className="form-group">
                    <div className="label-with-action">
                      <label htmlFor="citizen-location">Location / Address</label>
                      <button
                        type="button"
                        className="gps-btn"
                        onClick={handleAutoGps}
                        disabled={isDetectingGps}
                      >
                        {isDetectingGps ? 'Locating…' : '📍 Auto-detect GPS'}
                      </button>
                    </div>
                    <input
                      id="citizen-location"
                      type="text"
                      className="form-input"
                      placeholder="e.g. Connaught Place, New Delhi or landmark"
                      value={location}
                      onChange={(e) => setLocation(e.target.value)}
                      required
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="citizen-description">Emergency Situation & Details</label>
                    <textarea
                      id="citizen-description"
                      className="form-textarea"
                      rows={4}
                      placeholder="Describe what is happening: water level, number of people trapped, elderly or children present..."
                      value={description}
                      onChange={(e) => setDescription(e.target.value)}
                      required
                    />

                    <div className="quick-tags-container">
                      <span className="quick-tags-label">Quick add:</span>
                      {currentQuickPhrases.map((phrase) => (
                        <button
                          key={phrase}
                          type="button"
                          className="quick-tag-chip"
                          onClick={() => appendQuickPhrase(phrase)}
                        >
                          + {phrase}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="form-group">
                    <label>Ground Photo (Optional)</label>
                    <ImageUpload
                      selectedFile={imageFile}
                      onImageSelect={setImageFile}
                      onImageClear={() => setImageFile(null)}
                      disabled={isLoading}
                    />
                  </div>

                  <button
                    type="submit"
                    className="submit-emergency-btn"
                    disabled={isLoading}
                  >
                    {isLoading ? 'ANALYZING & TRANSMITTING…' : 'TRANSMIT EMERGENCY REPORT'}
                  </button>
                </form>

                <div className="sos-upcoming-box">
                  <div className="sos-badge">UPCOMING FEATURE (PHASE 3)</div>
                  <h3>One-Tap SOS Panic Button</h3>
                  <p>
                    Automatic emergency transmission with continuous GPS beaconing is in development for low-bandwidth devices.
                  </p>
                </div>
              </>
            ) : (
              <div className="submission-success-view">
                <div className="success-icon-badge" aria-hidden="true">✓</div>
                <h2>Report Transmitted to Command Center</h2>
                <p>Your emergency has been registered in the active triage response queue.</p>

                <div className="tracking-code-card">
                  <span className="tracking-label">YOUR PRIVATE TRACKING ID</span>
                  <strong className="tracking-id-value">
                    {submissionResult.tracking_token || `CM-${submissionResult.id}`}
                  </strong>
                  <p className="tracking-hint">Save this ID to track rescue status privately.</p>
                </div>

                <div className="triage-status-preview">
                  <div className="triage-pill-header">
                    <span>DISASTER & TRIAGE:</span>
                    <span className="disaster-tag-badge" style={{ padding: '0.2rem 0.5rem', background: 'rgba(255,255,255,0.08)', borderRadius: '4px', fontSize: '0.85rem' }}>
                      {submissionResult.disaster === 'Fire' && '🔥 '}
                      {submissionResult.disaster === 'Earthquake' && '🏚️ '}
                      {submissionResult.disaster === 'Cyclone' && '🌀 '}
                      {(!submissionResult.disaster || submissionResult.disaster === 'Flood') && '🌊 '}
                      {submissionResult.disaster || 'Flood'}
                    </span>
                    <strong className={`status-pill ${String(submissionResult.severity || 'moderate').toLowerCase()}`}>
                      {submissionResult.severity || 'Moderate'} Priority
                    </strong>
                  </div>
                  <p className="triage-recommendation">
                    <strong>Recommended Action:</strong> {submissionResult.recommendation}
                  </p>
                </div>

                <div className="citizen-safety-steps">
                  <h4>Immediate Safety Recommendations:</h4>
                  <ul>
                    <li>Move to higher ground or upper floor if water is rising.</li>
                    <li>Avoid touching electrical outlets, fallen cables, or submerged wiring.</li>
                    <li>Keep your mobile device battery conserved for rescue coordinator contact.</li>
                  </ul>
                </div>

                <div style={{ display: 'flex', gap: '0.75rem', marginTop: '1rem', flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="btn-new-report"
                    onClick={() => {
                      setTrackingIdInput(submissionResult.tracking_token)
                      setTrackedReport(submissionResult)
                      setActiveTab('track')
                    }}
                  >
                    Track Status Live →
                  </button>
                  <button
                    type="button"
                    className="btn-new-report"
                    style={{ background: 'rgba(255,255,255,0.08)' }}
                    onClick={() => setSubmissionResult(null)}
                  >
                    Submit Another Report
                  </button>
                </div>
              </div>
            )}
          </section>
        )}

        {activeTab === 'track' && (
          <section className="portal-card" aria-labelledby="track-heading">
            <div className="card-header-clean">
              <span className="portal-tag">STATUS INQUIRY</span>
              <h1 id="track-heading">Track Emergency Status</h1>
              <p>Enter your private tracking ID to see live response updates.</p>
            </div>

            {trackingError && <div className="alert-message error" role="alert">{trackingError}</div>}

            <form onSubmit={handleTrackSubmit} className="citizen-form">
              <div className="form-group">
                <label htmlFor="tracking-id-input">Tracking Code</label>
                <input
                  id="tracking-id-input"
                  type="text"
                  className="form-input"
                  placeholder="e.g. CM-7A2F4B8C1E0D"
                  value={trackingIdInput}
                  onChange={(e) => setTrackingIdInput(e.target.value.toUpperCase())}
                  required
                />
              </div>

              <button
                type="submit"
                className="submit-emergency-btn"
                disabled={isTrackingLoading}
              >
                {isTrackingLoading ? 'FETCHING STATUS…' : 'CHECK STATUS'}
              </button>
            </form>

            {trackedReport && (
              <div className="tracked-result-card">
                <div className="tracked-header">
                  <div>
                    <span className="tracked-token-pill">{trackedReport.tracking_token}</span>
                    <h3>{trackedReport.location}</h3>
                    <small style={{ color: '#38bdf8', fontSize: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                      <span style={{ display: 'inline-block', width: '6px', height: '6px', borderRadius: '50%', backgroundColor: '#22c55e' }} />
                      Auto-refreshing status
                    </small>
                  </div>
                  <span className={`status-badge-live ${String(trackedReport.status || 'reported').toLowerCase()}`}>
                    {String(trackedReport.status || 'reported').toUpperCase()}
                  </span>
                </div>

                <div className="tracked-details-grid">
                  <div>
                    <small>Disaster Type</small>
                    <strong>{trackedReport.disaster || 'Flood'}</strong>
                  </div>
                  <div>
                    <small>Priority Tier</small>
                    <strong className={`severity-text ${String(trackedReport.severity || '').toLowerCase()}`}>
                      {trackedReport.severity || 'Moderate'}
                    </strong>
                  </div>
                  <div>
                    <small>Crisis Score</small>
                    <strong>{trackedReport.crisis_score ?? '—'}/100</strong>
                  </div>
                </div>

                <div className="tracked-actions">
                  <small>Operational Guidance</small>
                  <p>{trackedReport.recommendation || 'Report logged. Awaiting field triage confirmation.'}</p>
                </div>
              </div>
            )}
          </section>
        )}
      </main>
    </div>
  )
}

