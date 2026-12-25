import { useCallback, useEffect, useState } from 'react'
import Navbar from '../components/Navbar.jsx'
import {
  fetchCurrentWeather,
  fetchMLEvaluation,
  fetchMLModelInfo,
  fetchMLStatus,
  runMLPrediction,
  triggerMLRetrain,
} from '../services/apiService.js'
import { isAuthenticated } from '../services/authService.js'
import './MLIntelligenceLab.css'

const PRESET_LOCATIONS = [
  {
    name: 'Pune Basin (Lowland)',
    lat: 18.5204,
    lon: 73.8567,
    features: {
      rainfall_mm: 85.0,
      temperature_c: 24.5,
      humidity_pct: 88.0,
      river_level_m: 4.8,
      drainage_capacity_pct: 40.0,
      elevation_m: 510.0,
      slope_deg: 2.5,
      soil_saturation_pct: 85.0,
      distance_to_water_m: 120.0,
      historical_flood_occurred: 1,
    },
  },
  {
    name: 'Mumbai Coastal (High Surge)',
    lat: 19.0760,
    lon: 72.8777,
    features: {
      rainfall_mm: 140.0,
      temperature_c: 27.0,
      humidity_pct: 94.0,
      river_level_m: 6.2,
      drainage_capacity_pct: 35.0,
      elevation_m: 12.0,
      slope_deg: 1.2,
      soil_saturation_pct: 95.0,
      distance_to_water_m: 50.0,
      historical_flood_occurred: 1,
    },
  },
  {
    name: 'Bengaluru Plateau (Moderate)',
    lat: 12.9716,
    lon: 77.5946,
    features: {
      rainfall_mm: 35.0,
      temperature_c: 23.0,
      humidity_pct: 70.0,
      river_level_m: 1.5,
      drainage_capacity_pct: 65.0,
      elevation_m: 920.0,
      slope_deg: 5.8,
      soil_saturation_pct: 45.0,
      distance_to_water_m: 650.0,
      historical_flood_occurred: 0,
    },
  },
  {
    name: 'Dry Inland Basin (Safe)',
    lat: 28.6139,
    lon: 77.2090,
    features: {
      rainfall_mm: 8.0,
      temperature_c: 32.0,
      humidity_pct: 35.0,
      river_level_m: 0.8,
      drainage_capacity_pct: 85.0,
      elevation_m: 216.0,
      slope_deg: 3.0,
      soil_saturation_pct: 20.0,
      distance_to_water_m: 2200.0,
      historical_flood_occurred: 0,
    },
  },
]

export default function MLIntelligenceLab() {
  const [selectedPreset, setSelectedPreset] = useState(PRESET_LOCATIONS[0].name)
  const [features, setFeatures] = useState({ ...PRESET_LOCATIONS[0].features })

  // Remote data states
  const [predictionResult, setPredictionResult] = useState(null)
  const [modelInfo, setModelInfo] = useState(null)
  const [evaluationData, setEvaluationData] = useState(null)
  const [serviceStatus, setServiceStatus] = useState(null)

  // Loading & error states
  const [predicting, setPredicting] = useState(false)
  const [fetchingWeather, setFetchingWeather] = useState(false)
  const [retraining, setRetraining] = useState(false)
  const [error, setError] = useState(null)
  const [weatherNotice, setWeatherNotice] = useState(null)

  const isResponder = isAuthenticated()

  // Load model metadata & evaluation on mount
  const loadModelTelemetry = useCallback(async () => {
    try {
      const [info, evalRes, status] = await Promise.all([
        fetchMLModelInfo().catch(() => null),
        fetchMLEvaluation().catch(() => null),
        fetchMLStatus().catch(() => null),
      ])
      if (info) setModelInfo(info)
      if (evalRes) setEvaluationData(evalRes)
      if (status) setServiceStatus(status)
    } catch (err) {
      console.warn('Could not load ML telemetry:', err)
    }
  }, [])

  useEffect(() => {
    loadModelTelemetry()
  }, [loadModelTelemetry])

  function handlePresetChange(e) {
    const name = e.target.value
    setSelectedPreset(name)
    const match = PRESET_LOCATIONS.find((p) => p.name === name)
    if (match) {
      setFeatures({ ...match.features })
      setPredictionResult(null)
      setWeatherNotice(null)
    }
  }

  function handleFeatureChange(field, val) {
    setFeatures((prev) => ({
      ...prev,
      [field]: val === '' ? '' : Number(val),
    }))
  }

  // Pull real-time weather from Open-Meteo for selected preset coordinates
  async function handlePullLiveWeather() {
    const match = PRESET_LOCATIONS.find((p) => p.name === selectedPreset)
    if (!match) return

    setFetchingWeather(true)
    setWeatherNotice(null)
    try {
      const weather = await fetchCurrentWeather({
        latitude: match.lat,
        longitude: match.lon,
        forceRefresh: true,
      })

      if (weather && weather.current) {
        const cur = weather.current
        setFeatures((prev) => ({
          ...prev,
          rainfall_mm: cur.rainfall !== undefined ? cur.rainfall * 24 : prev.rainfall_mm,
          temperature_c: cur.temperature !== null ? cur.temperature : prev.temperature_c,
          humidity_pct: cur.humidity !== null ? cur.humidity : prev.humidity_pct,
        }))
        setWeatherNotice(
          `✓ Updated weather parameters from Open-Meteo for ${match.name} (${weather.data_source})`
        )
      }
    } catch (err) {
      setError(`Failed to retrieve live weather: ${err.message}`)
    } finally {
      setFetchingWeather(false)
    }
  }

  // Execute ML prediction
  async function handlePredict(e) {
    if (e) e.preventDefault()
    setPredicting(true)
    setError(null)
    try {
      const result = await runMLPrediction(features)
      setPredictionResult(result)
    } catch (err) {
      setError(err.message || 'Prediction execution failed.')
    } finally {
      setPredicting(false)
    }
  }

  // Trigger retraining (Admin/Responder)
  async function handleRetrain() {
    if (!window.confirm('Retrain all 3 candidate models on synthetic benchmark with 3,000 samples?')) {
      return
    }
    setRetraining(true)
    setError(null)
    try {
      await triggerMLRetrain({ nSamples: 3000, seed: 42 })
      await loadModelTelemetry()
      alert('Retraining complete! Model metadata and evaluation report updated.')
    } catch (err) {
      setError(`Retraining failed: ${err.message}`)
    } finally {
      setRetraining(false)
    }
  }

  // Simple heuristic risk score estimate for side-by-side comparison
  const heuristicComparison = predictionResult
    ? Math.min(
        100,
        Math.round(
          (features.rainfall_mm / 180) * 40 +
            (features.river_level_m / 8) * 30 +
            ((100 - features.drainage_capacity_pct) / 100) * 15 +
            (features.historical_flood_occurred ? 15 : 0)
        )
      )
    : null

  return (
    <div className="ml-lab-page">
      <Navbar />

      <main className="ml-lab-container">
        {/* Research Disclaimer & Limitations Banner */}
        <div className="ml-disclaimer-banner" role="alert">
          <div className="ml-disclaimer-badge">CRISIS MIND 3.0 ML PIPELINE</div>
          <div className="ml-disclaimer-content">
            <strong>EDUCATIONAL RESEARCH PROTOTYPE:</strong> This machine learning pipeline is trained and validated
            on the <em>CrisisMind Synthetic Hydrology Benchmark v1</em> (3,000 samples). Metrics reflect performance on
            synthetic demonstration data only. This is NOT a certified meteorological flood forecasting engine.
            <span className="synthetic-pill">SYNTHETIC BENCHMARK</span>
          </div>
        </div>

        {/* Top Model Info Bar */}
        <section className="ml-model-bar">
          <div className="model-bar-stat">
            <span className="stat-label">Active Model:</span>
            <strong>{modelInfo?.model_name || 'LogisticRegression'} ({modelInfo?.model_version || 'v1.0.0'})</strong>
          </div>
          <div className="model-bar-stat">
            <span className="stat-label">Holdout Test F1:</span>
            <strong className="stat-highlight">
              {evaluationData?.selected_metrics?.test_macro_f1
                ? (evaluationData.selected_metrics.test_macro_f1 * 100).toFixed(1) + '%'
                : '--'}
            </strong>
          </div>
          <div className="model-bar-stat">
            <span className="stat-label">Holdout ROC-AUC:</span>
            <strong className="stat-highlight">
              {evaluationData?.selected_metrics?.test_roc_auc
                ? evaluationData.selected_metrics.test_roc_auc.toFixed(3)
                : '--'}
            </strong>
          </div>
          <div className="model-bar-stat">
            <span className="stat-label">Status:</span>
            <span className="status-chip operational">● Operational</span>
          </div>

          {isResponder && (
            <button
              type="button"
              className="btn-retrain"
              onClick={handleRetrain}
              disabled={retraining}
            >
              {retraining ? 'Retraining...' : '⚡ Retrain Pipeline'}
            </button>
          )}
        </section>

        {error && <div className="ml-error-box">⚠️ {error}</div>}
        {weatherNotice && <div className="ml-weather-notice">{weatherNotice}</div>}

        {/* Two-Column Workspace: Left Input Form, Right Prediction & Evaluation */}
        <div className="ml-lab-workspace">
          {/* Left Column: Feature Input Form */}
          <section className="ml-card feature-form-card">
            <div className="card-header">
              <span className="card-title">📝 Environmental & Geographic Features</span>
              <span className="badge-features">10 Variables</span>
            </div>

            {/* Presets and Weather Autofill */}
            <div className="form-controls-top">
              <div className="preset-group">
                <label htmlFor="preset-select" className="input-label">Scenario Preset:</label>
                <select
                  id="preset-select"
                  className="preset-select"
                  value={selectedPreset}
                  onChange={handlePresetChange}
                >
                  {PRESET_LOCATIONS.map((p) => (
                    <option key={p.name} value={p.name}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="button"
                className="btn-pull-weather"
                onClick={handlePullLiveWeather}
                disabled={fetchingWeather}
              >
                {fetchingWeather ? 'Pulling...' : '🌦 Pull Live Weather'}
              </button>
            </div>

            <form onSubmit={handlePredict} className="feature-input-grid">
              {/* Group 1: Meteorological */}
              <div className="feature-group-heading">Precipitation & Atmosphere</div>

              <div className="input-field">
                <label htmlFor="rainfall-input">24h Rainfall (mm)</label>
                <input
                  id="rainfall-input"
                  type="number"
                  step="0.5"
                  min="0"
                  max="500"
                  value={features.rainfall_mm}
                  onChange={(e) => handleFeatureChange('rainfall_mm', e.target.value)}
                  required
                />
                <span className="field-hint">Range: 0 – 500 mm</span>
              </div>

              <div className="input-field">
                <label htmlFor="temperature-input">Temperature (°C)</label>
                <input
                  id="temperature-input"
                  type="number"
                  step="0.5"
                  min="-20"
                  max="60"
                  value={features.temperature_c}
                  onChange={(e) => handleFeatureChange('temperature_c', e.target.value)}
                />
                <span className="field-hint">Ambient temperature</span>
              </div>

              <div className="input-field">
                <label htmlFor="humidity-input">Relative Humidity (%)</label>
                <input
                  id="humidity-input"
                  type="number"
                  step="1"
                  min="0"
                  max="100"
                  value={features.humidity_pct}
                  onChange={(e) => handleFeatureChange('humidity_pct', e.target.value)}
                />
                <span className="field-hint">Air saturation</span>
              </div>

              {/* Group 2: Hydrology & Infrastructure */}
              <div className="feature-group-heading">Hydrology & Drainage</div>

              <div className="input-field">
                <label htmlFor="river-input">River Level (m)</label>
                <input
                  id="river-input"
                  type="number"
                  step="0.1"
                  min="0"
                  max="30"
                  value={features.river_level_m}
                  onChange={(e) => handleFeatureChange('river_level_m', e.target.value)}
                />
                <span className="field-hint">Stage gauge height</span>
              </div>

              <div className="input-field">
                <label htmlFor="drainage-input">Drainage Capacity (%)</label>
                <input
                  id="drainage-input"
                  type="number"
                  step="1"
                  min="0"
                  max="100"
                  value={features.drainage_capacity_pct}
                  onChange={(e) => handleFeatureChange('drainage_capacity_pct', e.target.value)}
                />
                <span className="field-hint">Culvert operational state</span>
              </div>

              {/* Group 3: Topography & Terrain */}
              <div className="feature-group-heading">Topography & Terrain</div>

              <div className="input-field">
                <label htmlFor="elevation-input">Elevation (m ASL)</label>
                <input
                  id="elevation-input"
                  type="number"
                  step="1"
                  min="-50"
                  max="5000"
                  value={features.elevation_m}
                  onChange={(e) => handleFeatureChange('elevation_m', e.target.value)}
                />
                <span className="field-hint">Meters above sea level</span>
              </div>

              <div className="input-field">
                <label htmlFor="slope-input">Terrain Slope (°)</label>
                <input
                  id="slope-input"
                  type="number"
                  step="0.5"
                  min="0"
                  max="90"
                  value={features.slope_deg}
                  onChange={(e) => handleFeatureChange('slope_deg', e.target.value)}
                />
                <span className="field-hint">Degrees gradient</span>
              </div>

              <div className="input-field">
                <label htmlFor="soil-input">Soil Saturation (%)</label>
                <input
                  id="soil-input"
                  type="number"
                  step="1"
                  min="0"
                  max="100"
                  value={features.soil_saturation_pct}
                  onChange={(e) => handleFeatureChange('soil_saturation_pct', e.target.value)}
                />
                <span className="field-hint">Antecedent moisture</span>
              </div>

              <div className="input-field">
                <label htmlFor="dist-input">Distance to Water (m)</label>
                <input
                  id="dist-input"
                  type="number"
                  step="10"
                  min="0"
                  max="50000"
                  value={features.distance_to_water_m}
                  onChange={(e) => handleFeatureChange('distance_to_water_m', e.target.value)}
                />
                <span className="field-hint">Proximity to river/canal</span>
              </div>

              <div className="input-field full-width-checkbox">
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={Boolean(features.historical_flood_occurred)}
                    onChange={(e) =>
                      handleFeatureChange('historical_flood_occurred', e.target.checked ? 1 : 0)
                    }
                  />
                  <span>Historical Inundation Zone (Recorded past flood events)</span>
                </label>
              </div>

              <button
                type="submit"
                className="btn-run-prediction"
                disabled={predicting}
              >
                {predicting ? 'Evaluating ML Model...' : '🚀 Run ML Risk Prediction'}
              </button>
            </form>
          </section>

          {/* Right Column: Prediction Output & Model Evaluation */}
          <section className="ml-right-column">
            {/* Prediction Result Card */}
            <div className="ml-card prediction-result-card">
              <div className="card-header">
                <span className="card-title">🎯 Model Prediction & Probabilities</span>
                {predictionResult && (
                  <span className="badge-model-tag">
                    {predictionResult.model_name}
                  </span>
                )}
              </div>

              {predictionResult ? (
                <div className="result-body">
                  <div className="prediction-tier-row">
                    <div className="tier-col">
                      <span className="tier-label">Predicted Risk Tier:</span>
                      <div className={`risk-tier-badge tier-${predictionResult.predicted_category.toLowerCase()}`}>
                        {predictionResult.predicted_category.toUpperCase()} RISK
                      </div>
                    </div>

                    <div className="confidence-col">
                      <span className="tier-label">Model Confidence:</span>
                      <div className="confidence-val">
                        {(predictionResult.confidence * 100).toFixed(1)}%
                      </div>
                    </div>
                  </div>

                  {/* Model Predicted Probabilities Bar Chart */}
                  <div className="probability-breakdown">
                    <span className="breakdown-title">Class Probability Distribution:</span>

                    <div className="prob-bar-container">
                      <div className="prob-label-row">
                        <span>Low Risk</span>
                        <strong>{((predictionResult.probabilities.Low || 0) * 100).toFixed(1)}%</strong>
                      </div>
                      <div className="prob-track">
                        <div
                          className="prob-fill fill-low"
                          style={{ width: `${(predictionResult.probabilities.Low || 0) * 100}%` }}
                        />
                      </div>
                    </div>

                    <div className="prob-bar-container">
                      <div className="prob-label-row">
                        <span>Medium Risk</span>
                        <strong>{((predictionResult.probabilities.Medium || 0) * 100).toFixed(1)}%</strong>
                      </div>
                      <div className="prob-track">
                        <div
                          className="prob-fill fill-medium"
                          style={{ width: `${(predictionResult.probabilities.Medium || 0) * 100}%` }}
                        />
                      </div>
                    </div>

                    <div className="prob-bar-container">
                      <div className="prob-label-row">
                        <span>High Risk</span>
                        <strong>{((predictionResult.probabilities.High || 0) * 100).toFixed(1)}%</strong>
                      </div>
                      <div className="prob-track">
                        <div
                          className="prob-fill fill-high"
                          style={{ width: `${(predictionResult.probabilities.High || 0) * 100}%` }}
                        />
                      </div>
                    </div>
                  </div>

                  {/* Heuristic vs ML Comparison Box */}
                  <div className="comparison-box">
                    <div className="comp-header">
                      <span>⚖️ Model vs. Deterministic Heuristic Comparison</span>
                    </div>
                    <div className="comp-grid">
                      <div>
                        <span className="comp-sub">ML Probability:</span>
                        <strong>{predictionResult.predicted_category} ({(predictionResult.confidence * 100).toFixed(1)}%)</strong>
                      </div>
                      <div>
                        <span className="comp-sub">Heuristic Proxy:</span>
                        <strong>{heuristicComparison}/100 Index</strong>
                      </div>
                    </div>
                    <p className="comp-note">
                      The ML model captures non-linear interactions across features, while the heuristic
                      uses static weighted linear components.
                    </p>
                  </div>

                  {/* Local Feature Attribution */}
                  {predictionResult.feature_contributions?.length > 0 && (
                    <div className="contributions-box">
                      <span className="breakdown-title">Primary Contributing Factors (Scenario Deviation):</span>
                      <ul className="contributions-list">
                        {predictionResult.feature_contributions.map((c) => (
                          <li key={c.feature} className={`contrib-item ${c.direction}`}>
                            <span className="contrib-name">{c.feature.replace(/_/g, ' ')}</span>
                            <span className="contrib-val">
                              {c.value} ({c.standardized_z > 0 ? `+${c.standardized_z}σ` : `${c.standardized_z}σ`})
                            </span>
                            <span className="contrib-tag">
                              {c.direction === 'elevates_risk' ? '▲ Elevates' : '▼ Mitigates'}
                            </span>
                          </li>
                        ))}
                      </ul>
                      <p className="contrib-caveat-note">
                        * Factor contributions represent statistical standardized log-odds relative to benchmark averages, not proven physical causation.
                      </p>
                    </div>
                  )}
                </div>
              ) : (
                <div className="empty-prediction-state">
                  <span className="empty-icon">📊</span>
                  <h4>Ready for Evaluation</h4>
                  <p>Select a scenario preset or enter custom features, then click <strong>Run ML Risk Prediction</strong>.</p>
                </div>
              )}
            </div>

            {/* Model Evaluation & Comparison Table */}
            <div className="ml-card evaluation-card">
              <div className="card-header">
                <span className="card-title">🧪 Candidate Model Comparison</span>
                <span className="badge-eval">Evaluated on 600 Holdout Samples</span>
              </div>

              {evaluationData?.candidate_comparison ? (
                <div className="table-responsive">
                  <table className="comparison-table">
                    <thead>
                      <tr>
                        <th>Model</th>
                        <th>CV Macro F1</th>
                        <th>Test Acc</th>
                        <th>Test Macro F1</th>
                        <th>ROC-AUC</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(evaluationData.candidate_comparison).map(([name, m]) => {
                        const isWinner = name === evaluationData.model_name
                        return (
                          <tr key={name} className={isWinner ? 'winner-row' : ''}>
                            <td>
                              <strong>{name}</strong>
                              {isWinner && <span className="winner-chip">Selected</span>}
                            </td>
                            <td>{(m.cv_f1_macro_mean * 100).toFixed(1)}% ±{(m.cv_f1_macro_std * 100).toFixed(1)}%</td>
                            <td>{(m.test_accuracy * 100).toFixed(1)}%</td>
                            <td><strong>{(m.test_macro_f1 * 100).toFixed(1)}%</strong></td>
                            <td>{m.test_roc_auc.toFixed(3)}</td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="empty-subtext">Evaluation metrics loading...</div>
              )}

              {/* Confusion Matrix Visualization */}
              {evaluationData?.confusion_matrix?.matrix && (
                <div className="confusion-matrix-section">
                  <span className="breakdown-title">Holdout Test Confusion Matrix:</span>
                  <div className="cm-grid">
                    <div className="cm-header-cell">Truth \ Pred</div>
                    <div className="cm-header-cell">Pred Low</div>
                    <div className="cm-header-cell">Pred Med</div>
                    <div className="cm-header-cell">Pred High</div>

                    <div className="cm-label-cell">True Low</div>
                    <div className="cm-cell highlight">{evaluationData.confusion_matrix.matrix[0][0]}</div>
                    <div className="cm-cell">{evaluationData.confusion_matrix.matrix[0][1]}</div>
                    <div className="cm-cell">{evaluationData.confusion_matrix.matrix[0][2]}</div>

                    <div className="cm-label-cell">True Med</div>
                    <div className="cm-cell">{evaluationData.confusion_matrix.matrix[1][0]}</div>
                    <div className="cm-cell highlight">{evaluationData.confusion_matrix.matrix[1][1]}</div>
                    <div className="cm-cell">{evaluationData.confusion_matrix.matrix[1][2]}</div>

                    <div className="cm-label-cell">True High</div>
                    <div className="cm-cell">{evaluationData.confusion_matrix.matrix[2][0]}</div>
                    <div className="cm-cell">{evaluationData.confusion_matrix.matrix[2][1]}</div>
                    <div className="cm-cell highlight">{evaluationData.confusion_matrix.matrix[2][2]}</div>
                  </div>
                </div>
              )}

              {/* Global Feature Importance Ranking */}
              {evaluationData?.feature_importances && (
                <div className="feature-importance-section">
                  <span className="breakdown-title">Global Feature Importance:</span>
                  <div className="importance-list">
                    {Object.entries(evaluationData.feature_importances).map(([fname, imp]) => (
                      <div key={fname} className="importance-row">
                        <span className="imp-name">{fname.replace(/_/g, ' ')}</span>
                        <div className="imp-bar-wrapper">
                          <div
                            className="imp-bar-fill"
                            style={{ width: `${Math.min(100, imp * 250)}%` }}
                          />
                        </div>
                        <span className="imp-score">{(imp * 100).toFixed(1)}%</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </section>
        </div>

        {/* Telemetry and Provenance Footer */}
        <footer className="ml-telemetry-footer">
          <div className="telemetry-item">
            <span>Pipeline:</span> <strong>CrisisMind ML v3.0 ({serviceStatus?.status || 'operational'})</strong>
          </div>
          <div className="telemetry-item">
            <span>Dataset Provenance:</span> <strong>CrisisMind Synthetic Hydrology Benchmark (3,000 records)</strong>
          </div>
          <div className="telemetry-item">
            <span>Evaluation Protocol:</span> <strong>5-Fold Stratified CV + 20% Holdout Split</strong>
          </div>
          <div className="telemetry-item">
            <span>Validation Status:</span> <strong>Educational Demonstration Only</strong>
          </div>
        </footer>
      </main>
    </div>
  )
}
