import { useEffect, useRef, useState } from 'react'
import './ImageUpload.css'

import { getApiUrl } from '../config.js'

const VISION_API_URL = getApiUrl('/analyze-image')
const MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
const SUPPORTED_TYPES = ['image/jpeg', 'image/png', 'image/webp']

function ImageUpload({ onFileChange, onVisionAnalysis, onImageSelect }) {
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState('')
  const [isDragging, setIsDragging] = useState(false)
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [error, setError] = useState('')

  const handleFile = onFileChange || onImageSelect

  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview)
  }, [preview])

  function selectFile(selectedFile) {
    if (!selectedFile) return

    if (!SUPPORTED_TYPES.includes(selectedFile.type)) {
      setError('Choose a JPG, PNG, or WEBP image.')
      return
    }
    if (selectedFile.size > MAX_IMAGE_SIZE_BYTES) {
      setError('Image must be 5 MB or smaller.')
      return
    }

    setError('')
    setFile(selectedFile)
    setPreview((currentPreview) => {
      if (currentPreview) URL.revokeObjectURL(currentPreview)
      return URL.createObjectURL(selectedFile)
    })
    handleFile?.(selectedFile)
    onVisionAnalysis?.(null)
  }

  function clearFile() {
    setFile(null)
    setPreview((currentPreview) => {
      if (currentPreview) URL.revokeObjectURL(currentPreview)
      return ''
    })
    setError('')
    handleFile?.(null)
    onVisionAnalysis?.(null)
    if (inputRef.current) inputRef.current.value = ''
  }

  async function analyzeImage() {
    if (!file) {
      setError('Choose an emergency image before starting Vision analysis.')
      return
    }

    setError('')
    setIsAnalyzing(true)
    try {
      const formData = new FormData()
      formData.append('image', file)
      const response = await fetch(VISION_API_URL, { method: 'POST', body: formData })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Image analysis could not be completed.')
      onVisionAnalysis(data)
    } catch (requestError) {
      const message = requestError instanceof TypeError
        ? 'Unable to reach the CrisisMind API. Confirm the backend is running on port 8000.'
        : requestError.message
      setError(message)
    } finally {
      setIsAnalyzing(false)
    }
  }

  return (
    <section className="image-upload" aria-labelledby="image-upload-title">
      <div className="image-upload-heading">
        <div>
          <p className="eyebrow">GEMINI VISION</p>
          <h3 id="image-upload-title">Emergency Image</h3>
        </div>
        <span>Optional</span>
      </div>

      <div
        className={`drop-zone ${isDragging ? 'dragging' : ''}`}
        onDragEnter={(event) => { event.preventDefault(); setIsDragging(true) }}
        onDragOver={(event) => event.preventDefault()}
        onDragLeave={(event) => { event.preventDefault(); setIsDragging(false) }}
        onDrop={(event) => {
          event.preventDefault()
          setIsDragging(false)
          selectFile(event.dataTransfer.files?.[0])
        }}
      >
        <input
          ref={inputRef}
          id="flood-image"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          onChange={(event) => selectFile(event.target.files?.[0])}
        />
        <span className="upload-icon" aria-hidden="true">▧</span>
        <strong>Drag and drop an image</strong>
        <span>or choose a JPG, PNG, or WEBP · maximum 5 MB</span>
        <button type="button" className="browse-button" onClick={() => inputRef.current?.click()}>Browse image</button>
      </div>

      {preview && (
        <div className="upload-preview">
          <img src={preview} alt="Selected emergency upload preview" />
          <div><strong>{file?.name}</strong><span>{Math.ceil((file?.size || 0) / 1024)} KB</span></div>
          <button type="button" className="remove-image" onClick={clearFile} aria-label="Remove selected image">×</button>
        </div>
      )}

      {isAnalyzing && <div className="vision-progress" aria-live="polite"><span /><p>Uploading image for Gemini Vision analysis…</p></div>}
      {error && <p className="image-upload-error" role="alert">{error}</p>}

      <button type="button" className="vision-analyze-button" onClick={analyzeImage} disabled={!file || isAnalyzing}>
        {isAnalyzing ? 'ANALYZING IMAGE…' : 'ANALYZE WITH GEMINI VISION'}
      </button>
    </section>
  )
}

export default ImageUpload
