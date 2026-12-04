import { useState, useEffect, useRef, useCallback } from 'react'
import { queryAdminVoiceAssistant } from '../services/apiService.js'
import { speakText, stopSpeaking, isSpeechSynthesisSupported } from '../utils/speechSynthesis.js'
import './AdminVoiceAssistant.css'

const ASSISTANT_LANGUAGES = [
  { code: 'en-IN', label: 'English (India)', native: 'English' },
  { code: 'hi-IN', label: 'Hindi (India)', native: 'हिन्दी' },
  { code: 'mr-IN', label: 'Marathi (India)', native: 'मराठी' },
]

const QUICK_PRESETS = {
  'en-IN': [
    { label: 'Incident Summary', query: 'How many incidents are recorded?' },
    { label: 'Critical Incidents', query: 'What are the critical incidents needing attention?' },
    { label: 'Pending Reviews', query: 'How many reviews are pending human sign off?' },
    { label: 'Resource Telemetry', query: 'What is the status of resources?' },
    { label: 'Analytics Summary', query: 'Give me an analytics summary' },
    { label: 'Test Prohibited Action', query: 'Approve incident 5 and dispatch ambulance' },
  ],
  'hi-IN': [
    { label: 'घटना सारांश', query: 'कुल कितनी आपदा घटनाएं दर्ज हैं?' },
    { label: 'गंभीर घटनाएं', query: 'गंभीर घटनाएं दिखाएं' },
    { label: 'लंबित समीक्षाएं', query: 'कितने रिव्यू पेंडिंग हैं?' },
    { label: 'संसाधन स्थिति', query: 'संसाधनों की स्थिति क्या है?' },
    { label: 'एनालिटिक्स', query: 'एनालिटिक्स सारांश दिखाएं' },
    { label: 'प्रतिबंधित क्रिया परीक्षण', query: 'इंसिडेंट ५ को मंजूर करो और एंबुलेंस भेजो' },
  ],
  'mr-IN': [
    { label: 'आपत्ती सारांश', query: 'सिस्टममध्ये एकूण किती आपत्ती आहेत?' },
    { label: 'गंभीर आपत्ती', query: 'गंभीर आपत्ती कोणत्या आहेत?' },
    { label: 'प्रलंबित रिव्ह्यू', query: 'किती पुनरावलोकने प्रलंबित आहेत?' },
    { label: 'संसाधनांची स्थिती', query: 'संसाधनांची स्थिती काय आहे?' },
    { label: 'अ‍ॅनालिटिक्स', query: 'अ‍ॅनालिटिक्स सारांश दाखवा' },
    { label: 'प्रतिबंधित कृती चाचणी', query: 'आपत्ती ५ मंजूर करा आणि रुग्णवाहिका पाठवा' },
  ],
}

/**
 * Sanitize text before adding to in-memory session history.
 * Strips citizen tracking tokens, phone numbers, and bearer credentials.
 */
function sanitizeForSessionHistory(text) {
  if (!text || typeof text !== 'string') return ''
  let sanitized = text
  // Redact tracking tokens (e.g. CM-7A2F-1B2C)
  sanitized = sanitized.replace(/\bCM-[A-Za-z0-9_-]{4,32}\b/gi, '[TOKEN REDACTED]')
  // Redact 10-digit phone numbers
  sanitized = sanitized.replace(/\b\d{10}\b/g, '[PHONE REDACTED]')
  // Redact auth bearer strings
  sanitized = sanitized.replace(/Bearer\s+[A-Za-z0-9._-]+/gi, '[AUTH REDACTED]')
  // Redact potential passwords
  sanitized = sanitized.replace(/(password|secret)[=:\s]+[^\s,]+/gi, '$1: [REDACTED]')
  return sanitized
}

export default function AdminVoiceAssistant() {
  const [isOpen, setIsOpen] = useState(false)
  const [activeTab, setActiveTab] = useState('inquiry') // 'inquiry' | 'history'
  const [selectedLanguage, setSelectedLanguage] = useState('en-IN')
  const [queryInput, setQueryInput] = useState('')
  const [isListening, setIsListening] = useState(false)
  const [isSpeechSupported, setIsSpeechSupported] = useState(true)
  const [permissionState, setPermissionState] = useState('unknown') // 'unknown' | 'granted' | 'denied'
  const [isQuerying, setIsQuerying] = useState(false)
  const [lastResponse, setLastResponse] = useState(null)
  const [lastFailedQuery, setLastFailedQuery] = useState('')
  const [errorMessage, setErrorMessage] = useState('')
  const [screenReaderAnnouncement, setScreenReaderAnnouncement] = useState('')
  const [isSpeaking, setIsSpeaking] = useState(false)
  const [autoSpeak, setAutoSpeak] = useState(false)
  const [sessionHistory, setSessionHistory] = useState([]) // strictly in-memory session history

  const recognitionRef = useRef(null)

  // Verify speech recognition support and microphone permissions
  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SpeechRecognition) {
      setIsSpeechSupported(false)
    }

    if (navigator.permissions && navigator.permissions.query) {
      navigator.permissions
        .query({ name: 'microphone' })
        .then((perm) => {
          setPermissionState(perm.state)
          perm.onchange = () => {
            setPermissionState(perm.state)
          }
        })
        .catch(() => {
          // Permissions query not supported on all browsers
        })
    }
  }, [])

  // Cleanup speech synthesis on unmount
  useEffect(() => {
    return () => {
      stopSpeaking()
      if (recognitionRef.current) {
        try {
          recognitionRef.current.abort()
        } catch {
          // Ignore abort errors
        }
      }
    }
  }, [])

  // Start Speech Recognition (strictly on explicit user click)
  const startListening = useCallback(() => {
    setErrorMessage('')
    setLastFailedQuery('')
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SpeechRecognition) {
      setErrorMessage(
        'Voice input is unavailable in this browser. Please type your query in the box below, or try a supported browser such as Google Chrome or Microsoft Edge.'
      )
      setScreenReaderAnnouncement('Voice input is unavailable in this browser. Please use the text input.')
      return
    }

    try {
      const recognition = new SpeechRecognition()
      recognition.lang = selectedLanguage
      recognition.continuous = false
      recognition.interimResults = true

      recognition.onstart = () => {
        setIsListening(true)
        setPermissionState('granted')
        setScreenReaderAnnouncement(`Microphone active. Listening in ${selectedLanguage === 'mr-IN' ? 'Marathi' : selectedLanguage === 'hi-IN' ? 'Hindi' : 'English'}.`)
      }

      recognition.onresult = (event) => {
        let currentTranscript = ''
        for (let i = event.resultIndex; i < event.results.length; i++) {
          currentTranscript += event.results[i][0].transcript
        }
        setQueryInput(currentTranscript)
      }

      recognition.onerror = (event) => {
        setIsListening(false)
        if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
          setPermissionState('denied')
          setErrorMessage(
            'Microphone access denied. Please click the lock or camera icon in your browser address bar to allow microphone access, or type your query below.'
          )
          setScreenReaderAnnouncement('Microphone access denied. Please allow microphone or type your query.')
        } else if (event.error === 'no-speech') {
          setErrorMessage('No speech was detected. Please click Speak to try again, or type your query in the box.')
          setScreenReaderAnnouncement('No speech detected. Please try again.')
        } else if (event.error === 'network') {
          setErrorMessage('Speech recognition network error. Please check your internet connection or use manual text entry.')
          setScreenReaderAnnouncement('Network error with speech service.')
        } else if (event.error !== 'aborted') {
          setErrorMessage(`Speech recognition error (${event.error}). Please retry or edit text below.`)
          setScreenReaderAnnouncement(`Speech recognition error: ${event.error}`)
        }
      }

      recognition.onend = () => {
        setIsListening(false)
        setScreenReaderAnnouncement('Microphone stopped listening.')
      }

      recognitionRef.current = recognition
      recognition.start()
    } catch (err) {
      setIsListening(false)
      setErrorMessage(`Unable to initialize microphone: ${err.message || 'Please check microphone settings'}`)
      setScreenReaderAnnouncement('Unable to initialize microphone.')
    }
  }, [selectedLanguage])

  // Stop Speech Recognition
  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop()
      } catch {
        // Ignore stop errors
      }
    }
    setIsListening(false)
    setScreenReaderAnnouncement('Microphone stopped.')
  }, [])

  // Execute Voice / Text Query
  const handleSendQuery = async (queryToSend = null) => {
    const rawQuery = queryToSend !== null ? queryToSend : queryInput
    const query = (rawQuery || '').trim()

    if (!query) {
      setErrorMessage('Please enter or speak a question before sending.')
      setScreenReaderAnnouncement('Please enter or speak a question before sending.')
      return
    }

    if (query.length < 3) {
      setErrorMessage('Query must contain at least 3 characters.')
      setScreenReaderAnnouncement('Query is too short. Please enter at least 3 characters.')
      return
    }

    setIsQuerying(true)
    setErrorMessage('')
    setLastFailedQuery('')
    stopSpeaking()
    setIsSpeaking(false)
    setScreenReaderAnnouncement('Sending question to CrisisMind intelligence...')

    try {
      const res = await queryAdminVoiceAssistant(query, selectedLanguage)
      setLastResponse(res)
      setScreenReaderAnnouncement(`Answer received: ${res.answer}`)

      // Record in session history (sanitized, max 10 entries)
      const historyEntry = {
        id: Date.now(),
        query: sanitizeForSessionHistory(query),
        answer: sanitizeForSessionHistory(res.answer),
        intent: res.intent,
        language: res.language,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        is_prohibited: res.is_prohibited,
      }
      setSessionHistory((prev) => [historyEntry, ...prev].slice(0, 10))

      if (autoSpeak && res.spoken_text) {
        handleSpeakAnswer(res.spoken_text, res.language)
      }
    } catch (err) {
      setLastFailedQuery(query)
      setErrorMessage(err.message || 'Error processing query.')
      setScreenReaderAnnouncement(`Query failed: ${err.message || 'Error processing query.'}`)
    } finally {
      setIsQuerying(false)
    }
  }

  // Handle Text-to-Speech Playback
  const handleSpeakAnswer = (textToSpeak, lang = selectedLanguage) => {
    if (!textToSpeak) return

    if (!isSpeechSynthesisSupported()) {
      setErrorMessage('Audio speech synthesis is not supported on this browser. The full response is displayed on screen.')
      setScreenReaderAnnouncement('Speech synthesis is not supported. The answer is displayed on screen.')
      return
    }

    setErrorMessage('')
    setIsSpeaking(true)
    setScreenReaderAnnouncement('Reading answer aloud...')

    const queued = speakText(textToSpeak, {
      lang,
      onStart: () => {
        setIsSpeaking(true)
      },
      onEnd: () => {
        setIsSpeaking(false)
        setScreenReaderAnnouncement('Audio reading complete.')
      },
      onError: (err) => {
        setIsSpeaking(false)
        const errType = err?.error || err?.message || 'synthesis-unavailable'
        if (lang === 'mr-IN') {
          setErrorMessage(
            'मराठी ऑडिओ आवाज (Marathi Voice) या ब्राउझर/सिस्टमवर उपलब्ध नाही किंवा सुरू करता आला नाही. उत्तर वरील स्क्रीनवर पूर्णपणे उपलब्ध आहे. (Windows Settings > Time & Language > Speech मधून मराठी व्हॉइस इन्स्टॉल करू शकता).'
          )
        } else if (lang === 'hi-IN') {
          setErrorMessage(
            'हिन्दी ऑडिओ उपलब्ध नहीं हो सका। उत्तर ऊपर स्क्रीन पर सुरक्षित रूप से प्रदर्शित है।'
          )
        } else {
          setErrorMessage(`Speech synthesis audio could not be played (${errType}). The full answer remains visible on screen.`)
        }
        setScreenReaderAnnouncement('Audio playback could not be started. Complete answer is displayed on screen.')
      },
    })

    if (!queued) {
      setIsSpeaking(false)
      if (lang === 'mr-IN') {
        setErrorMessage('मराठी ऑडिओ सुरू करता आला नाही. उत्तर स्क्रीनवर उपलब्ध आहे.')
      } else {
        setErrorMessage('Speech audio could not be initiated. Complete answer is displayed above.')
      }
    }
  }

  const handleStopSpeaking = () => {
    stopSpeaking()
    setIsSpeaking(false)
    setScreenReaderAnnouncement('Audio stopped.')
  }

  const handlePresetClick = (presetQuery) => {
    setQueryInput(presetQuery)
    handleSendQuery(presetQuery)
  }

  const handleClearHistory = () => {
    setSessionHistory([])
    setScreenReaderAnnouncement('Session voice history cleared.')
  }

  return (
    <div className="admin-voice-assistant-container">
      {/* Screen Reader Live Announcements */}
      <div role="status" aria-live="polite" className="sr-only">
        {screenReaderAnnouncement}
      </div>

      {/* Floating Trigger Pill */}
      {!isOpen && (
        <button
          type="button"
          className="admin-voice-trigger-btn"
          onClick={() => setIsOpen(true)}
          aria-expanded={false}
          aria-label="Open Admin Voice Assistant"
          title="Open Read-Only Multilingual Admin Voice Assistant"
        >
          <span className="trigger-icon" aria-hidden="true">🎙️</span>
          <span className="trigger-label">Voice Assistant</span>
          <span className="trigger-badge">Read-Only</span>
        </button>
      )}

      {/* Floating Assistant Card / Drawer */}
      {isOpen && (
        <div
          className="admin-voice-card"
          role="dialog"
          aria-labelledby="assistant-title"
          aria-modal="false"
        >
          {/* Header */}
          <div className="assistant-header">
            <div className="header-title-group">
              <span className="header-icon" aria-hidden="true">🎙️</span>
              <div>
                <h3 id="assistant-title" className="header-title">
                  Admin Voice Assistant
                </h3>
                <span className="header-badge">Read-Only Decision Support</span>
              </div>
            </div>

            <div className="header-actions">
              {/* Session History Tab Toggle */}
              <div className="history-tab-toggle" role="tablist" aria-label="Assistant views">
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'inquiry'}
                  className={`tab-toggle-btn ${activeTab === 'inquiry' ? 'active' : ''}`}
                  onClick={() => setActiveTab('inquiry')}
                >
                  Inquiry
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'history'}
                  className={`tab-toggle-btn ${activeTab === 'history' ? 'active' : ''}`}
                  onClick={() => setActiveTab('history')}
                >
                  History ({sessionHistory.length})
                </button>
              </div>

              <button
                type="button"
                className="assistant-close-btn"
                onClick={() => {
                  setIsOpen(false)
                  stopSpeaking()
                  stopListening()
                }}
                aria-label="Close Voice Assistant"
              >
                ✕
              </button>
            </div>
          </div>

          {/* MAIN INQUIRY VIEW */}
          {activeTab === 'inquiry' && (
            <>
              {/* Language Selector */}
              <div className="assistant-languages">
                <span className="lang-label" id="lang-select-label">Language:</span>
                <div className="lang-buttons" role="radiogroup" aria-labelledby="lang-select-label">
                  {ASSISTANT_LANGUAGES.map((lang) => (
                    <button
                      key={lang.code}
                      type="button"
                      role="radio"
                      aria-checked={selectedLanguage === lang.code}
                      className={`lang-btn ${selectedLanguage === lang.code ? 'active' : ''}`}
                      onClick={() => setSelectedLanguage(lang.code)}
                    >
                      <span className="native-text">{lang.native}</span>
                    </button>
                  ))}
                </div>
              </div>

              {/* Quick Presets */}
              <div className="assistant-presets">
                <div className="presets-header">
                  <span className="presets-title">Quick Inquiries:</span>
                </div>
                <div className="presets-pills">
                  {(QUICK_PRESETS[selectedLanguage] || QUICK_PRESETS['en-IN']).map((preset) => (
                    <button
                      key={preset.label}
                      type="button"
                      className="preset-pill"
                      onClick={() => handlePresetClick(preset.query)}
                      disabled={isQuerying}
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Query Input Section */}
              <div className="assistant-input-section">
                {!isSpeechSupported && (
                  <div className="assistant-unsupported-notice" role="note" aria-label="Speech recognition compatibility notice">
                    <span className="notice-icon" aria-hidden="true">ℹ️</span>
                    <div className="notice-text">
                      <strong>Voice input unavailable in this browser:</strong> Speech recognition is not supported in your current browser. You can type your administrative question in the box below. For voice dictation, a supported browser such as <strong>Google Chrome</strong> or <strong>Microsoft Edge</strong> is recommended (compatibility may vary across devices). Manual text queries remain fully operational.
                    </div>
                  </div>
                )}

                <div className="mic-guidance-note">
                  <span aria-hidden="true">💡</span>
                  <span>Click <strong>Speak</strong> or type your question below. Mic access is only active when clicked.</span>
                </div>

                <div className="input-controls-row">
                  {isSpeechSupported ? (
                    <button
                      type="button"
                      className={`mic-toggle-btn ${isListening ? 'listening' : ''}`}
                      onClick={isListening ? stopListening : startListening}
                      disabled={isQuerying}
                      aria-pressed={isListening}
                      aria-label={isListening ? 'Stop Listening' : 'Start Listening via Microphone'}
                    >
                      {isListening ? '⏹️ Stop' : '🎙️ Speak'}
                    </button>
                  ) : (
                    <span className="speech-unsupported-note" title="Web Speech API not available in this browser">
                      ⚠️ Mic unavailable
                    </span>
                  )}

                  <input
                    type="text"
                    className="assistant-query-input"
                    aria-label="Ask CrisisMind administrative question"
                    placeholder={
                      selectedLanguage === 'mr-IN'
                        ? 'येथे प्रश्न विचारा किंवा बोला...'
                        : selectedLanguage === 'hi-IN'
                          ? 'यहाँ प्रश्न पूछें या बोलें...'
                          : 'Ask about incidents, reviews, telemetry...'
                    }
                    value={queryInput}
                    onChange={(e) => setQueryInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') handleSendQuery()
                    }}
                    disabled={isQuerying}
                  />

                  <button
                    type="button"
                    className="query-submit-btn"
                    onClick={() => handleSendQuery()}
                    disabled={isQuerying || !queryInput.trim()}
                    aria-label="Submit Question"
                  >
                    {isQuerying ? 'Querying...' : 'Ask'}
                  </button>
                </div>

                {/* Visible recording indicator */}
                {isListening && (
                  <div className="live-listening-indicator" role="status">
                    <span className="pulse-dot" aria-hidden="true" />
                    <span>
                      Listening in <strong>{selectedLanguage === 'mr-IN' ? 'मराठी' : selectedLanguage === 'hi-IN' ? 'हिन्दी' : 'English'}</strong>... Speak now
                    </span>
                  </div>
                )}

                {/* Permission denied warning */}
                {!isListening && permissionState === 'denied' && (
                  <div className="mic-denied-badge" role="alert">
                    ⚠️ Microphone access is blocked in browser settings. You can click the address bar lock icon to allow it, or type your query.
                  </div>
                )}
              </div>

              {/* Error Message with Retry */}
              {errorMessage && (
                <div className="assistant-error-banner" role="alert" aria-live="assertive">
                  <div className="error-content-row">
                    <span className="error-text">⚠️ {errorMessage}</span>
                    {lastFailedQuery && (
                      <button
                        type="button"
                        className="btn-error-retry"
                        onClick={() => handleSendQuery(lastFailedQuery)}
                        disabled={isQuerying}
                        aria-label="Retry query"
                      >
                        🔄 Retry
                      </button>
                    )}
                  </div>
                </div>
              )}

              {/* Response Display Section */}
              {lastResponse && (
                <div className="assistant-response-card" role="region" aria-label="Assistant Answer">
                  <div className="response-meta-row">
                    <span className={`intent-badge ${lastResponse.is_prohibited ? 'prohibited' : ''}`}>
                      {lastResponse.is_prohibited ? '⛔ Action Prohibited' : `Intent: ${lastResponse.intent}`}
                    </span>
                    <span className="response-timestamp">
                      {new Date(lastResponse.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </span>
                  </div>

                  {lastResponse.is_prohibited && (
                    <div className="prohibited-warning-box">
                      <strong>Zero-Autonomous-Dispatch Safety Protocol:</strong>
                      <p>
                        Voice commands cannot alter database records, modify reviews, or deploy simulated resources.
                        Please execute verified actions manually in the authorized workflow.
                      </p>
                    </div>
                  )}

                  <div className="response-answer-text">
                    <p>{lastResponse.answer}</p>
                  </div>

                  {/* Audio Controls */}
                  <div className="response-audio-controls">
                    {isSpeaking ? (
                      <button
                        type="button"
                        className="audio-btn stop"
                        onClick={handleStopSpeaking}
                        aria-label="Stop audio speech"
                      >
                        ⏹️ Stop Speaking
                      </button>
                    ) : (
                      <button
                        type="button"
                        className="audio-btn speak"
                        onClick={() => handleSpeakAnswer(lastResponse.spoken_text, lastResponse.language)}
                        aria-label="Read answer aloud via Text-to-Speech"
                      >
                        🔊 Read Aloud
                      </button>
                    )}

                    <label className="auto-speak-toggle">
                      <input
                        type="checkbox"
                        checked={autoSpeak}
                        onChange={(e) => setAutoSpeak(e.target.checked)}
                      />
                      <span>Auto-speak</span>
                    </label>
                  </div>
                </div>
              )}
            </>
          )}

          {/* SESSION HISTORY VIEW */}
          {activeTab === 'history' && (
            <div className="assistant-history-view" role="region" aria-label="Session Voice History">
              <div className="history-header-row">
                <span className="history-title">Session Inquiries ({sessionHistory.length})</span>
                {sessionHistory.length > 0 && (
                  <button
                    type="button"
                    className="clear-history-btn"
                    onClick={handleClearHistory}
                    aria-label="Clear session history"
                  >
                    🗑️ Clear History
                  </button>
                )}
              </div>

              {sessionHistory.length === 0 ? (
                <div className="empty-history-state">
                  <p>No voice queries recorded in this session yet.</p>
                  <small>Questions and answers in this browser session will appear here temporarily.</small>
                </div>
              ) : (
                <div className="history-items-list">
                  {sessionHistory.map((item) => (
                    <div key={item.id} className="history-item-card">
                      <div className="history-item-meta">
                        <span className="history-item-lang">{item.language}</span>
                        <span className="history-item-time">{item.timestamp}</span>
                        <span className={`history-item-badge ${item.is_prohibited ? 'prohibited' : ''}`}>
                          {item.is_prohibited ? 'Blocked' : item.intent}
                        </span>
                      </div>
                      <div className="history-item-q">
                        <strong>Q:</strong> {item.query}
                      </div>
                      <div className="history-item-a">
                        <strong>A:</strong> {item.answer}
                      </div>
                      <div className="history-item-actions">
                        <button
                          type="button"
                          className="btn-history-reask"
                          onClick={() => {
                            setActiveTab('inquiry')
                            setQueryInput(item.query)
                          }}
                          aria-label={`Reuse query: ${item.query}`}
                        >
                          ↩ Re-ask
                        </button>
                        <button
                          type="button"
                          className="btn-history-speak"
                          onClick={() => handleSpeakAnswer(item.answer, item.language)}
                          aria-label="Speak answer aloud"
                        >
                          🔊 Speak
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Safety & Speech Privacy Disclaimer */}
          <div className="assistant-footer-disclaimer" role="note" aria-label="Safety and speech privacy notice">
            <p className="disclaimer-line">
              🔒 <strong>Read-Only Mode:</strong> Discloses aggregate operational status only. No citizen contact details, tokens, or passwords are stored or spoken.
            </p>
            <p className="disclaimer-line">
              🛡️ <strong>Speech Privacy:</strong> Voice recognition uses your browser or operating system speech service. Depending on your browser and its configuration, speech audio may be processed by an external service. CrisisMind does not intentionally store raw microphone audio on its backend. Manual text input is always available instead.
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
