import React, { useState } from 'react'
import './VoiceReviewPanel.css'

export default function VoiceReviewPanel({
  extractedData,
  onApplyToReport,
  onReturnToTranscript,
  disabled = false,
}) {
  const [disasterType, setDisasterType] = useState(
    extractedData?.disaster_type || 'Auto-Detect',
  )
  const [location, setLocation] = useState(extractedData?.location || '')
  const [description, setDescription] = useState(
    extractedData?.incident_description || extractedData?.raw_transcript || '',
  )
  const [peopleAffected, setPeopleAffected] = useState(
    extractedData?.people_affected !== null && extractedData?.people_affected !== undefined
      ? String(extractedData.people_affected)
      : '',
  )
  const [peopleTrapped, setPeopleTrapped] = useState(
    extractedData?.people_trapped !== null && extractedData?.people_trapped !== undefined
      ? String(extractedData.people_trapped)
      : '',
  )
  const [urgency, setUrgency] = useState(extractedData?.urgency || 'Moderate')
  const [roadAccessibility, setRoadAccessibility] = useState(
    extractedData?.road_accessibility || 'Unknown',
  )
  const [vulnerableGroups, setVulnerableGroups] = useState(
    Array.isArray(extractedData?.vulnerable_people)
      ? [...extractedData.vulnerable_people]
      : [],
  )

  if (!extractedData) return null

  const isLocationMissing = !location.trim()
  const isPeopleMissing = peopleAffected === ''
  const confidencePercent = Math.round((extractedData.confidence || 0.7) * 100)

  function toggleVulnerableGroup(group) {
    setVulnerableGroups((prev) =>
      prev.includes(group) ? prev.filter((g) => g !== group) : [...prev, group],
    )
  }

  function handleConfirmApply() {
    // Build clean consolidated description including extracted facts
    let finalDesc = description.trim()
    const extras = []
    if (peopleTrapped.trim()) {
      extras.push(`Trapped: ${peopleTrapped} people`)
    }
    if (vulnerableGroups.length > 0) {
      extras.push(`Vulnerable groups: ${vulnerableGroups.join(', ')}`)
    }
    if (roadAccessibility && roadAccessibility !== 'Unknown') {
      extras.push(`Road access: ${roadAccessibility}`)
    }

    if (extras.length > 0 && !finalDesc.includes('Road access:') && !finalDesc.includes('Trapped:')) {
      finalDesc = `${finalDesc}\n[Extracted Facts: ${extras.join(' | ')}]`
    }

    onApplyToReport({
      disasterType,
      location: location.trim(),
      description: finalDesc,
      peopleAffected: peopleAffected ? parseInt(peopleAffected, 10) : null,
      urgency,
      roadAccessibility,
      rawTranscript: extractedData.raw_transcript,
    })
  }

  return (
    <div className="voice-review-panel" role="region" aria-label="AI Voice Extraction Review">
      <div className="vr-review-header">
        <div className="vr-review-title">
          <span className="vr-sparkle-icon" aria-hidden="true">✨</span>
          <div>
            <h4>AI Emergency Extraction Review</h4>
            <p className="vr-review-subtitle">
              Verify, correct, or enhance the information extracted from your voice recording.
            </p>
          </div>
        </div>

        <div className="vr-review-meta">
          <span
            className={`vr-provider-badge ${
              extractedData.provider === 'gemini' ? 'provider-gemini' : 'provider-fallback'
            }`}
          >
            {extractedData.provider === 'gemini' ? '🤖 Gemini 2.5 Flash' : '⚙️ Rule Engine (Fallback)'}
          </span>
          <span
            className={`vr-confidence-pill ${
              confidencePercent >= 75
                ? 'conf-high'
                : confidencePercent >= 50
                ? 'conf-med'
                : 'conf-low'
            }`}
            title="AI Extraction Confidence Score"
          >
            {confidencePercent}% Confidence
          </span>
          <span className="vr-lang-badge">
            {extractedData.language === 'mr-IN'
              ? 'मराठी (mr)'
              : extractedData.language === 'hi-IN'
              ? 'हिन्दी (hi)'
              : 'English (en)'}
          </span>
        </div>
      </div>

      {/* Safety Notice */}
      <div className="vr-safety-banner" role="note">
        <strong>⚠️ Decision-Support Assistance:</strong> Information extracted by AI must be reviewed and confirmed by you. AI does not automatically dispatch responders or issue official alerts.
      </div>

      {/* Missing Information & Clarification Alert */}
      {extractedData.missing_information && extractedData.missing_information.length > 0 && (
        <div className="vr-missing-banner" role="alert">
          <div className="vr-missing-header">
            <span className="vr-warning-icon" aria-hidden="true">❓</span>
            <strong>Important Emergency Details Missing from Voice Recording:</strong>
          </div>
          <div className="vr-missing-tags">
            {extractedData.missing_information.map((item) => (
              <span key={item} className="vr-missing-chip">
                {item === 'location'
                  ? '📍 Missing Location'
                  : item === 'people_affected'
                  ? '👥 Missing People Count'
                  : item === 'road_accessibility'
                  ? '🛣️ Unknown Road Status'
                  : `⚠️ ${item}`}
              </span>
            ))}
          </div>

          {extractedData.clarification_questions &&
            extractedData.clarification_questions.length > 0 && (
              <ul className="vr-clarification-list">
                {extractedData.clarification_questions.map((q, idx) => (
                  <li key={idx}>"{q}"</li>
                ))}
              </ul>
            )}
        </div>
      )}

      {/* Editable Fields Grid */}
      <div className="vr-fields-grid">
        {/* Disaster Type */}
        <div className="vr-field-item">
          <label htmlFor="vr-extracted-disaster">Classified Disaster</label>
          <select
            id="vr-extracted-disaster"
            className="vr-field-input"
            value={disasterType}
            onChange={(e) => setDisasterType(e.target.value)}
            disabled={disabled}
          >
            <option value="Auto-Detect">Auto-Detect</option>
            <option value="Flood">🌊 Flood</option>
            <option value="Fire">🔥 Fire</option>
            <option value="Earthquake">🏚️ Earthquake</option>
            <option value="Cyclone">🌀 Cyclone</option>
          </select>
        </div>

        {/* Location */}
        <div className={`vr-field-item ${isLocationMissing ? 'field-highlight-missing' : ''}`}>
          <label htmlFor="vr-extracted-location">
            Location / Landmark
            {isLocationMissing && (
              <span className="field-missing-label"> (Not detected - required)</span>
            )}
          </label>
          <input
            id="vr-extracted-location"
            type="text"
            className="vr-field-input"
            placeholder="e.g. Warje Bridge, Pune or Connaught Place"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            disabled={disabled}
          />
        </div>

        {/* People Affected */}
        <div className={`vr-field-item ${isPeopleMissing ? 'field-highlight-missing' : ''}`}>
          <label htmlFor="vr-extracted-people">
            People Affected
            {isPeopleMissing && (
              <span className="field-missing-label"> (Unspecified)</span>
            )}
          </label>
          <input
            id="vr-extracted-people"
            type="number"
            min="0"
            max="100000"
            className="vr-field-input"
            placeholder="Estimated number of people"
            value={peopleAffected}
            onChange={(e) => setPeopleAffected(e.target.value)}
            disabled={disabled}
          />
        </div>

        {/* People Trapped */}
        <div className="vr-field-item">
          <label htmlFor="vr-extracted-trapped">People Trapped / Stranded</label>
          <input
            id="vr-extracted-trapped"
            type="number"
            min="0"
            max="100000"
            className="vr-field-input"
            placeholder="Count of trapped individuals"
            value={peopleTrapped}
            onChange={(e) => setPeopleTrapped(e.target.value)}
            disabled={disabled}
          />
        </div>

        {/* Urgency */}
        <div className="vr-field-item">
          <label htmlFor="vr-extracted-urgency">Assessed Urgency</label>
          <select
            id="vr-extracted-urgency"
            className="vr-field-input"
            value={urgency}
            onChange={(e) => setUrgency(e.target.value)}
            disabled={disabled}
          >
            <option value="Low">Low</option>
            <option value="Moderate">Moderate</option>
            <option value="High">High</option>
            <option value="Very High">Very High (Life-Threatening)</option>
          </select>
        </div>

        {/* Road Accessibility */}
        <div className="vr-field-item">
          <label htmlFor="vr-extracted-road">Road Accessibility</label>
          <select
            id="vr-extracted-road"
            className="vr-field-input"
            value={roadAccessibility}
            onChange={(e) => setRoadAccessibility(e.target.value)}
            disabled={disabled}
          >
            <option value="Unknown">Not reported / Unknown</option>
            <option value="Clear">Clear / Passable</option>
            <option value="Blocked">Blocked / Fallen Debris</option>
            <option value="Flooded">Flooded / Waterlogged</option>
            <option value="Impassable">Impassable / Bridge Collapsed</option>
          </select>
        </div>
      </div>

      {/* Vulnerable Groups */}
      <div className="vr-vulnerable-section">
        <label className="vr-subheading">Vulnerable Groups Reported:</label>
        <div className="vr-vulnerable-chips">
          {['elderly', 'children', 'infants', 'injured', 'disabled people', 'pregnant women'].map(
            (group) => {
              const isSelected = vulnerableGroups.includes(group)
              return (
                <button
                  key={group}
                  type="button"
                  className={`vr-vuln-chip ${isSelected ? 'active' : ''}`}
                  onClick={() => toggleVulnerableGroup(group)}
                  disabled={disabled}
                >
                  {isSelected ? '✓ ' : '+ '}
                  {group}
                </button>
              )
            },
          )}
        </div>
      </div>

      {/* Incident Description */}
      <div className="vr-desc-section">
        <label htmlFor="vr-extracted-desc" className="vr-subheading">
          Emergency Incident Description (Extracted & Editable):
        </label>
        <textarea
          id="vr-extracted-desc"
          rows={3}
          className="vr-field-textarea"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          disabled={disabled}
        />
        <div className="vr-raw-hint">
          <span>Original Voice Transcript: </span>
          <em>"{extractedData.raw_transcript}"</em>
        </div>
      </div>

      {/* Action Buttons */}
      <div className="vr-review-actions">
        <button
          type="button"
          className="vr-btn-return"
          onClick={onReturnToTranscript}
          disabled={disabled}
        >
          ↩️ Return to Voice Recorder
        </button>

        <button
          type="button"
          className="vr-btn-apply"
          onClick={handleConfirmApply}
          disabled={disabled}
        >
          ✓ Apply to Emergency Report Form
        </button>
      </div>
    </div>
  )
}
