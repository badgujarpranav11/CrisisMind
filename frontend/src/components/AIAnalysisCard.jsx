import './AIAnalysisCard.css'

const icons = {
  disaster: '⌁',
  severity: '⚠',
  confidence: '◉',
  urgency: '⏱',
  resources: '▣',
  actions: '→',
  reasoning: '✦',
}

function AIAnalysisCard({ intelligence }) {
  if (!intelligence) return null

  const isGemini = intelligence.provider === 'gemini'

  return (
    <section className="ai-analysis-card" aria-labelledby="ai-analysis-title">
      <div className="ai-analysis-heading">
        <div>
          <p className="eyebrow">EMERGENCY INTELLIGENCE</p>
          <h3 id="ai-analysis-title">AI Analysis</h3>
        </div>
        <span className={`ai-source ${isGemini ? 'gemini' : 'fallback'}`}>
          {isGemini ? 'GEMINI AI' : 'SAFE FALLBACK'}
        </span>
      </div>

      <div className="ai-metrics">
        <div><span>{icons.disaster} Disaster Type</span><strong>{intelligence.disaster_type}</strong></div>
        <div><span>{icons.severity} Severity</span><strong>{intelligence.severity}</strong></div>
        <div><span>{icons.confidence} Confidence</span><strong>{intelligence.confidence}%</strong></div>
        <div><span>{icons.urgency} Urgency</span><strong>{intelligence.urgency}</strong></div>
      </div>

      <div className="ai-response-grid">
        <div className="ai-list-card">
          <h4>{icons.resources} Recommended Resources</h4>
          <ul>{intelligence.recommended_resources.map((resource) => <li key={resource}>{resource}</li>)}</ul>
        </div>
        <div className="ai-list-card">
          <h4>{icons.actions} Recommended Actions</h4>
          <ul>{intelligence.recommended_actions.map((action) => <li key={action}>{action}</li>)}</ul>
        </div>
      </div>

      <div className="ai-reasoning">
        <h4>{icons.reasoning} Why Gemini prioritized this report</h4>
        <ul>{intelligence.reasoning.map((reason) => <li key={reason}>{reason}</li>)}</ul>
        <p><b>Estimated response:</b> {intelligence.estimated_response_time}</p>
      </div>
    </section>
  )
}

export default AIAnalysisCard
