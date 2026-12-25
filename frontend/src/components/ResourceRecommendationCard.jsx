import './ResourceRecommendationCard.css'

const icons = {
  Ambulance: '✚',
  'Rescue Boat': '🚤',
  'Fire Brigade': '🚒',
  Shelter: '⌂',
}

function ResourceRecommendationCard({ recommendation, riskLevel, isEmergency = false }) {
  if (!recommendation) return null

  const tone = String(riskLevel || 'MODERATE').toLowerCase()
  const distance = typeof recommendation.distance_km === 'number'
    ? `${recommendation.distance_km.toFixed(1)} km`
    : 'Distance unavailable'

  return (
    <section className={`resource-recommendation-card ${tone} ${isEmergency ? 'emergency-highlight' : ''}`} aria-labelledby="smart-resource-title">
      <div className="smart-resource-heading">
        <div><p className="eyebrow">SMART DISPATCH</p><h3 id="smart-resource-title">Best Resource Recommendation</h3></div>
        <span>DEMO DATA</span>
      </div>
      <div className="smart-resource-main">
        <span className="smart-resource-icon" aria-hidden="true">{icons[recommendation.recommended_resource] || 'R'}</span>
        <div><strong>{recommendation.recommended_resource}</strong><span>{recommendation.resource_id || 'No asset currently available'}</span></div>
      </div>
      <div className="smart-resource-metrics"><span>⏱ ETA <b>{recommendation.eta}</b></span><span>⌖ Distance <b>{distance}</b></span></div>
      <p className="smart-resource-reason"><b>Why this resource:</b> {recommendation.reason}</p>
    </section>
  )
}

export default ResourceRecommendationCard
