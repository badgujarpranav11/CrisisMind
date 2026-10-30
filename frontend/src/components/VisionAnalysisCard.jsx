import './VisionAnalysisCard.css'

function VisionAnalysisCard({ analysis }) {
  if (!analysis) return null
  const isFallback = analysis.confidence === 0 && analysis.damage_level === 'Not assessed'

  return (
    <section className="vision-analysis-card" aria-labelledby="vision-analysis-title">
      <div className="vision-card-heading">
        <div><p className="eyebrow">GEMINI VISION</p><h3 id="vision-analysis-title">Image Analysis</h3></div>
        <span className={isFallback ? 'vision-source fallback' : 'vision-source'}>{isFallback ? 'SAFE FALLBACK' : 'VISUAL INTELLIGENCE'}</span>
      </div>
      <div className="vision-metrics">
        <div><span>⚠ Damage level</span><strong>{analysis.damage_level}</strong></div>
        <div><span>≈ Flood probability</span><strong>{analysis.flood_probability}%</strong></div>
        <div><span>◉ Visual severity</span><strong>{analysis.visual_severity}</strong></div>
        <div><span>✓ Confidence</span><strong>{analysis.confidence}%</strong></div>
      </div>
      <div className="vision-counts">
        <span>People visible <b>{analysis.people_visible}</b></span>
        <span>Vehicles visible <b>{analysis.vehicles_visible}</b></span>
        <span>Buildings affected <b>{analysis.buildings_affected}</b></span>
        <span>Road blocked <b>{analysis.road_blocked ? 'Yes' : 'No'}</b></span>
      </div>
      <div className="vision-reasoning"><h4>✦ Visual reasoning</h4><ul>{analysis.reasoning.map((reason) => <li key={reason}>{reason}</li>)}</ul></div>
    </section>
  )
}

export default VisionAnalysisCard
