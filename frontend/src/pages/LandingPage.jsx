import { Link } from 'react-router-dom'
import Navbar from '../components/Navbar.jsx'
import './LandingPage.css'

export default function LandingPage() {
  const stats = [
    { label: 'Triage Pipeline', value: 'Sub-Second', desc: 'Deterministic local rule pipeline' },
    { label: 'Hazard Scopes', value: '4 Disasters', desc: 'Flood, Fire, Quake, Cyclone' },
    { label: 'Decision Logic', value: 'Explainable', desc: 'Transparent multi-factor breakdown' },
    { label: 'Priority Scale', value: '0–100', desc: 'Calibrated 5-factor scoring model' },
  ]

  const features = [
    {
      icon: '⚡',
      title: 'Real-Time AI Triage',
      desc: 'Instant classification of disaster type, people at risk, and urgency using Google Gemini with deterministic rule fallbacks.',
    },
    {
      icon: '📸',
      title: 'Multimodal Damage Assessment',
      desc: 'Computer vision extracts water submergence, road accessibility, and structural hazards directly from uploaded field photos.',
    },
    {
      icon: '🚑',
      title: 'Proximity Resource Dispatch',
      desc: 'Automatic Haversine routing connects crisis incidents with the nearest available rescue teams, ambulances, and supply vehicles.',
    },
    {
      icon: '🔬',
      title: 'What-If Crisis Simulator',
      desc: 'Simulate cascading disaster scenarios—water level increases, road blockages—to preview priority changes before dispatching.',
    },
    {
      icon: '🤝',
      title: 'Volunteer & Field Coordination',
      desc: 'Disaster-specific skill matching, commander verification workflows, and safe simulated task dispatch for community responders.',
    },
  ]

  return (
    <div className="landing-page-container">
      <Navbar />

      <section className="disclaimer-banner" role="alert">
        <span className="disclaimer-icon" aria-hidden="true">⚠</span>
        <p>
          <strong>Immediate Life Threat?</strong> If you are in urgent, life-threatening danger, call <strong>112 / 911</strong> directly.
          CrisisMind provides digital coordination and decision-support to assist rescue agencies.
        </p>
      </section>

      <main className="landing-hero">
        <div className="hero-badge">
          <span className="badge-sparkle">✦</span>
          <span>URBAN FLOOD & DISASTER RESPONSE PLATFORM</span>
        </div>

        <h1 className="hero-title">
          Respond with clarity when <br />
          <span className="gradient-text">every second counts.</span>
        </h1>

        <p className="hero-subtitle">
          CrisisMind bridges citizens in distress with emergency dispatch commanders.
          Powered by transparent, multi-factor AI triage, ground-level vision analysis, and live geospatial tracking.
        </p>

        <div className="hero-cta-group">
          <Link to="/report" className="cta-btn primary-cta">
            <span className="cta-icon" aria-hidden="true">🚨</span>
            <div>
              <strong>Report Emergency</strong>
              <small>Citizen Reporting Portal</small>
            </div>
          </Link>

          <Link to="/volunteer/register" className="cta-btn tertiary-cta">
            <span className="cta-icon" aria-hidden="true">🤝</span>
            <div>
              <strong>Join Volunteer Corps</strong>
              <small>Community Relief Network</small>
            </div>
          </Link>

          <Link to="/dashboard" className="cta-btn secondary-cta">
            <span className="cta-icon" aria-hidden="true">🛡</span>
            <div>
              <strong>Command Center</strong>
              <small>Authorized Responder Login</small>
            </div>
          </Link>
        </div>

        <section className="landing-stats-grid" aria-label="System Performance Metrics">
          {stats.map((stat) => (
            <div className="landing-stat-card" key={stat.label}>
              <strong className="stat-number">{stat.value}</strong>
              <span className="stat-name">{stat.label}</span>
              <p className="stat-desc">{stat.desc}</p>
            </div>
          ))}
        </section>

        <section className="features-showcase" aria-labelledby="features-heading">
          <div className="section-label">CAPABILITIES</div>
          <h2 id="features-heading">Built for High-Stakes Emergency Operations</h2>

          <div className="features-grid">
            {features.map((feature) => (
              <article className="feature-card" key={feature.title}>
                <span className="feature-icon" aria-hidden="true">{feature.icon}</span>
                <h3>{feature.title}</h3>
                <p>{feature.desc}</p>
              </article>
            ))}
          </div>
        </section>
      </main>

      <footer className="landing-footer">
        <p>© 2026 CrisisMind Platform · AI-Assisted Disaster Intelligence & Decision Support.</p>
        <p className="footer-disclaimer">
          Designed for emergency disaster response teams. Not a replacement for formal 911 / 112 emergency telecommunications dispatch.
        </p>
      </footer>
    </div>
  )
}

