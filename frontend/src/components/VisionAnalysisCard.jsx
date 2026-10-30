import './VisionAnalysisCard.css'

function VisionAnalysisCard({ analysis, visionAnalysis }) {
  const data = analysis || visionAnalysis
  if (!data) return null
  const isFallback = data.confidence === 0 && data.damage_level === 'Not assessed'

  return (
    <section className="vision-analysis-card" aria-labelledby="vision-analysis-title">
      <div className="vision-card-heading">
        <div><p className="eyebrow">GEMINI VISION</p><h3 id="vision-analysis-title">Image Analysis</h3></div>
        <span className={isFallback ? 'vision-source fallback' : 'vision-source'}>{isFallback ? 'SAFE FALLBACK' : 'VISUAL INTELLIGENCE'}</span>
      </div>
      <div className="vision-metrics">
        <div><span>⚠ Damage level</span><strong>{data.damage_level}</strong></div>
        <div><span>≈ Flood probability</span><strong>{data.flood_probability}%</strong></div>
        <div><span>◉ Visual severity</span><strong>{data.visual_severity}</strong></div>
        <div><span>✓ Confidence</span><strong>{data.confidence}%</strong></div>
      </div>
      <div className="vision-counts">
        <span>People visible <b>{data.people_visible}</b></span>
        <span>Vehicles visible <b>{data.vehicles_visible}</b></span>
        <span>Buildings affected <b>{data.buildings_affected}</b></span>
        <span>Road blocked <b>{data.road_blocked ? 'Yes' : 'No'}</b></span>
      </div>
      <div className="vision-reasoning"><h4>✦ Visual reasoning</h4><ul>{(data.reasoning || []).map((reason) => <li key={reason}>{reason}</li>)}</ul></div>
    </section>
  )
}

export default VisionAnalysisCard
