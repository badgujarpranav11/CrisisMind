import { useState } from 'react'
import { Link } from 'react-router-dom'
import Navbar from '../components/Navbar.jsx'
import { registerVolunteer } from '../services/apiService.js'
import './VolunteerRegistration.css'

const AVAILABLE_SKILLS = [
  { id: 'first_aid', label: 'First Aid & Medical Triage', icon: '🩹', desc: 'CPR, basic trauma care, casualty stabilization' },
  { id: 'logistics', label: 'Supply & Logistics Support', icon: '📦', desc: 'Relief distribution, supply warehouse sorting' },
  { id: 'communications', label: 'Emergency Communications', icon: '📻', desc: 'Ham radio, messaging relay, dispatch runners' },
  { id: 'evacuation_support', label: 'Evacuation Guidance', icon: '🚶', desc: 'Assembly point direction, assisting vulnerable persons' },
  { id: 'technical_support', label: 'Technical & Power', icon: '⚡', desc: 'Generators, temporary lighting, drone reconnaissance' },
  { id: 'shelter_support', label: 'Shelter Management', icon: '⛺', desc: 'Relief camp intake, bedding, water distribution' },
  { id: 'debris_clearance', label: 'Debris & Tree Clearance', icon: '🪓', desc: 'Chainsaw clearance, path opening (outside power lines)' },
  { id: 'boat_support', label: 'Boat & Marine Support', icon: '🚤', desc: 'Certified inflatable / motorized boat handling' },
]

export default function VolunteerRegistration() {
  const [formData, setFormData] = useState({
    displayName: '',
    email: '',
    phone: '',
    serviceArea: '',
    latitude: '',
    longitude: '',
    skills: ['first_aid'],
    certifications: '',
    notes: '',
    username: '',
    password: '',
  })

  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')
  const [registeredResult, setRegisteredResult] = useState(null)

  const handleSkillToggle = (skillId) => {
    setFormData((prev) => {
      const exists = prev.skills.includes(skillId)
      const newSkills = exists
        ? prev.skills.filter((s) => s !== skillId)
        : [...prev.skills, skillId]
      return { ...prev, skills: newSkills }
    })
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    if (formData.skills.length === 0) {
      setError('Please select at least one emergency response skill.')
      return
    }

    setIsLoading(true)

    try {
      const payload = {
        username: formData.username.trim(),
        password: formData.password,
        display_name: formData.displayName.trim(),
        email: formData.email.trim(),
        phone: formData.phone.trim() || null,
        service_area: formData.serviceArea.trim(),
        latitude: formData.latitude ? parseFloat(formData.latitude) : null,
        longitude: formData.longitude ? parseFloat(formData.longitude) : null,
        skills: formData.skills,
        certifications: formData.certifications.trim(),
        notes: formData.notes.trim(),
      }

      const res = await registerVolunteer(payload)
      setRegisteredResult(res)
    } catch (err) {
      setError(err.message || 'Registration failed. Please check your inputs.')
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="volunteer-registration-page">
      <Navbar />

      <main className="volunteer-registration-container">
        <header className="registration-hero">
          <span className="hero-badge">🤝 CRISISMIND FIELD CORPS</span>
          <h1>Community Volunteer Registration</h1>
          <p className="hero-subtext">
            Join the coordinated emergency volunteer roster. Provide your skills, general service area, and training
            to support authorized disaster relief and simulation drills.
          </p>

          <div className="simulation-notice-banner" role="note">
            <span className="banner-icon" aria-hidden="true">⚠️</span>
            <div>
              <strong>DEMO & SIMULATION DRILL ENVIRONMENT</strong>
              <p>
                CrisisMind is an educational and emergency decision-support prototype. Submitting this profile
                registers you for simulated scenario drills and decision exercises. No live dispatch or hazardous deployment occurs.
              </p>
            </div>
          </div>
        </header>

        {registeredResult ? (
          <article className="registration-success-card" aria-live="polite">
            <div className="success-icon" aria-hidden="true">📋</div>
            <h2>Registration Submitted Successfully!</h2>
            <p className="success-intro">
              Thank you for volunteering, <strong>{formData.displayName}</strong>. Your profile has been created with
              ID <strong>#{registeredResult.volunteer_id}</strong>.
            </p>

            <div className="status-callout pending">
              <span className="status-dot-amber" />
              <div>
                <strong>CURRENT STATUS: PENDING COMMANDER VERIFICATION</strong>
                <p>
                  For safety and role integrity, newly registered volunteers cannot be dispatched until an authorized
                  emergency commander verifies your profile and credentials in the Command Center queue.
                </p>
              </div>
            </div>

            <div className="next-steps-panel">
              <h3>What happens next?</h3>
              <ul>
                <li>Authorized duty officers review your selected skills and service area.</li>
                <li>Once approved, you will appear in the active dispatcher roster.</li>
                <li>You can log in to your Volunteer Portal to manage your on-duty availability and view assigned simulation tasks.</li>
              </ul>
            </div>

            <div className="success-actions">
              <Link to="/login" className="btn-primary">
                Proceed to Login
              </Link>
              <Link to="/" className="btn-secondary">
                Return to Home
              </Link>
            </div>
          </article>
        ) : (
          <form className="registration-form" onSubmit={handleSubmit}>
            {error && (
              <div className="form-error-alert" role="alert">
                <span>⚠️</span> {error}
              </div>
            )}

            <section className="form-section">
              <h2>1. Personal & Contact Information</h2>
              <p className="section-note">
                Contact information is strictly restricted to verified emergency commanders and will never be shown on public maps.
              </p>

              <div className="form-row">
                <div className="form-group">
                  <label htmlFor="displayName">Full Display Name *</label>
                  <input
                    id="displayName"
                    type="text"
                    required
                    placeholder="e.g. Dr. Kavita Raman"
                    value={formData.displayName}
                    onChange={(e) => setFormData({ ...formData, displayName: e.target.value })}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="email">Email Address *</label>
                  <input
                    id="email"
                    type="email"
                    required
                    placeholder="kavita@domain.org"
                    value={formData.email}
                    onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label htmlFor="phone">Phone / Mobile (Optional)</label>
                  <input
                    id="phone"
                    type="tel"
                    placeholder="+91-98765-43210"
                    value={formData.phone}
                    onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="serviceArea">General Service Area / Locality *</label>
                  <input
                    id="serviceArea"
                    type="text"
                    required
                    placeholder="e.g. North Delhi / Rohini Sector 15"
                    value={formData.serviceArea}
                    onChange={(e) => setFormData({ ...formData, serviceArea: e.target.value })}
                  />
                  <small className="field-hint">Neighborhood centroid. Do not enter exact house or flat number.</small>
                </div>
              </div>

              <div className="form-row coords-row">
                <div className="form-group">
                  <label htmlFor="latitude">Approximate Latitude (Optional)</label>
                  <input
                    id="latitude"
                    type="number"
                    step="0.01"
                    placeholder="28.71"
                    value={formData.latitude}
                    onChange={(e) => setFormData({ ...formData, latitude: e.target.value })}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="longitude">Approximate Longitude (Optional)</label>
                  <input
                    id="longitude"
                    type="number"
                    step="0.01"
                    placeholder="77.12"
                    value={formData.longitude}
                    onChange={(e) => setFormData({ ...formData, longitude: e.target.value })}
                  />
                </div>
              </div>
            </section>

            <section className="form-section">
              <h2>2. Emergency Skills & Capabilities</h2>
              <p className="section-note">
                Select all areas you are capable and willing to support. Disaster dispatch matching checks these skills.
              </p>

              <div className="skills-grid" role="group" aria-label="Volunteer skills selection">
                {AVAILABLE_SKILLS.map((skill) => {
                  const isChecked = formData.skills.includes(skill.id)
                  return (
                    <label
                      key={skill.id}
                      className={`skill-card ${isChecked ? 'selected' : ''}`}
                    >
                      <input
                        type="checkbox"
                        checked={isChecked}
                        onChange={() => handleSkillToggle(skill.id)}
                      />
                      <span className="skill-icon" aria-hidden="true">{skill.icon}</span>
                      <div className="skill-info">
                        <strong>{skill.label}</strong>
                        <p>{skill.desc}</p>
                      </div>
                    </label>
                  )
                })}
              </div>
            </section>

            <section className="form-section">
              <h2>3. Certifications & Equipment</h2>

              <div className="form-group">
                <label htmlFor="certifications">Relevant Certifications / Training</label>
                <input
                  id="certifications"
                  type="text"
                  placeholder="e.g. Red Cross First Aid, Amateur Radio License, Swiftwater Rescue Lv 1"
                  value={formData.certifications}
                  onChange={(e) => setFormData({ ...formData, certifications: e.target.value })}
                />
              </div>

              <div className="form-group">
                <label htmlFor="notes">Available Equipment or Relevant Notes</label>
                <textarea
                  id="notes"
                  rows={3}
                  placeholder="e.g. Owns 4x4 pickup, portable inverter, chain saw, medical bag..."
                  value={formData.notes}
                  onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
                />
              </div>
            </section>

            <section className="form-section">
              <h2>4. Volunteer Account Credentials</h2>
              <p className="section-note">
                Used to log into your Volunteer Portal to update your availability and view assigned tasks.
              </p>

              <div className="form-row">
                <div className="form-group">
                  <label htmlFor="username">Username *</label>
                  <input
                    id="username"
                    type="text"
                    required
                    minLength={3}
                    placeholder="e.g. kavita_firstaid"
                    value={formData.username}
                    onChange={(e) => setFormData({ ...formData, username: e.target.value })}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="password">Password *</label>
                  <input
                    id="password"
                    type="password"
                    required
                    minLength={6}
                    placeholder="Minimum 6 characters"
                    value={formData.password}
                    onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                  />
                </div>
              </div>
            </section>

            <div className="form-submit-footer">
              <button
                type="submit"
                className="btn-submit-registration"
                disabled={isLoading}
              >
                {isLoading ? 'Submitting Registration...' : 'Submit Volunteer Profile'}
              </button>
              <p className="privacy-commitment">
                🔒 Privacy Guarantee: Full residential addresses are never gathered. Service areas are approximated for public safety.
              </p>
            </div>
          </form>
        )}
      </main>
    </div>
  )
}

