import { useState, useEffect, useRef } from 'react'
import './VoiceReportInput.css'

const SUPPORTED_VOICE_LANGUAGES = [
  { code: 'en-IN', label: 'English (India)', native: 'English' },
  { code: 'hi-IN', label: 'Hindi (India)', native: 'हिन्दी' },
  { code: 'mr-IN', label: 'Marathi (India)', native: 'मराठी' },
]

export default function VoiceReportInput({
  onTranscriptConfirmed,
  onRecordingStateChange,
  disabled = false,
}) {
  const [isSupported, setIsSupported] = useState(true)
  const [selectedLanguage, setSelectedLanguage] = useState('en-IN')
  const [isRecording, setIsRecording] = useState(false)
  const [transcript, setTranscript] = useState('')
  const [interimText, setInterimText] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [applyMode, setApplyMode] = useState('append') // 'append' | 'replace'
  const [confirmedNotice, setConfirmedNotice] = useState('')

  const recognitionRef = useRef(null)
  const isManuallyStoppedRef = useRef(false)

  // Check browser Web Speech API support
  useEffect(() => {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SpeechRecognition) {
      setIsSupported(false)
    }
  }, [])

  // Notify parent of recording state
  useEffect(() => {
    onRecordingStateChange?.(isRecording)
  }, [isRecording, onRecordingStateChange])

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort()
        } catch {
          // ignore cleanup abort errors
        }
      }
    }
  }, [])

  function startRecording() {
    setErrorMessage('')
    setConfirmedNotice('')
    setInterimText('')
    isManuallyStoppedRef.current = false

    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition

    if (!SpeechRecognition) {
      setIsSupported(false)
      setErrorMessage(
        'Web Speech Recognition is not supported by your browser. Please use manual keyboard input or Chrome/Edge/Android.'
      )
      return
    }

    try {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort()
        } catch {
          // ignore
        }
      }

      const recognition = new SpeechRecognition()
      recognition.continuous = true
      recognition.interimResults = true
      recognition.lang = selectedLanguage
      recognition.maxAlternatives = 1

      recognition.onstart = () => {
        setIsRecording(true)
      }

      recognition.onresult = (event) => {
        let currentInterim = ''
        let newFinal = ''

        for (let i = event.resultIndex; i < event.results.length; i++) {
          const result = event.results[i]
          const text = result[0].transcript
          if (result.isFinal) {
            newFinal += (newFinal ? ' ' : '') + text.trim()
          } else {
            currentInterim += (currentInterim ? ' ' : '') + text
          }
        }

        if (newFinal) {
          setTranscript((prev) => {
            const trimmedPrev = prev.trim()
            return trimmedPrev ? `${trimmedPrev} ${newFinal}` : newFinal
          })
        }
        setInterimText(currentInterim)
      }

      recognition.onerror = (event) => {
        if (event.error === 'no-speech') {
          // Normal silence timeout; keep listening or report subtle hint
          return
        }
        if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
          setErrorMessage(
            'Microphone access was denied. Please allow microphone permissions in your browser address bar to use voice reporting.'
          )
        } else if (event.error === 'network') {
          setErrorMessage(
            'Speech recognition network error. Please check your internet connectivity or type manually.'
          )
        } else if (event.error === 'aborted') {
          // Intentional stop or abort
          return
        } else {
          setErrorMessage(`Speech recognition error (${event.error}). You may type manually or retry.`)
        }
        setIsRecording(false)
      }

      recognition.onend = () => {
        setIsRecording(false)
        setInterimText('')
        // If stopped unexpectedly without user stop click, do not auto-restart
      }

      recognitionRef.current = recognition
      recognition.start()
    } catch (err) {
      setErrorMessage(
        `Unable to initialize microphone: ${err.message || 'Check browser permissions.'}`
      )
      setIsRecording(false)
    }
  }

  function stopRecording() {
    isManuallyStoppedRef.current = true
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop()
      } catch {
        // ignore
      }
    }
    setIsRecording(false)
    setInterimText('')
  }

  function handleClear() {
    stopRecording()
    setTranscript('')
    setInterimText('')
    setErrorMessage('')
    setConfirmedNotice('')
  }

  function handleApplyTranscript() {
    const textToApply = transcript.trim()
    if (!textToApply) {
      setErrorMessage('Please speak or type a description before applying it to the report.')
      return
    }

    if (onTranscriptConfirmed) {
      onTranscriptConfirmed(textToApply, applyMode)
      setConfirmedNotice(
        applyMode === 'replace'
          ? 'Voice transcript replaced report description. Review and confirm below before transmitting.'
          : 'Voice transcript appended to report description. Review and confirm below before transmitting.'
      )
    }
  }

  const selectedLangMeta = SUPPORTED_VOICE_LANGUAGES.find(
    (l) => l.code === selectedLanguage
  )

  return (
    <div className="voice-report-widget" role="region" aria-label="Multilingual Voice Reporting">
      <div className="vr-header-row">
        <div className="vr-title-group">
          <span className="vr-badge" aria-hidden="true">🎙️ MULTILINGUAL VOICE</span>
          <span className="vr-title">Speak Emergency Details</span>
        </div>

        {/* Language Selection */}
        <div className="vr-lang-group">
          <label htmlFor="voice-lang-select" className="vr-lang-label">
            Language / भाषा / भाषा:
          </label>
          <select
            id="voice-lang-select"
            className="vr-lang-select"
            value={selectedLanguage}
            onChange={(e) => {
              if (isRecording) stopRecording()
              setSelectedLanguage(e.target.value)
            }}
            disabled={disabled || isRecording}
          >
            {SUPPORTED_VOICE_LANGUAGES.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.native} ({lang.label})
              </option>
            ))}
          </select>
        </div>
      </div>

      {!isSupported && (
        <div className="vr-unsupported-notice" role="alert">
          <span className="notice-icon" aria-hidden="true">ℹ️</span>
          <div>
            <strong>Browser Speech Recognition Not Supported:</strong> Your current browser does not support the Web Speech API. You can type your emergency description manually in the box below, or try Google Chrome, Microsoft Edge, or Android Chrome for voice support.
          </div>
        </div>
      )}

      {errorMessage && (
        <div className="vr-error-banner" role="alert">
          <span className="error-icon" aria-hidden="true">⚠️</span>
          <div className="error-text">{errorMessage}</div>
          <button
            type="button"
            className="btn-vr-dismiss"
            onClick={() => setErrorMessage('')}
          >
            ✕
          </button>
        </div>
      )}

      {confirmedNotice && (
        <div className="vr-success-banner" role="status">
          <span className="success-icon" aria-hidden="true">✓</span>
          <div className="success-text">{confirmedNotice}</div>
          <button
            type="button"
            className="btn-vr-dismiss"
            onClick={() => setConfirmedNotice('')}
          >
            ✕
          </button>
        </div>
      )}

      {/* Main Microphone & Controls Bar */}
      <div className="vr-controls-strip">
        <div className="vr-mic-block">
          <button
            type="button"
            className={`btn-voice-mic ${isRecording ? 'is-recording' : ''}`}
            onClick={isRecording ? stopRecording : startRecording}
            disabled={disabled || !isSupported}
            title={isRecording ? 'Stop Voice Recording' : 'Start Voice Recording'}
            aria-pressed={isRecording}
          >
            <span className="mic-icon" aria-hidden="true">
              {isRecording ? '⏹' : '🎤'}
            </span>
            <span className="mic-label">
              {isRecording ? 'Stop Recording' : 'Start Voice Input'}
            </span>
          </button>

          {isRecording && (
            <div className="recording-live-indicator" role="status">
              <span className="live-pulsing-dot" />
              <span className="live-listening-text">
                Listening in <strong>{selectedLangMeta?.native}</strong>... Speak now
              </span>
            </div>
          )}
        </div>

        <div className="vr-secondary-actions">
          {transcript && (
            <button
              type="button"
              className="btn-vr-clear"
              onClick={handleClear}
              disabled={disabled || isRecording}
            >
              🔄 Clear
            </button>
          )}
        </div>
      </div>

      {/* Live Interim Speech Preview */}
      {isRecording && interimText && (
        <div className="vr-interim-preview" aria-live="polite">
          <span className="interim-label">Recognizing:</span>
          <span className="interim-content">"{interimText}"</span>
        </div>
      )}

      {/* Editable Transcript Textarea */}
      <div className="vr-transcript-container">
        <div className="transcript-label-bar">
          <label htmlFor="vr-transcript-textarea">
            Generated Voice Transcript (Review & Edit):
          </label>
          <span className="word-count-tag">
            {transcript.trim() ? transcript.trim().split(/\s+/).length : 0} words •{' '}
            {transcript.length} chars
          </span>
        </div>

        <textarea
          id="vr-transcript-textarea"
          className="vr-transcript-input"
          rows={3}
          placeholder={
            isRecording
              ? `Listening in ${selectedLangMeta?.label}... Your spoken words will appear here in real time.`
              : `Click 'Start Voice Input' above and speak in ${selectedLangMeta?.native} (${selectedLangMeta?.label}). You can also type or edit text here directly.`
          }
          value={transcript}
          onChange={(e) => setTranscript(e.target.value)}
          disabled={disabled || isRecording}
        />
      </div>

      {/* Transfer / Confirmation Actions */}
      <div className="vr-transfer-strip">
        <div className="vr-mode-selector">
          <span className="mode-title">Insert Mode:</span>
          <label className="mode-radio">
            <input
              type="radio"
              name="vr-apply-mode"
              value="append"
              checked={applyMode === 'append'}
              onChange={() => setApplyMode('append')}
              disabled={disabled || isRecording}
            />
            <span>Append to description</span>
          </label>
          <label className="mode-radio">
            <input
              type="radio"
              name="vr-apply-mode"
              value="replace"
              checked={applyMode === 'replace'}
              onChange={() => setApplyMode('replace')}
              disabled={disabled || isRecording}
            />
            <span>Replace description</span>
          </label>
        </div>

        <button
          type="button"
          className="btn-apply-transcript"
          onClick={handleApplyTranscript}
          disabled={disabled || isRecording || !transcript.trim()}
          title="Transfer editable transcript into the main incident description field"
        >
          ✓ Use Voice Transcript in Report
        </button>
      </div>

      <p className="vr-disclaimer-note">
        <strong>Safety Rule:</strong> Spoken reports are never submitted automatically. Review your transcript, edit if needed, and click <em>"Use Voice Transcript in Report"</em> to populate the incident details before transmitting.
      </p>
    </div>
  )
}
