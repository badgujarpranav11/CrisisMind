import { useState, useEffect, useRef } from 'react'
import './VoiceReportInput.css'

const SUPPORTED_VOICE_LANGUAGES = [
  {
    code: 'mr-IN',
    label: 'Marathi (India)',
    native: 'मराठी',
    hint: 'उदा. "सिंहगड रस्त्यावर पुराचे पाणी वाढले असून १० लोक अडकले आहेत"',
    prompt: 'मराठीत बोला (उदा. पूर, आग, अडकलेले नागरिक...)',
  },
  {
    code: 'hi-IN',
    label: 'Hindi (India)',
    native: 'हिन्दी',
    hint: 'उदा. "यमुना बाजार में बाढ़ का पानी भर गया है, तुरंत मदद चाहिए"',
    prompt: 'हिन्दी में बोलें (उदा. बाढ़, आग, फंसे हुए लोग...)',
  },
  {
    code: 'en-IN',
    label: 'English (India)',
    native: 'English',
    hint: 'e.g. "Severe waterlogging near bridge, 5 people trapped on rooftop"',
    prompt: 'Speak in English (e.g. flood, trapped residents, road blocked...)',
  },
]

export default function VoiceReportInput({
  onTranscriptConfirmed,
  onRecordingStateChange,
  onAnalyzeWithAI,
  isAiAnalyzing = false,
  disabled = false,
  initialTranscript = '',
}) {
  const [isSupported, setIsSupported] = useState(true)
  const [selectedLanguage, setSelectedLanguage] = useState('mr-IN')
  const [isRecording, setIsRecording] = useState(false)
  const [transcript, setTranscript] = useState(initialTranscript)
  const [interimText, setInterimText] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [permissionState, setPermissionState] = useState('unknown') // 'unknown' | 'granted' | 'denied'
  const [applyMode, setApplyMode] = useState('replace') // 'replace' | 'append'
  const [confirmedNotice, setConfirmedNotice] = useState('')

  const recognitionRef = useRef(null)
  const isManuallyStoppedRef = useRef(false)

  // Verify browser Web Speech API availability on mount
  useEffect(() => {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SpeechRecognition) {
      setIsSupported(false)
    }

    // Query microphone permission status if supported by Permissions API
    if (navigator.permissions && navigator.permissions.query) {
      navigator.permissions
        .query({ name: 'microphone' })
        .then((permissionStatus) => {
          setPermissionState(permissionStatus.state)
          permissionStatus.onchange = () => {
            setPermissionState(permissionStatus.state)
          }
        })
        .catch(() => {
          // Permissions query not supported for microphone on some browsers
        })
    }
  }, [])

  // Sync recording state with parent component
  useEffect(() => {
    onRecordingStateChange?.(isRecording)
  }, [isRecording, onRecordingStateChange])

  // Cleanup active recognition session on unmount
  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort()
        } catch {
          // Ignore abort errors during cleanup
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
        'Voice input is unavailable in this browser. Please use manual text reporting, or try a supported browser such as Google Chrome or Microsoft Edge.'
      )
      return
    }

    try {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort()
        } catch {
          // Ignore abort
        }
      }

      const recognition = new SpeechRecognition()
      recognition.continuous = true
      recognition.interimResults = true
      recognition.lang = selectedLanguage
      recognition.maxAlternatives = 1

      recognition.onstart = () => {
        setIsRecording(true)
        setPermissionState('granted')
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
          // Normal brief silence; do not abruptly terminate
          return
        }

        if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
          setPermissionState('denied')
          setErrorMessage(
            'Microphone access denied. Please click the lock or camera/mic icon in your browser address bar, set Microphone to "Allow", and try again.'
          )
        } else if (event.error === 'network') {
          setErrorMessage(
            'Network connectivity issue with speech recognition service. Please check your internet connection or use manual text entry.'
          )
        } else if (event.error === 'aborted') {
          return
        } else {
          setErrorMessage(
            `Speech recognition encountered an issue (${event.error}). You can retry or edit text directly below.`
          )
        }
        setIsRecording(false)
      }

      recognition.onend = () => {
        setIsRecording(false)
        setInterimText('')
      }

      recognitionRef.current = recognition
      recognition.start()
    } catch (err) {
      setErrorMessage(
        `Unable to initialize microphone: ${err.message || 'Please check browser audio permissions.'}`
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
        // Ignore stop error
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
      setErrorMessage('Please speak or type emergency details before applying to the report.')
      return
    }

    if (onTranscriptConfirmed) {
      onTranscriptConfirmed(textToApply, applyMode)
      setConfirmedNotice(
        applyMode === 'replace'
          ? 'Voice transcript successfully applied to incident description. Please review all fields below before submitting.'
          : 'Voice transcript successfully appended to incident description. Please review all fields below before submitting.'
      )
    }
  }

  const selectedLangMeta =
    SUPPORTED_VOICE_LANGUAGES.find((l) => l.code === selectedLanguage) ||
    SUPPORTED_VOICE_LANGUAGES[0]

  return (
    <div
      className="voice-report-widget"
      role="region"
      aria-label="Multilingual Voice Reporting Assistant"
    >
      {/* Header with Title and Mode Indicator */}
      <div className="vr-header-row">
        <div className="vr-title-group">
          <span className="vr-badge" aria-hidden="true">
            🎙️ MULTILINGUAL VOICE INPUT
          </span>
          <span className="vr-title">Speak Your Emergency Details</span>
        </div>

        {/* Clear Language Selector Tabs */}
        <div className="vr-lang-selector" role="radiogroup" aria-label="Select Voice Language">
          {SUPPORTED_VOICE_LANGUAGES.map((lang) => (
            <button
              key={lang.code}
              type="button"
              role="radio"
              aria-checked={selectedLanguage === lang.code}
              className={`vr-lang-tab ${selectedLanguage === lang.code ? 'active' : ''}`}
              onClick={() => {
                if (isRecording) stopRecording()
                setSelectedLanguage(lang.code)
              }}
              disabled={disabled || isRecording}
            >
              <span className="lang-native">{lang.native}</span>
              <span className="lang-label">{lang.label.split(' ')[0]}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Language Prompt & Quick Hint */}
      <div className="vr-lang-hint-bar">
        <span className="hint-icon" aria-hidden="true">💡</span>
        <span className="hint-text">
          <strong>{selectedLangMeta.native}:</strong> {selectedLangMeta.prompt}
        </span>
      </div>

      {/* Browser Compatibility Notice */}
      {!isSupported && (
        <div className="vr-unsupported-notice" role="note" aria-label="Browser compatibility notice">
          <span className="notice-icon" aria-hidden="true">ℹ️</span>
          <div className="notice-content">
            <strong>Voice Input Unavailable in This Browser:</strong> Speech recognition is not supported in your current browser. You can type your emergency details directly into the text box below. For voice dictation, a supported browser such as <strong>Google Chrome</strong> or <strong>Microsoft Edge</strong> is recommended (compatibility may vary across devices). Manual text reporting remains fully available.
          </div>
        </div>
      )}

      {/* Error Banner with Dismiss */}
      {errorMessage && (
        <div className="vr-error-banner" role="alert">
          <span className="error-icon" aria-hidden="true">⚠️</span>
          <div className="error-text">{errorMessage}</div>
          <button
            type="button"
            className="btn-vr-dismiss"
            onClick={() => setErrorMessage('')}
            aria-label="Dismiss error notice"
          >
            ✕
          </button>
        </div>
      )}

      {/* Confirmation Success Banner */}
      {confirmedNotice && (
        <div className="vr-success-banner" role="status">
          <span className="success-icon" aria-hidden="true">✓</span>
          <div className="success-text">{confirmedNotice}</div>
          <button
            type="button"
            className="btn-vr-dismiss"
            onClick={() => setConfirmedNotice('')}
            aria-label="Dismiss confirmation notice"
          >
            ✕
          </button>
        </div>
      )}

      {/* Controls Bar: Start/Stop Listening & Clear */}
      <div className="vr-controls-strip">
        <div className="vr-mic-block">
          <button
            type="button"
            className={`btn-voice-mic ${isRecording ? 'is-recording' : ''}`}
            onClick={isRecording ? stopRecording : startRecording}
            disabled={disabled || !isSupported}
            title={isRecording ? 'Stop Voice Recording' : `Start Voice Input in ${selectedLangMeta.native}`}
            aria-pressed={isRecording}
          >
            <span className="mic-icon" aria-hidden="true">
              {isRecording ? '⏹' : '🎤'}
            </span>
            <span className="mic-label">
              {isRecording ? 'Stop Listening' : `Start Listening (${selectedLangMeta.native})`}
            </span>
          </button>

          {isRecording && (
            <div className="recording-live-indicator" role="status" aria-live="polite">
              <span className="live-pulsing-dot" />
              <span className="live-listening-text">
                Listening in <strong>{selectedLangMeta.native}</strong> ({selectedLangMeta.label})... Speak now
              </span>
            </div>
          )}

          {!isRecording && permissionState === 'denied' && (
            <span className="mic-denied-badge">
              ⚠️ Mic blocked in browser settings
            </span>
          )}
        </div>

        <div className="vr-secondary-actions">
          {transcript && (
            <button
              type="button"
              className="btn-vr-clear"
              onClick={handleClear}
              disabled={disabled || isRecording}
              title="Clear recognized transcript and start over"
            >
              🔄 Clear & Retry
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
            Recognized Transcript (Editable):
          </label>
          <span className="word-count-tag">
            {transcript.trim() ? transcript.trim().split(/\s+/).length : 0} words •{' '}
            {transcript.length} characters
          </span>
        </div>

        <textarea
          id="vr-transcript-textarea"
          className="vr-transcript-input"
          rows={3}
          placeholder={
            isRecording
              ? `Listening in ${selectedLangMeta.native}... Spoken words will appear here in real time.`
              : `Click 'Start Listening' and describe the disaster in ${selectedLangMeta.native}. You can also type or edit text here at any time.`
          }
          value={transcript}
          onChange={(e) => setTranscript(e.target.value)}
          disabled={disabled || isRecording}
          aria-label="Editable recognized voice transcript"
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
              value="replace"
              checked={applyMode === 'replace'}
              onChange={() => setApplyMode('replace')}
              disabled={disabled || isRecording}
            />
            <span>Replace Description</span>
          </label>
          <label className="mode-radio">
            <input
              type="radio"
              name="vr-apply-mode"
              value="append"
              checked={applyMode === 'append'}
              onChange={() => setApplyMode('append')}
              disabled={disabled || isRecording}
            />
            <span>Append to Description</span>
          </label>
        </div>

        <div className="vr-action-buttons-group">
          {onAnalyzeWithAI && (
            <button
              type="button"
              className="btn-ai-analyze-transcript"
              onClick={() => onAnalyzeWithAI(transcript.trim(), selectedLanguage)}
              disabled={disabled || isRecording || isAiAnalyzing || transcript.trim().length < 3}
              title="Extract structured disaster, location, urgency, and trapped counts using CrisisMind AI"
            >
              {isAiAnalyzing ? (
                <>
                  <span className="vr-spinner-dot" aria-hidden="true" />
                  <span>Analyzing with AI…</span>
                </>
              ) : (
                <>
                  <span aria-hidden="true">✨</span>
                  <span>Analyse with CrisisMind AI</span>
                </>
              )}
            </button>
          )}

          <button
            type="button"
            className="btn-apply-transcript"
            onClick={handleApplyTranscript}
            disabled={disabled || isRecording || isAiAnalyzing || !transcript.trim()}
            title="Transfer editable transcript into the main incident description field for review"
          >
            ✓ Use Voice Transcript in Report
          </button>
        </div>
      </div>

      {/* Speech Privacy Notice */}
      <div className="vr-privacy-notice" role="note" aria-label="Speech recognition privacy notice">
        <span className="privacy-icon" aria-hidden="true">🛡️</span>
        <div className="privacy-text">
          <strong>Privacy Notice:</strong> Voice recognition uses your browser or operating system speech service. Depending on your browser and its configuration, speech audio may be processed by an external service. CrisisMind does not intentionally store raw microphone audio on its backend. Manual text input is always available instead.
        </div>
      </div>

      {/* Safety Notice & No-Silent-Submit Guarantee */}
      <p className="vr-disclaimer-note">
        <strong>Safety Rule:</strong> Spoken reports are never submitted automatically. Review your transcript, edit any errors if needed, and click <em>"Use Voice Transcript in Report"</em> to populate the details before transmitting.
      </p>
    </div>
  )
}
