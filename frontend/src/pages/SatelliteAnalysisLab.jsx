import { useState, useRef, useEffect } from 'react'
import Navbar from '../components/Navbar.jsx'
import { analyzeSatelliteImage, fetchSatelliteInfo } from '../services/apiService.js'
import './SatelliteAnalysisLab.css'

const MAX_FILE_SIZE_MB = 12
const ACCEPTED_TYPES = ['image/jpeg', 'image/png']

export default function SatelliteAnalysisLab() {
  const fileInputRef = useRef(null)
  const [selectedFile, setSelectedFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [sensitivity, setSensitivity] = useState(1.0)
  const [analyzing, setAnalyzing] = useState(false)
  const [analysisResult, setAnalysisResult] = useState(null)
  const [error, setError] = useState('')
  const [viewMode, setViewMode] = useState('overlay') // 'overlay' | 'mask' | 'original' | 'split'
  const [isDragOver, setIsDragOver] = useState(false)
  const [moduleInfo, setModuleInfo] = useState(null)

  useEffect(() => {
    fetchSatelliteInfo()
      .then((data) => setModuleInfo(data))
      .catch(() => {})
  }, [])

  useEffect(() => {
    return () => {
      if (previewUrl && previewUrl.startsWith('blob:')) {
        URL.revokeObjectURL(previewUrl)
      }
    }
  }, [previewUrl])

  function handleFileSelect(file) {
    if (!file) return

    if (!ACCEPTED_TYPES.includes(file.type)) {
      setError('Please choose a valid JPG or PNG image file.')
      return
    }

    if (file.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
      setError(`File size exceeds maximum allowed limit of ${MAX_FILE_SIZE_MB} MB.`)
      return
    }

    setError('')
    setSelectedFile(file)
    setAnalysisResult(null)

    const url = URL.createObjectURL(file)
    setPreviewUrl(url)
  }

  function handleFileInputChange(e) {
    const file = e.target.files?.[0]
    if (file) {
      handleFileSelect(file)
    }
  }

  function handleDragOver(e) {
    e.preventDefault()
    setIsDragOver(true)
  }

  function handleDragLeave(e) {
    e.preventDefault()
    setIsDragOver(false)
  }

  function handleDrop(e) {
    e.preventDefault()
    setIsDragOver(false)
    const file = e.dataTransfer.files?.[0]
    if (file) {
      handleFileSelect(file)
    }
  }

  async function handleAnalyze() {
    if (!selectedFile) {
      setError('Please select or upload a satellite image first.')
      return
    }

    setAnalyzing(true)
    setError('')

    try {
      const result = await analyzeSatelliteImage(selectedFile, sensitivity)
      setAnalysisResult(result)
      setViewMode('overlay')
    } catch (err) {
      setError(err.message || 'Image analysis failed. Please try a different image.')
    } finally {
      setAnalyzing(false)
    }
  }

  function handleReset() {
    if (previewUrl && previewUrl.startsWith('blob:')) {
      URL.revokeObjectURL(previewUrl)
    }
    setSelectedFile(null)
    setPreviewUrl('')
    setAnalysisResult(null)
    setError('')
    setSensitivity(1.0)
    setViewMode('overlay')
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  // Generate synthetic sample satellite tiles directly in canvas for quick demo
  function loadSamplePreset(presetType) {
    const canvas = document.createElement('canvas')
    canvas.width = 640
    canvas.height = 400
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    if (presetType === 'river-inundation') {
      // Landscape background (farmlands / vegetation / dry earth)
      ctx.fillStyle = '#6b7a54'
      ctx.fillRect(0, 0, 640, 400)

      // Brownish dry roads / soil patches
      ctx.fillStyle = '#8f7756'
      ctx.fillRect(0, 180, 640, 35)
      ctx.fillRect(300, 0, 40, 400)

      // Winding flooded river corridor (aquatic cyan/blue)
      ctx.fillStyle = '#2272a8'
      ctx.beginPath()
      ctx.moveTo(0, 100)
      ctx.bezierCurveTo(200, 60, 240, 260, 420, 220)
      ctx.bezierCurveTo(520, 200, 580, 280, 640, 270)
      ctx.lineTo(640, 360)
      ctx.bezierCurveTo(550, 380, 450, 310, 380, 310)
      ctx.bezierCurveTo(220, 310, 180, 170, 0, 180)
      ctx.closePath()
      ctx.fill()

      // Flooded lowland pool
      ctx.fillStyle = '#2d84bd'
      ctx.beginPath()
      ctx.arc(160, 300, 65, 0, Math.PI * 2)
      ctx.fill()
    } else if (presetType === 'coastal-surge') {
      // Coastline / urban edge
      ctx.fillStyle = '#9c8c72'
      ctx.fillRect(0, 0, 640, 400)

      // Urban rooftops
      ctx.fillStyle = '#5c5245'
      for (let x = 40; x < 300; x += 35) {
        for (let y = 30; y < 360; y += 45) {
          ctx.fillRect(x, y, 24, 30)
        }
      }

      // Coastal water surge (right side)
      ctx.fillStyle = '#1c6f9e'
      ctx.beginPath()
      ctx.moveTo(380, 0)
      ctx.bezierCurveTo(340, 120, 420, 240, 350, 400)
      ctx.lineTo(640, 400)
      ctx.lineTo(640, 0)
      ctx.closePath()
      ctx.fill()
    } else {
      // Dry upland terrain (no surface water)
      ctx.fillStyle = '#ab8e66'
      ctx.fillRect(0, 0, 640, 400)

      // Sparse vegetation patches
      ctx.fillStyle = '#65734d'
      ctx.beginPath()
      ctx.arc(180, 120, 70, 0, Math.PI * 2)
      ctx.arc(460, 280, 90, 0, Math.PI * 2)
      ctx.fill()
    }

    canvas.toBlob((blob) => {
      if (!blob) return
      const file = new File([blob], `sample_${presetType}.png`, { type: 'image/png' })
      handleFileSelect(file)
    }, 'image/png')
  }

  const candidate = analysisResult?.candidate_water
  const dimensions = analysisResult?.dimensions
  const colorStats = analysisResult?.color_statistics
  const methodology = analysisResult?.methodology

  function getSeverityClass(severity) {
    if (severity === 'Critical') return 'badge-crit'
    if (severity === 'High') return 'badge-high'
    if (severity === 'Moderate') return 'badge-mod'
    return 'badge-low'
  }

  return (
    <div className="satellite-lab-page">
      <Navbar />

      <main className="sat-container">
        {/* Educational Disclaimer Banner */}
        <section className="sat-disclaimer-banner" role="region" aria-label="Educational Disclaimer">
          <div className="disclaimer-badge">EXPERIMENTAL OPTICAL PROTOTYPE</div>
          <p className="disclaimer-text">
            <strong>NOT VALIDATED SATELLITE FLOOD DETECTION OR GROUND-TRUTH ASSESSMENT.</strong> Color-based optical pixel segmentation on standard 3-band RGB photography. Does not replace calibrated multispectral SAR radar or hydrological surveys.
          </p>
        </section>

        {/* Page Header */}
        <header className="sat-header">
          <div className="header-titles">
            <span className="subtitle-tag">CRISISMIND 2.0 • SATELLITE & AERIAL VISION</span>
            <h1 className="main-title">Satellite Image Water Analysis</h1>
            <p className="description">
              Upload aerial drone or satellite optical captures to compute RGB spectral statistics, apply visible band water segmentation (VBOWS), and inspect candidate surface pooling.
            </p>
          </div>

          <div className="sat-header-presets">
            <span className="presets-label">Load Synthetic Sample Tile:</span>
            <div className="preset-buttons">
              <button
                type="button"
                className="btn-sample-preset"
                disabled={analyzing}
                onClick={() => loadSamplePreset('river-inundation')}
              >
                🌊 River Valley Inundation
              </button>
              <button
                type="button"
                className="btn-sample-preset"
                disabled={analyzing}
                onClick={() => loadSamplePreset('coastal-surge')}
              >
                🏖️ Coastal Surge Pooling
              </button>
              <button
                type="button"
                className="btn-sample-preset"
                disabled={analyzing}
                onClick={() => loadSamplePreset('dry-terrain')}
              >
                🏜️ Dry Upland Terrain
              </button>
            </div>
          </div>
        </header>

        {error && (
          <div className="sat-error-alert" role="alert">
            <span className="error-icon" aria-hidden="true">⚠️</span>
            <span className="error-msg">{error}</span>
            <button type="button" className="btn-error-dismiss" onClick={() => setError('')}>
              Dismiss
            </button>
          </div>
        )}

        {/* Main Interactive Grid */}
        <div className="sat-layout-grid">
          {/* Left Column: Upload Controls & Configuration */}
          <aside className="sat-controls-panel" aria-label="Upload Controls">
            <div className="sat-card-title-row">
              <h2 className="sat-panel-title">1. Imagery Ingestion</h2>
              {selectedFile && (
                <button type="button" className="btn-text-reset" onClick={handleReset} disabled={analyzing}>
                  Clear All
                </button>
              )}
            </div>

            {/* Dropzone Area */}
            <div
              className={`sat-dropzone ${isDragOver ? 'is-dragover' : ''} ${selectedFile ? 'has-file' : ''}`}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  fileInputRef.current?.click()
                }
              }}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".jpg,.jpeg,.png,image/jpeg,image/png"
                style={{ display: 'none' }}
                onChange={handleFileInputChange}
              />

              <div className="dropzone-content">
                <span className="dropzone-icon" aria-hidden="true">🛰️</span>
                {selectedFile ? (
                  <div className="dropzone-selected-info">
                    <strong className="file-name">{selectedFile.name}</strong>
                    <span className="file-meta">
                      {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB • {selectedFile.type.replace('image/', '').toUpperCase()}
                    </span>
                    <span className="file-reselect">Click or drop to replace</span>
                  </div>
                ) : (
                  <div className="dropzone-prompt">
                    <strong>Drag & drop satellite capture</strong>
                    <span>or click to browse local files</span>
                    <small>Supports JPG, JPEG, PNG (Max {MAX_FILE_SIZE_MB} MB)</small>
                  </div>
                )}
              </div>
            </div>

            {/* Sensitivity Multiplier Slider */}
            <div className="sat-form-group">
              <div className="sat-label-row">
                <label htmlFor="sat-sensitivity">Optical Threshold Sensitivity</label>
                <span className="sat-val-tag">{sensitivity.toFixed(2)}x</span>
              </div>
              <input
                id="sat-sensitivity"
                type="range"
                min="0.5"
                max="1.5"
                step="0.05"
                value={sensitivity}
                onChange={(e) => setSensitivity(Number(e.target.value))}
                className="sat-slider"
                disabled={analyzing}
              />
              <span className="sat-slider-hint">
                Higher sensitivity detects lighter silt and shallower pooling; lower reduces vegetation reflections.
              </span>
            </div>

            {/* Action Buttons */}
            <div className="sat-actions-row">
              <button
                type="button"
                className="btn-analyze-sat"
                disabled={!selectedFile || analyzing}
                onClick={handleAnalyze}
              >
                {analyzing ? (
                  <>
                    <span className="spinner" aria-hidden="true" /> Processing Optical Bands...
                  </>
                ) : (
                  'Run Satellite Analysis'
                )}
              </button>
              <button
                type="button"
                className="btn-reset-sat"
                disabled={analyzing || !selectedFile}
                onClick={handleReset}
              >
                Reset
              </button>
            </div>

            {/* Module Metadata Box */}
            <div className="sat-info-card">
              <span className="info-title">System Specs</span>
              <ul className="info-list">
                <li>Algorithm: <strong>{moduleInfo?.algorithm || 'VBOWS Heuristic'}</strong></li>
                <li>Band Space: <strong>Visible RGB (3-Band)</strong></li>
                <li>Exclusion: <strong>Clouds, Shadows, Dense ExG</strong></li>
                <li>Max Size: <strong>{moduleInfo?.max_file_size_mb || MAX_FILE_SIZE_MB} MB Limit</strong></li>
              </ul>
            </div>
          </aside>

          {/* Center Column: Image Viewer & Comparison */}
          <section className="sat-viewer-card" aria-label="Visual Analysis Inspection">
            <div className="viewer-toolbar">
              <div className="view-mode-tabs">
                <button
                  type="button"
                  className={`btn-mode-tab ${viewMode === 'overlay' ? 'active-mode' : ''}`}
                  disabled={!analysisResult}
                  onClick={() => setViewMode('overlay')}
                >
                  ✨ Highlighted Overlay
                </button>
                <button
                  type="button"
                  className={`btn-mode-tab ${viewMode === 'mask' ? 'active-mode' : ''}`}
                  disabled={!analysisResult}
                  onClick={() => setViewMode('mask')}
                >
                  🗺️ Binary Mask
                </button>
                <button
                  type="button"
                  className={`btn-mode-tab ${viewMode === 'original' ? 'active-mode' : ''}`}
                  disabled={!previewUrl}
                  onClick={() => setViewMode('original')}
                >
                  🖼️ Original Photo
                </button>
                <button
                  type="button"
                  className={`btn-mode-tab ${viewMode === 'split' ? 'active-mode' : ''}`}
                  disabled={!analysisResult}
                  onClick={() => setViewMode('split')}
                >
                  ⚖️ Side-by-Side
                </button>
              </div>

              {dimensions && (
                <div className="viewer-dim-tag">
                  {dimensions.width} × {dimensions.height} ({dimensions.aspect_ratio})
                </div>
              )}
            </div>

            <div className="viewer-display-area">
              {!previewUrl ? (
                <div className="viewer-empty-state">
                  <span className="empty-icon" aria-hidden="true">📡</span>
                  <h3>No Imagery Loaded</h3>
                  <p>Upload a satellite photograph or load a synthetic sample tile to begin optical segmentation.</p>
                </div>
              ) : analyzing ? (
                <div className="viewer-loading-state">
                  <span className="loading-radar" aria-hidden="true" />
                  <h3>Segmenting Candidate Aquatic Pixels</h3>
                  <p>Calculating RGB channel distribution, luminance absorption, and candidate water clusters...</p>
                </div>
              ) : viewMode === 'split' && analysisResult ? (
                <div className="viewer-split-container">
                  <div className="split-pane">
                    <span className="pane-label">Original Imagery</span>
                    <img src={previewUrl} alt="Original Satellite Capture" className="split-img" />
                  </div>
                  <div className="split-pane">
                    <span className="pane-label">Segmented Water Mask</span>
                    <img src={analysisResult.preview_image_base64} alt="Highlighted Water Overlay" className="split-img" />
                  </div>
                </div>
              ) : (
                <div className="viewer-single-container">
                  {viewMode === 'mask' && analysisResult?.mask_image_base64 ? (
                    <img src={analysisResult.mask_image_base64} alt="Binary Water Mask" className="viewer-img" />
                  ) : viewMode === 'overlay' && analysisResult?.preview_image_base64 ? (
                    <img src={analysisResult.preview_image_base64} alt="Processed Water Overlay" className="viewer-img" />
                  ) : (
                    <img src={previewUrl} alt="Original Satellite View" className="viewer-img" />
                  )}
                  {analysisResult && viewMode === 'overlay' && (
                    <div className="overlay-legend-tag">
                      <span className="cyan-legend-dot" />
                      Candidate Surface Water (Cyan Tint)
                    </div>
                  )}
                </div>
              )}
            </div>
          </section>

          {/* Right Column: Statistics, Metrics & Explainability */}
          <aside className="sat-metrics-panel" aria-label="Optical Statistics & Findings">
            <h2 className="sat-panel-title">2. Optical Diagnostics</h2>

            {analysisResult ? (
              <div className="sat-diagnostics-content">
                {/* Candidate Water Coverage Hero */}
                <div className="candidate-hero-card">
                  <div className="hero-top-row">
                    <span className="hero-label">Candidate Surface Water</span>
                    <span className={`sat-severity-badge ${getSeverityClass(candidate?.severity_level)}`}>
                      {candidate?.severity_level}
                    </span>
                  </div>
                  <div className="hero-stat-row">
                    <span className="stat-big-number">{candidate?.percentage}%</span>
                    <span className="stat-sub-count">
                      {candidate?.pixel_count.toLocaleString()} / {dimensions?.total_pixels.toLocaleString()} px
                    </span>
                  </div>
                  <div className="hero-progress-track">
                    <div
                      className="hero-progress-fill"
                      style={{ width: `${Math.min(100, Math.max(0, candidate?.percentage || 0))}%` }}
                    />
                  </div>
                  <span className="tier-tag">{candidate?.classification_tier}</span>
                </div>

                {/* Sub-type Breakdown */}
                <div className="sat-subcard">
                  <span className="subcard-title">Aquatic Sub-Type Breakdown</span>
                  <div className="sub-row">
                    <span className="sub-label">
                      <span className="dot-cyan" /> Clear / Deep Water:
                    </span>
                    <strong>{candidate?.sub_types.clear_deep_water_pct}%</strong>
                  </div>
                  <div className="sub-row">
                    <span className="sub-label">
                      <span className="dot-blue" /> Turbid / Silt-Laden Inundation:
                    </span>
                    <strong>{candidate?.sub_types.turbid_silty_water_pct}%</strong>
                  </div>
                </div>

                {/* Color Statistics Card */}
                <div className="sat-subcard">
                  <span className="subcard-title">Color Statistics</span>
                  <div className="color-swatches-row">
                    <div className="swatch-item">
                      <span className="swatch-dot color-r" />
                      <span className="swatch-val">R: {colorStats?.mean_rgb[0]}</span>
                    </div>
                    <div className="swatch-item">
                      <span className="swatch-dot color-g" />
                      <span className="swatch-val">G: {colorStats?.mean_rgb[1]}</span>
                    </div>
                    <div className="swatch-item">
                      <span className="swatch-dot color-b" />
                      <span className="swatch-val">B: {colorStats?.mean_rgb[2]}</span>
                    </div>
                  </div>

                  <div className="stats-matrix">
                    <div className="matrix-item">
                      <span className="m-label">Mean Luminance</span>
                      <strong>{colorStats?.mean_brightness}</strong>
                    </div>
                    <div className="matrix-item">
                      <span className="m-label">Contrast</span>
                      <strong>{colorStats?.contrast}</strong>
                    </div>
                    <div className="matrix-item">
                      <span className="m-label">Mean Saturation</span>
                      <strong>{colorStats?.mean_saturation}</strong>
                    </div>
                    <div className="matrix-item">
                      <span className="m-label">Dominant Channel</span>
                      <strong className="text-blue">{colorStats?.dominant_channel}</strong>
                    </div>
                  </div>
                </div>

                {/* Explainable Methodology Card */}
                <div className="sat-subcard methodology-card">
                  <span className="subcard-title">Methodology & Rules</span>
                  <p className="method-desc">{methodology?.description}</p>
                  <ul className="rules-list">
                    {methodology?.rules_applied?.map((rule) => (
                      <li key={rule}>{rule}</li>
                    ))}
                  </ul>
                </div>
              </div>
            ) : (
              <div className="metrics-empty-state">
                <span className="empty-radar" aria-hidden="true">📊</span>
                <p>Run satellite analysis to compute optical RGB statistics, water percentage, and heuristic rule breakdowns.</p>
              </div>
            )}
          </aside>
        </div>
      </main>
    </div>
  )
}
