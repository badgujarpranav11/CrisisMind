import { useState, useEffect, useCallback } from 'react'
import Navbar from '../components/Navbar.jsx'
import ImageUpload from '../components/ImageUpload.jsx'
import VoiceReportInput from '../components/VoiceReportInput.jsx'
import VoiceReviewPanel from '../components/VoiceReviewPanel.jsx'
import { submitEmergencyReport, submitEmergencySOS, trackEmergencyReport, extractVoiceIntelligence } from '../services/apiService.js'
import { useNetworkStatus } from '../hooks/useNetworkStatus.js'
import {
  saveOfflineDraft,
  getAllDrafts,
  deleteDraft,
  clearSubmittedDrafts,
  clearAllLocalDrafts,
  generateIdempotencyKey,
  QUEUE_STATUS,
} from '../services/offlineQueueService.js'
import { addSyncListener, syncSingleDraft, syncAllPending } from '../services/syncService.js'
import { compressImageFile } from '../utils/imageCompressor.js'
import { speakText, stopSpeaking } from '../utils/speechSynthesis.js'
import { extractTrackingTokenFromSpeech, formatStatusForSpeech } from '../utils/tokenRecognizer.js'
import './CitizenPortal.css'

export default function CitizenPortal() {
  const {
    isFullyConnected,
    lowBandwidthMode,
    toggleLowBandwidthMode,
    checkConnectivity,
  } = useNetworkStatus()

  const [activeTab, setActiveTab] = useState('report') // 'report' | 'queue' | 'track'
  const [reportingMode, setReportingMode] = useState('text') // 'text' | 'voice'
  const [showInlineVoiceAssist, setShowInlineVoiceAssist] = useState(false)
  const [location, setLocation] = useState('')
  const [description, setDescription] = useState('')
  const [isVoiceRecording, setIsVoiceRecording] = useState(false)
  const [aiExtractedData, setAiExtractedData] = useState(null)
  const [isAiAnalyzing, setIsAiAnalyzing] = useState(false)
  const [imageFile, setImageFile] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')
  const [offlineNotice, setOfflineNotice] = useState('')
  const [isDetectingGps, setIsDetectingGps] = useState(false)

  // Demo SOS modal state
  const [isSosModalOpen, setIsSosModalOpen] = useState(false)
  const [isAcquiringSosGps, setIsAcquiringSosGps] = useState(false)
  const [sosLocation, setSosLocation] = useState('')
  const [sosCoords, setSosCoords] = useState(null)
  const [sosDisaster, setSosDisaster] = useState('Flood')
  const [sosDescription, setSosDescription] = useState('Urgent SOS Beacon Activated. Immediate triage decision support needed.')
  const [isTransmittingSos, setIsTransmittingSos] = useState(false)
  const [sosError, setSosError] = useState('')

  // Report submission result state
  const [submissionResult, setSubmissionResult] = useState(null)

  // Status tracking state
  const [trackingIdInput, setTrackingIdInput] = useState('')
  const [trackedReport, setTrackedReport] = useState(null)
  const [isTrackingLoading, setIsTrackingLoading] = useState(false)
  const [trackingError, setTrackingError] = useState('')
  const [disasterType, setDisasterType] = useState('Auto-Detect')

  // Phase 3A: Voice status tracking & Text-to-Speech state
  const [trackingLang, setTrackingLang] = useState('mr-IN')
  const [isVoiceTrackingListening, setIsVoiceTrackingListening] = useState(false)
  const [voiceTrackInterim, setVoiceTrackInterim] = useState('')
  const [candidateToken, setCandidateToken] = useState(null)
  const [isSpeakingStatus, setIsSpeakingStatus] = useState(false)
  const [spokenStatusText, setSpokenStatusText] = useState('')

  // Offline queue state
  const [drafts, setDrafts] = useState([])
  const [pendingDraftsCount, setPendingDraftsCount] = useState(0)
  const [isSyncingAll, setIsSyncingAll] = useState(false)
  const [syncFeedback, setSyncFeedback] = useState('')

  const quickPhrasesByDisaster = {
    'Auto-Detect': [
      'People trapped and need rescue',
      'Elderly or children present',
      'Road access blocked',
      'Critical medical emergency',
      'Power lines down',
    ],
    Flood: [
      'Rising floodwater',
      'People trapped on roof',
      'Elderly residents need help',
      'Road completely submerged',
      'Water entered homes',
    ],
    Fire: [
      'Flames spreading fast',
      'Dense smoke inhalation hazard',
      'Trapped on upper floors',
      'Exit staircase blocked by fire',
      'Chemical fumes / burn victims',
    ],
    Earthquake: [
      'Building partially collapsed',
      'Victims trapped under rubble',
      'Strong aftershocks shaking',
      'Gas leak / smell detected',
      'Deep fissures on road',
    ],
    Cyclone: [
      'Roofs blown off',
      'Uprooted trees blocking roads',
      'Power poles and wires down',
      'Extreme wind gusts & debris',
      'Storm surge coastal flooding',
    ],
  }

  const currentQuickPhrases = quickPhrasesByDisaster[disasterType] || quickPhrasesByDisaster['Auto-Detect']

  const refreshDrafts = useCallback(async () => {
    try {
      const records = await getAllDrafts()
      setDrafts(records)
      const pending = records.filter(
        (d) =>
          d.status === QUEUE_STATUS.PENDING ||
          d.status === QUEUE_STATUS.FAILED ||
          d.status === 'queued',
      )
      setPendingDraftsCount(pending.length)
    } catch {
      // IndexedDB access issue
    }
  }, [])

  useEffect(() => {
    refreshDrafts()
    const unsubSync = addSyncListener((event) => {
      if (
        event?.type === 'DRAFT_SYNCED' ||
        event?.type === 'DRAFT_FAILED' ||
        event?.type === 'DRAFT_NEEDS_REVIEW' ||
        event?.type === 'SYNC_COMPLETED'
      ) {
        refreshDrafts()
      }
    })
    return () => {
      unsubSync()
      stopSpeaking()
    }
  }, [refreshDrafts])

  function appendQuickPhrase(phrase) {
    setDescription((prev) => (prev ? `${prev}, ${phrase}` : phrase))
  }

  function handleAutoGps() {
    if (!navigator.geolocation) {
      setError('Geolocation is not supported by your browser.')
      return
    }

    setIsDetectingGps(true)
    setError('')

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude, longitude } = pos.coords
        setLocation(`GPS: ${latitude.toFixed(5)}, ${longitude.toFixed(5)}`)
        setIsDetectingGps(false)
      },
      (err) => {
        setIsDetectingGps(false)
        setError(`Unable to retrieve GPS coordinates: ${err.message}`)
      },
      { timeout: 8000, enableHighAccuracy: true },
    )
  }

  const acquireSosGps = useCallback(() => {
    if (!navigator.geolocation) {
      setSosError('Browser geolocation is not available. Enter your location manually below.')
      return
    }

    setIsAcquiringSosGps(true)
    setSosError('')

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude, longitude, accuracy } = pos.coords
        setSosCoords({ latitude, longitude, accuracy })
        setSosLocation(`GPS Beacon: ${latitude.toFixed(5)}, ${longitude.toFixed(5)}`)
        setIsAcquiringSosGps(false)
      },
      (err) => {
        setIsAcquiringSosGps(false)
        setSosError(`GPS permission denied or unavailable (${err.message}). Please enter your landmark or street manually below.`)
      },
      { timeout: 7000, enableHighAccuracy: true },
    )
  }, [])

  function handleOpenSosModal() {
    setIsSosModalOpen(true)
    setSosError('')
    setSosDisaster(disasterType !== 'Auto-Detect' ? disasterType : 'Flood')
    setSosDescription('Simulated Emergency Panic Beacon Activated. Rapid decision-support dispatch requested.')
    acquireSosGps()
  }

  async function handleConfirmSosTransmission() {
    if (!sosLocation.trim()) {
      setSosError('Please provide a valid location or landmark for the SOS beacon.')
      return
    }

    if (!isFullyConnected) {
      await handleSaveOfflineSosDraft()
      return
    }

    setIsTransmittingSos(true)
    setSosError('')

    try {
      const idempotencyKey = generateIdempotencyKey()
      const data = await submitEmergencySOS(
        sosLocation.trim(),
        sosDescription.trim(),
        sosDisaster,
        sosCoords,
        idempotencyKey,
      )

      setIsSosModalOpen(false)
      setSubmissionResult(data)
    } catch (err) {
      setSosError(
        `${err.message || 'Transmission failed.'} You can save this as an offline draft to sync when connection restores.`,
      )
    } finally {
      setIsTransmittingSos(false)
    }
  }

  async function handleSaveOfflineSosDraft() {
    if (!sosLocation.trim()) {
      setSosError('Please provide a valid location or landmark for the offline SOS draft.')
      return
    }

    setIsTransmittingSos(true)
    setSosError('')

    try {
      await saveOfflineDraft({
        location: sosLocation.trim(),
        description: sosDescription.trim(),
        disaster_type: sosDisaster,
        coordinates: sosCoords,
        is_sos: true,
        report_type: 'sos',
      })

      setIsSosModalOpen(false)
      await refreshDrafts()
      setOfflineNotice(
        'Simulated SOS draft saved to device queue. NOTICE: Offline reports have NOT reached dispatchers. In actual danger, call 112 directly.',
      )
    } catch (err) {
      setSosError(err.message || 'Unable to save offline SOS draft.')
    } finally {
      setIsTransmittingSos(false)
    }
  }

  // Auto-refresh tracked report status (lower frequency in low-bandwidth mode)
  useEffect(() => {
    const token = trackedReport?.tracking_token || submissionResult?.tracking_token
    if (!token) return

    const pollInterval = lowBandwidthMode ? 35000 : 10000
    const interval = setInterval(async () => {
      try {
        const data = await trackEmergencyReport(token)
        if (data.incident) {
          setTrackedReport(data.incident)
        }
      } catch {
        // Silently preserve current status on transient network glitch
      }
    }, pollInterval)

    return () => clearInterval(interval)
  }, [trackedReport?.tracking_token, submissionResult?.tracking_token, lowBandwidthMode])

  function handleVoiceTranscriptConfirmed(voiceText, mode) {
    setError('')
    if (mode === 'replace') {
      setDescription(voiceText)
    } else {
      setDescription((prev) => {
        const trimmed = prev.trim()
        return trimmed ? `${trimmed}\n${voiceText}` : voiceText
      })
    }
  }

  async function handleAnalyzeVoiceWithAI(transcriptText, language = 'en-IN') {
    if (!transcriptText || transcriptText.trim().length < 3) {
      setError('Voice transcript is too short to analyze with AI.')
      return
    }
    setIsAiAnalyzing(true)
    setError('')
    try {
      const extracted = await extractVoiceIntelligence(transcriptText, language)
      setAiExtractedData(extracted)
    } catch (err) {
      setError(err.message || 'Unable to extract structured intelligence from voice. You can still use the raw transcript.')
    } finally {
      setIsAiAnalyzing(false)
    }
  }

  function handleApplyVoiceReview(confirmedFacts) {
    if (confirmedFacts.location) {
      setLocation(confirmedFacts.location)
    }
    if (confirmedFacts.disasterType && confirmedFacts.disasterType !== 'Auto-Detect') {
      setDisasterType(confirmedFacts.disasterType)
    }
    if (confirmedFacts.description) {
      setDescription(confirmedFacts.description)
    }
    setAiExtractedData(null)
    setOfflineNotice('✓ Voice incident facts applied to your emergency report! Please review the form below and submit.')
    setError('')
  }

  function handleCancelVoiceReview() {
    setAiExtractedData(null)
  }

  async function handleSaveOfflineDraft() {
    if (isVoiceRecording) {
      setError('Voice recording is currently active. Please stop voice recording and confirm your transcript before saving.')
      return
    }
    if (location.trim().length < 2) {
      setError('Please provide a valid location or landmark.')
      return
    }
    if (description.trim().length < 10) {
      setError('Please describe the emergency in at least 10 characters.')
      return
    }

    setIsLoading(true)
    setError('')
    setOfflineNotice('')

    try {
      let imageDataUrl = null
      let imageName = null

      if (imageFile) {
        const compressed = await compressImageFile(imageFile, {
          maxWidth: lowBandwidthMode ? 800 : 1024,
          quality: lowBandwidthMode ? 0.5 : 0.7,
        })
        imageDataUrl = compressed.dataUrl
        imageName = compressed.file.name
      }

      await saveOfflineDraft({
        location: location.trim(),
        description: description.trim(),
        disaster_type: disasterType,
        image_data: imageDataUrl,
        image_name: imageName,
        is_sos: false,
        report_type: 'standard',
      })

      setLocation('')
      setDescription('')
      setImageFile(null)
      await refreshDrafts()
      setOfflineNotice(
        'Emergency report saved to local queue on your device. NOTICE: It has NOT reached dispatchers yet. Please sync when online or dial 112 in immediate life threat.',
      )
    } catch (err) {
      setError(err.message || 'Unable to save offline draft.')
    } finally {
      setIsLoading(false)
    }
  }

  async function handleReportSubmit(e) {
    e.preventDefault()
    if (isVoiceRecording) {
      setError('Voice recording is currently active. Please stop voice recording and confirm your transcript before transmitting.')
      return
    }
    if (location.trim().length < 2) {
      setError('Please provide a valid location or landmark.')
      return
    }
    if (description.trim().length < 10) {
      setError('Please describe the emergency in at least 10 characters.')
      return
    }

    // If completely offline or backend unreachable, route to offline queue automatically
    if (!isFullyConnected) {
      await handleSaveOfflineDraft()
      return
    }

    setIsLoading(true)
    setError('')
    setOfflineNotice('')

    try {
      let uploadFile = imageFile
      if (imageFile && lowBandwidthMode) {
        // Compress image in browser before sending to save cellular uplink bandwidth
        const compressed = await compressImageFile(imageFile, { maxWidth: 800, quality: 0.5 })
        uploadFile = compressed.file
      }

      const data = await submitEmergencyReport(location.trim(), description.trim(), uploadFile, disasterType)
      setSubmissionResult(data)
      setLocation('')
      setDescription('')
      setImageFile(null)
    } catch (err) {
      // If network transmission fails, offer or save as offline draft
      setError(
        `${err.message || 'Unable to submit report.'} You can save it as an offline draft to sync when connection stabilizes.`,
      )
    } finally {
      setIsLoading(false)
    }
  }

  async function handleSyncSingleDraft(draft) {
    try {
      setSyncFeedback(`Syncing report for "${draft.location}"…`)
      const result = await syncSingleDraft(draft.id)
      await refreshDrafts()
      if (result.success) {
        setSyncFeedback(`Draft for "${draft.location}" confirmed! Tracking ID: ${result.tracking_token}`)
      } else {
        setSyncFeedback(`Sync note: ${result.error || 'Failed to sync draft'}`)
      }
    } catch (err) {
      await refreshDrafts()
      setSyncFeedback(`Failed to sync draft: ${err.message}`)
    }
  }

  async function handleSyncAllDrafts() {
    if (!isFullyConnected) {
      setSyncFeedback('Cannot sync: no live connection to CrisisMind server.')
      return
    }

    setIsSyncingAll(true)
    setSyncFeedback('Synchronizing local reports with Command Center…')
    try {
      const syncResult = await syncAllPending()
      await refreshDrafts()
      if (syncResult?.aborted) {
        setSyncFeedback(syncResult.reason || 'Sync aborted: CrisisMind backend is unreachable.')
      } else if (syncResult?.skipped) {
        setSyncFeedback(syncResult.reason || 'Sync is already in progress.')
      } else {
        const stats = syncResult?.summary || syncResult || {}
        const transmitted = stats.synced ?? 0
        const failed = stats.failed ?? 0
        const needsReview = stats.needsReview ?? stats.review ?? 0
        setSyncFeedback(`Sync complete: ${transmitted} transmitted, ${failed} failed, ${needsReview} require review.`)
      }
    } catch (err) {
      setSyncFeedback(`Sync error: ${err.message}`)
    } finally {
      setIsSyncingAll(false)
    }
  }

  async function handleDeleteDraft(id) {
    await deleteDraft(id)
    await refreshDrafts()
  }

  async function handleClearAllDrafts() {
    if (
      window.confirm(
        'PRIVACY PURGE: Permanently delete all saved offline drafts and local incident records from this device?',
      )
    ) {
      await clearAllLocalDrafts()
      await refreshDrafts()
      setSyncFeedback('All local offline data cleared.')
    }
  }

  async function executeTrackingLookup(token) {
    const cleanToken = (token || '').trim().toUpperCase()
    if (!cleanToken) {
      setTrackingError('Enter your tracking ID.')
      return
    }

    setIsTrackingLoading(true)
    setTrackingError('')
    setTrackedReport(null)
    setSpokenStatusText('')
    stopSpeaking()
    setIsSpeakingStatus(false)

    try {
      const data = await trackEmergencyReport(cleanToken)
      setTrackedReport(data.incident)
      const spoken = formatStatusForSpeech(data.incident, trackingLang)
      setSpokenStatusText(spoken)
    } catch (err) {
      setTrackingError(err.message || 'Report not found. Check your tracking ID.')
    } finally {
      setIsTrackingLoading(false)
    }
  }

  async function handleTrackSubmit(e) {
    if (e && e.preventDefault) e.preventDefault()
    await executeTrackingLookup(trackingIdInput)
  }

  function handleStartVoiceTracking() {
    const SpeechRecognition = typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition)
    if (!SpeechRecognition) {
      setTrackingError('Speech recognition is not supported in this browser. Please type your tracking code.')
      return
    }

    setTrackingError('')
    setVoiceTrackInterim('')
    setCandidateToken(null)
    setIsVoiceTrackingListening(true)

    try {
      const recognizer = new SpeechRecognition()
      recognizer.lang = trackingLang
      recognizer.interimResults = true
      recognizer.maxAlternatives = 1

      recognizer.onresult = (event) => {
        let transcript = ''
        for (let i = event.resultIndex; i < event.results.length; i++) {
          transcript += event.results[i][0].transcript
        }
        setVoiceTrackInterim(transcript)

        const token = extractTrackingTokenFromSpeech(transcript)
        if (token) {
          setCandidateToken(token)
          recognizer.stop()
        }
      }

      recognizer.onerror = (event) => {
        setIsVoiceTrackingListening(false)
        if (event.error !== 'no-speech') {
          setTrackingError(`Voice recognition error: ${event.error}. Please type your tracking code.`)
        }
      }

      recognizer.onend = () => {
        setIsVoiceTrackingListening(false)
      }

      recognizer.start()
    } catch {
      setIsVoiceTrackingListening(false)
      setTrackingError('Unable to activate microphone. Please type your tracking code.')
    }
  }

  function handleConfirmCandidateToken() {
    if (candidateToken) {
      setTrackingIdInput(candidateToken)
      const tokenToLookup = candidateToken
      setCandidateToken(null)
      setVoiceTrackInterim('')
      executeTrackingLookup(tokenToLookup)
    }
  }

  function handleCancelCandidateToken() {
    setCandidateToken(null)
    setVoiceTrackInterim('')
  }

  function handleSpeakStatus() {
    if (!trackedReport) return
    const textToSpeak = spokenStatusText || formatStatusForSpeech(trackedReport, trackingLang)
    setSpokenStatusText(textToSpeak)

    speakText(textToSpeak, {
      lang: trackingLang,
      onStart: () => setIsSpeakingStatus(true),
      onEnd: () => setIsSpeakingStatus(false),
      onError: () => setIsSpeakingStatus(false),
    })
  }

  function handleStopSpeech() {
    stopSpeaking()
    setIsSpeakingStatus(false)
  }

  return (
    <div className="citizen-portal-shell">
      <Navbar />

      <div className="citizen-hotline-notice">
        <span>🚨</span>
        <p>
          <strong>Immediate Life Threat?</strong> Call <strong>112 / 911</strong> immediately.
          This portal transmits your report directly into the Command Center triage queue.
        </p>
      </div>

      <div className="network-resilience-bar">
        <div className="network-status-indicator">
          <span className={`status-dot-pulse ${isFullyConnected ? 'online' : 'offline'}`} />
          <span className="network-status-text">
            {isFullyConnected ? 'ONLINE: Connected to CrisisMind' : 'OFFLINE / UNREACHABLE: Local Queue Active'}
          </span>
          <button
            type="button"
            className="check-conn-btn"
            onClick={checkConnectivity}
            title="Probe backend reachability"
          >
            Probe
          </button>
        </div>

        <div className="bandwidth-toggle-container">
          <label className="toggle-label" htmlFor="low-bandwidth-mode-switch">
            <span>Low-Bandwidth Mode</span>
            <input
              id="low-bandwidth-mode-switch"
              type="checkbox"
              checked={lowBandwidthMode}
              onChange={toggleLowBandwidthMode}
            />
          </label>
        </div>
      </div>

      <main className="citizen-content-container">
        <div className="citizen-tabs-header">
          <button
            type="button"
            className={`tab-btn ${activeTab === 'report' ? 'active' : ''}`}
            onClick={() => setActiveTab('report')}
          >
            Report Emergency
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === 'queue' ? 'active' : ''}`}
            onClick={() => {
              setActiveTab('queue')
              refreshDrafts()
            }}
          >
            Offline Queue {pendingDraftsCount > 0 && <span className="tab-badge">{pendingDraftsCount}</span>}
          </button>
          <button
            type="button"
            className={`tab-btn ${activeTab === 'track' ? 'active' : ''}`}
            onClick={() => setActiveTab('track')}
          >
            Track My Report
          </button>
        </div>

        {activeTab === 'report' && (
          <section className="portal-card" aria-labelledby="report-form-title">
            {!submissionResult ? (
              <>
                <div className="card-header-clean">
                  <span className="portal-tag">CITIZEN EMERGENCY REPORT</span>
                  <h1 id="report-form-title">Submit Incident Report</h1>
                  <p>Provide verified on-the-ground details to assist dispatch triage.</p>
                </div>

                {/* Simulated Emergency GPS SOS Module */}
                <div className="demo-sos-module">
                  <div className="demo-sos-badge">PROTOTYPE EXERCISE SIMULATION</div>
                  <div className="demo-sos-header">
                    <span className="demo-sos-icon" aria-hidden="true">🚨</span>
                    <div>
                      <h3>One-Touch Demo GPS SOS</h3>
                      <p>
                        Prototype simulation only: Generates a priority triage beacon using device GPS.
                        <strong> Does NOT contact 911/112 or dispatch real responders.</strong>
                      </p>
                    </div>
                  </div>

                  <button
                    type="button"
                    className="btn-trigger-sos"
                    onClick={handleOpenSosModal}
                  >
                    <span className="sos-beacon-ping" />
                    <span>ACTIVATE DEMO SOS BEACON</span>
                  </button>
                </div>

                {error && (
                  <div className="alert-message error" role="alert">
                    {error}
                  </div>
                )}
                {offlineNotice && (
                  <div className="alert-message warning" role="alert">
                    {offlineNotice}
                  </div>
                )}

                {/* Reporting Input Mode Switcher */}
                <div className="reporting-mode-switcher" role="tablist" aria-label="Reporting Mode Selection">
                  <button
                    type="button"
                    role="tab"
                    id="mode-text-tab"
                    aria-selected={reportingMode === 'text'}
                    className={`mode-switch-btn ${reportingMode === 'text' ? 'active' : ''}`}
                    onClick={() => setReportingMode('text')}
                  >
                    <span className="mode-icon" aria-hidden="true">✍️</span>
                    <span>Standard Text Mode</span>
                  </button>
                  <button
                    type="button"
                    role="tab"
                    id="mode-voice-tab"
                    aria-selected={reportingMode === 'voice'}
                    className={`mode-switch-btn ${reportingMode === 'voice' ? 'active' : ''}`}
                    onClick={() => setReportingMode('voice')}
                  >
                    <span className="mode-icon" aria-hidden="true">🎙️</span>
                    <span>Multilingual Voice Mode</span>
                    <span className="mode-tag-pill">मराठी • हिन्दी • EN</span>
                  </button>
                </div>

                {/* Prominent Voice Mode Intake Banner */}
                {reportingMode === 'voice' && (
                  <div className="voice-mode-intro-banner" role="region" aria-label="Voice Reporting Assistant">
                    <div className="voice-mode-intro-header">
                      <span className="voice-pulse-icon" aria-hidden="true">🎙️</span>
                      <div>
                        <h3>Voice-First Emergency Reporting</h3>
                        <p>
                          Record your report in <strong>Marathi (मराठी)</strong>, <strong>Hindi (हिन्दी)</strong>, or <strong>English (India)</strong>. Dictate the emergency, review or edit the recognized transcript, and submit using the standard crisis triage pipeline.
                        </p>
                      </div>
                    </div>
                    <VoiceReportInput
                      onTranscriptConfirmed={handleVoiceTranscriptConfirmed}
                      onRecordingStateChange={setIsVoiceRecording}
                      onAnalyzeWithAI={handleAnalyzeVoiceWithAI}
                      isAiAnalyzing={isAiAnalyzing}
                      disabled={isLoading}
                      initialTranscript={description}
                    />

                    {aiExtractedData && (
                      <VoiceReviewPanel
                        extractedData={aiExtractedData}
                        onApplyToReport={handleApplyVoiceReview}
                        onReturnToTranscript={handleCancelVoiceReview}
                        disabled={isLoading}
                      />
                    )}
                  </div>
                )}

                <form onSubmit={handleReportSubmit} className="citizen-form">
                  <div className="form-group">
                    <label htmlFor="citizen-disaster">Disaster Category</label>
                    <select
                      id="citizen-disaster"
                      className="form-input"
                      value={disasterType}
                      onChange={(e) => setDisasterType(e.target.value)}
                    >
                      <option value="Auto-Detect">Auto-Detect (AI Classification)</option>
                      <option value="Flood">🌊 Flood (Water / Inundation)</option>
                      <option value="Fire">🔥 Fire (Structural / Wildfire)</option>
                      <option value="Earthquake">🏚️ Earthquake (Tremors / Collapse)</option>
                      <option value="Cyclone">🌀 Cyclone (Gale Storm / Flying Debris)</option>
                    </select>
                  </div>

                  <div className="form-group">
                    <div className="label-with-action">
                      <label htmlFor="citizen-location">Location / Address</label>
                      <button
                        type="button"
                        className="gps-btn"
                        onClick={handleAutoGps}
                        disabled={isDetectingGps}
                      >
                        {isDetectingGps ? 'Locating…' : '📍 Auto-detect GPS'}
                      </button>
                    </div>
                    <input
                      id="citizen-location"
                      type="text"
                      className="form-input"
                      placeholder="e.g. Connaught Place, New Delhi or landmark"
                      value={location}
                      onChange={(e) => setLocation(e.target.value)}
                      required
                    />
                  </div>

                  <div className="form-group">
                    <div className="label-with-action">
                      <label htmlFor="citizen-description">Emergency Situation & Details</label>
                      {reportingMode === 'text' && (
                        <button
                          type="button"
                          className="btn-toggle-voice-assist"
                          onClick={() => setShowInlineVoiceAssist((prev) => !prev)}
                          aria-expanded={showInlineVoiceAssist}
                        >
                          {showInlineVoiceAssist ? '✕ Close Voice Input' : '🎙️ Open Voice Dictation'}
                        </button>
                      )}
                    </div>

                    {/* Inline Voice dictation in standard text mode */}
                    {reportingMode === 'text' && showInlineVoiceAssist && (
                      <>
                        <VoiceReportInput
                          onTranscriptConfirmed={handleVoiceTranscriptConfirmed}
                          onRecordingStateChange={setIsVoiceRecording}
                          onAnalyzeWithAI={handleAnalyzeVoiceWithAI}
                          isAiAnalyzing={isAiAnalyzing}
                          disabled={isLoading}
                          initialTranscript={description}
                        />

                        {aiExtractedData && (
                          <VoiceReviewPanel
                            extractedData={aiExtractedData}
                            onApplyToReport={handleApplyVoiceReview}
                            onReturnToTranscript={handleCancelVoiceReview}
                            disabled={isLoading}
                          />
                        )}
                      </>
                    )}

                    <textarea
                      id="citizen-description"
                      className="form-textarea"
                      rows={4}
                      placeholder={
                        reportingMode === 'voice'
                          ? 'Review, verify or edit your voice transcript here before submitting...'
                          : 'Describe what is happening: water level, number of people trapped, elderly or children present...'
                      }
                      value={description}
                      onChange={(e) => setDescription(e.target.value)}
                      required
                    />

                    <div className="quick-tags-container">
                      <span className="quick-tags-label">Quick add:</span>
                      {currentQuickPhrases.map((phrase) => (
                        <button
                          key={phrase}
                          type="button"
                          className="quick-tag-chip"
                          onClick={() => appendQuickPhrase(phrase)}
                        >
                          + {phrase}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="form-group">
                    <label>Ground Photo (Optional {lowBandwidthMode ? '— Auto-compressed' : ''})</label>
                    <ImageUpload
                      selectedFile={imageFile}
                      onImageSelect={setImageFile}
                      onImageClear={() => setImageFile(null)}
                      disabled={isLoading}
                    />
                  </div>

                  <div className="form-action-buttons">
                    <button
                      type="submit"
                      className={`submit-emergency-btn ${!isFullyConnected ? 'btn-offline-mode' : ''}`}
                      disabled={isLoading || isVoiceRecording}
                    >
                      {isLoading
                        ? 'TRANSMITTING / SAVING…'
                        : isVoiceRecording
                        ? '🎙️ RECORDING IN PROGRESS…'
                        : isFullyConnected
                        ? 'TRANSMIT EMERGENCY REPORT'
                        : 'SAVE OFFLINE DRAFT (LOCAL QUEUE)'}
                    </button>

                    {isFullyConnected && (
                      <button
                        type="button"
                        className="save-offline-secondary-btn"
                        onClick={handleSaveOfflineDraft}
                        disabled={isLoading || isVoiceRecording}
                        title="Save report locally to device instead of immediate network transmission"
                      >
                        💾 Save as Offline Draft
                      </button>
                    )}
                  </div>
                </form>

                <div className="sos-upcoming-box">
                  <div className="sos-badge">OFFLINE CAPABLE PWA</div>
                  <h3>Install CrisisMind App</h3>
                  <p>
                    CrisisMind operates offline with low-bandwidth image compression and local IndexedDB queuing. Install to your home screen for rapid access during network blackouts.
                  </p>
                </div>
              </>
            ) : (
              <div className="submission-success-view">
                <div className="success-icon-badge" aria-hidden="true">
                  ✓
                </div>
                <h2>
                  {submissionResult.is_sos
                    ? 'Simulated SOS Beacon Registered'
                    : 'Report Transmitted to Command Center'}
                </h2>
                <p>
                  {submissionResult.is_sos
                    ? 'SIMULATION ONLY: Emergency panic beacon received in prototype triage radar. No real dispatch has occurred.'
                    : 'Your emergency has been registered in the active triage response queue.'}
                </p>

                <div className="tracking-code-card">
                  <span className="tracking-label">YOUR PRIVATE TRACKING ID</span>
                  <strong className="tracking-id-value">
                    {submissionResult.tracking_token || `CM-${submissionResult.id}`}
                  </strong>
                  <p className="tracking-hint">Save this ID to track rescue status privately.</p>
                </div>

                <div className="triage-status-preview">
                  <div className="triage-pill-header">
                    <span>DISASTER & TRIAGE:</span>
                    <span
                      className="disaster-tag-badge"
                      style={{
                        padding: '0.2rem 0.5rem',
                        background: 'rgba(255,255,255,0.08)',
                        borderRadius: '4px',
                        fontSize: '0.85rem',
                      }}
                    >
                      {submissionResult.disaster === 'Fire' && '🔥 '}
                      {submissionResult.disaster === 'Earthquake' && '🏚️ '}
                      {submissionResult.disaster === 'Cyclone' && '🌀 '}
                      {(!submissionResult.disaster || submissionResult.disaster === 'Flood') && '🌊 '}
                      {submissionResult.disaster || 'Flood'}
                    </span>
                    {submissionResult.is_sos && (
                      <span className="sos-pill-badge">🚨 SIMULATED SOS</span>
                    )}
                    <strong className={`status-pill ${String(submissionResult.severity || 'moderate').toLowerCase()}`}>
                      {submissionResult.severity || 'Moderate'} Priority
                    </strong>
                  </div>
                  <p className="triage-recommendation">
                    <strong>Recommended Action:</strong> {submissionResult.recommendation}
                  </p>
                </div>

                <div className="citizen-safety-steps">
                  <h4>Immediate Safety Recommendations:</h4>
                  <ul>
                    <li>Move to higher ground or upper floor if water is rising.</li>
                    <li>Avoid touching electrical outlets, fallen cables, or submerged wiring.</li>
                    <li>Keep your mobile device battery conserved for rescue coordinator contact.</li>
                    <li><strong>In immediate life danger, call 112 / 100 / 108 directly.</strong></li>
                  </ul>
                </div>

                <div style={{ display: 'flex', gap: '0.75rem', marginTop: '1rem', flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="btn-new-report"
                    onClick={() => {
                      setTrackingIdInput(submissionResult.tracking_token)
                      setTrackedReport(submissionResult)
                      setActiveTab('track')
                    }}
                  >
                    Track Status Live →
                  </button>
                  <button
                    type="button"
                    className="btn-new-report"
                    style={{ background: 'rgba(255,255,255,0.08)' }}
                    onClick={() => setSubmissionResult(null)}
                  >
                    Submit Another Report
                  </button>
                </div>
              </div>
            )}
          </section>
        )}

        {activeTab === 'queue' && (
          <section className="portal-card" aria-labelledby="queue-heading">
            <div className="card-header-clean">
              <span className="portal-tag">LOCAL OFFLINE QUEUE</span>
              <h1 id="queue-heading">Stored Incident Reports</h1>
              <p>
                Emergency reports created while offline remain securely stored on this device until synced.
              </p>
            </div>

            <div className="queue-warning-banner">
              <strong>⚠️ Critical Disclaimer:</strong> Reports in this offline queue have <strong>NOT</strong> reached emergency responders. If you or someone nearby is in immediate life danger, call <strong>112 / 100</strong> directly.
            </div>

            {syncFeedback && (
              <div className="alert-message info" role="status">
                {syncFeedback}
              </div>
            )}

            <div className="queue-controls-bar">
              <button
                type="button"
                className="sync-all-btn"
                onClick={handleSyncAllDrafts}
                disabled={isSyncingAll || !isFullyConnected || pendingDraftsCount === 0}
              >
                {isSyncingAll ? 'SYNCING DRAFTS…' : `Sync All Pending (${pendingDraftsCount})`}
              </button>

              <div className="queue-secondary-actions">
                <button
                  type="button"
                  className="queue-action-link"
                  onClick={async () => {
                    await clearSubmittedDrafts()
                    await refreshDrafts()
                  }}
                >
                  Clear Confirmed
                </button>
                <button
                  type="button"
                  className="queue-action-link danger"
                  onClick={handleClearAllDrafts}
                >
                  Privacy Purge
                </button>
              </div>
            </div>

            {drafts.length === 0 ? (
              <div className="empty-queue-state">
                <p>No offline incident reports stored on this device.</p>
                <button
                  type="button"
                  className="btn-new-report"
                  onClick={() => setActiveTab('report')}
                >
                  Create New Report
                </button>
              </div>
            ) : (
              <div className="drafts-list">
                {drafts.map((draft) => (
                  <article key={draft.id} className={`draft-card status-${draft.status}`}>
                    <div className="draft-card-header">
                      <div className="draft-meta">
                        <span className="draft-disaster-badge">{draft.disaster_type}</span>
                        {draft.is_sos && (
                          <span className="draft-sos-badge">🚨 DEMO SOS</span>
                        )}
                        <span className={`draft-status-pill ${draft.status}`}>
                          {draft.status.toUpperCase()}
                        </span>
                        {draft.tracking_token && (
                          <span className="draft-tracking-token">{draft.tracking_token}</span>
                        )}
                      </div>
                      <small className="draft-time">
                        {new Date(draft.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                      </small>
                    </div>

                    <h3 className="draft-location">{draft.location}</h3>
                    <p className="draft-description">{draft.description}</p>

                    {draft.image_data && (
                      <div className="draft-image-preview">
                        <img src={draft.image_data} alt="Report attachment" />
                        <span className="draft-image-label">Photo Attached</span>
                      </div>
                    )}

                    {draft.last_error && (
                      <p className="draft-error-text">Last error: {draft.last_error}</p>
                    )}

                    <div className="draft-actions">
                      {draft.status === 'confirmed' || draft.status === QUEUE_STATUS.SYNCED ? (
                        <button
                          type="button"
                          className="draft-action-btn track"
                          onClick={() => {
                            setTrackingIdInput(draft.tracking_token)
                            setActiveTab('track')
                          }}
                        >
                          Track Incident Live →
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="draft-action-btn submit"
                          onClick={() => handleSyncSingleDraft(draft)}
                          disabled={!isFullyConnected}
                          title={!isFullyConnected ? 'Connect to internet to transmit' : 'Transmit now'}
                        >
                          Transmit Now
                        </button>
                      )}

                      <button
                        type="button"
                        className="draft-action-btn delete"
                        onClick={() => handleDeleteDraft(draft.id)}
                      >
                        Delete
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        )}

        {activeTab === 'track' && (
          <section className="portal-card" aria-labelledby="track-heading">
            <div className="card-header-clean">
              <span className="portal-tag">STATUS INQUIRY</span>
              <h1 id="track-heading">Track Emergency Status</h1>
              <p>Enter your private tracking ID or use Voice Lookup to check live response updates.</p>
            </div>

            {trackingError && (
              <div className="alert-message error" role="alert">
                {trackingError}
              </div>
            )}

            {/* Phase 3A: Voice Status Lookup Section */}
            <div className="voice-tracking-box" role="region" aria-label="Voice Tracking Assistant">
              <div className="voice-tracking-header">
                <div className="voice-tracking-title">
                  <span aria-hidden="true">🎙️</span>
                  <span>Voice Status Lookup</span>
                </div>
                <div className="voice-tracking-langs" role="radiogroup" aria-label="Voice Tracking Language">
                  <button
                    type="button"
                    className={`tracking-lang-btn ${trackingLang === 'mr-IN' ? 'active' : ''}`}
                    onClick={() => {
                      setTrackingLang('mr-IN')
                      if (trackedReport) {
                        setSpokenStatusText(formatStatusForSpeech(trackedReport, 'mr-IN'))
                      }
                    }}
                  >
                    मराठी (mr)
                  </button>
                  <button
                    type="button"
                    className={`tracking-lang-btn ${trackingLang === 'hi-IN' ? 'active' : ''}`}
                    onClick={() => {
                      setTrackingLang('hi-IN')
                      if (trackedReport) {
                        setSpokenStatusText(formatStatusForSpeech(trackedReport, 'hi-IN'))
                      }
                    }}
                  >
                    हिन्दी (hi)
                  </button>
                  <button
                    type="button"
                    className={`tracking-lang-btn ${trackingLang === 'en-IN' ? 'active' : ''}`}
                    onClick={() => {
                      setTrackingLang('en-IN')
                      if (trackedReport) {
                        setSpokenStatusText(formatStatusForSpeech(trackedReport, 'en-IN'))
                      }
                    }}
                  >
                    English (en)
                  </button>
                </div>
              </div>

              <div className="voice-tracking-controls">
                <button
                  type="button"
                  className={`btn-voice-track-mic ${isVoiceTrackingListening ? 'is-listening' : ''}`}
                  onClick={isVoiceTrackingListening ? () => setIsVoiceTrackingListening(false) : handleStartVoiceTracking}
                  disabled={isTrackingLoading}
                >
                  <span aria-hidden="true">{isVoiceTrackingListening ? '⏹️' : '🎙️'}</span>
                  <span>{isVoiceTrackingListening ? 'Listening… (Speak Code)' : 'Speak Tracking ID'}</span>
                </button>
                <span className="voice-track-hint">
                  {isVoiceTrackingListening
                    ? (voiceTrackInterim ? `Recognizing: "${voiceTrackInterim}"` : 'Listening... Speak your tracking ID clearly (e.g. "CM-7A2F...")')
                    : 'Speak your code in Marathi, Hindi, or English, or enter manually below.'}
                </span>
              </div>

              {/* Candidate Token Confirmation Banner */}
              {candidateToken && (
                <div className="token-confirmation-box" role="dialog" aria-label="Confirm Tracking Code">
                  <div className="token-confirmation-header">
                    <span className="token-candidate-label">Recognized Tracking Token:</span>
                    <span className="token-candidate-badge">{candidateToken}</span>
                  </div>
                  <div className="token-confirmation-actions">
                    <button
                      type="button"
                      className="btn-confirm-token"
                      onClick={handleConfirmCandidateToken}
                      disabled={isTrackingLoading}
                    >
                      ✓ Confirm & Check Status
                    </button>
                    <button
                      type="button"
                      className="btn-cancel-token"
                      onClick={handleCancelCandidateToken}
                    >
                      ✕ Cancel / Retry
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* Manual Token Entry Fallback */}
            <form onSubmit={handleTrackSubmit} className="citizen-form">
              <div className="form-group">
                <label htmlFor="tracking-id-input">Tracking Code (Manual Entry Fallback)</label>
                <input
                  id="tracking-id-input"
                  type="text"
                  className="form-input"
                  placeholder="e.g. CM-7A2F4B8C1E0D"
                  value={trackingIdInput}
                  onChange={(e) => setTrackingIdInput(e.target.value.toUpperCase())}
                  required
                />
              </div>

              <button
                type="submit"
                className="submit-emergency-btn"
                disabled={isTrackingLoading}
              >
                {isTrackingLoading ? 'FETCHING STATUS…' : 'CHECK STATUS'}
              </button>
            </form>

            {trackedReport && (
              <div className="tracked-result-card">
                <div className="tracked-header">
                  <div>
                    <span className="tracked-token-pill">{trackedReport.tracking_token}</span>
                    <h3>{trackedReport.location}</h3>
                    <small
                      style={{
                        color: '#38bdf8',
                        fontSize: '0.75rem',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.3rem',
                      }}
                    >
                      <span
                        style={{
                          display: 'inline-block',
                          width: '6px',
                          height: '6px',
                          borderRadius: '50%',
                          backgroundColor: '#22c55e',
                        }}
                      />
                      Auto-refreshing status {lowBandwidthMode && '(low-bandwidth cadence)'}
                    </small>
                  </div>
                  <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                    {trackedReport.is_sos && (
                      <span className="sos-pill-badge">🚨 SOS</span>
                    )}
                    <span className={`status-badge-live ${String(trackedReport.status || 'reported').toLowerCase()}`}>
                      {String(trackedReport.status || 'reported').toUpperCase()}
                    </span>
                  </div>
                </div>

                <div className="tracked-details-grid">
                  <div>
                    <small>Disaster Type</small>
                    <strong>{trackedReport.disaster || 'Flood'}</strong>
                  </div>
                  <div>
                    <small>Priority Tier</small>
                    <strong className={`severity-text ${String(trackedReport.severity || '').toLowerCase()}`}>
                      {trackedReport.severity || 'Moderate'}
                    </strong>
                  </div>
                  <div>
                    <small>Crisis Score</small>
                    <strong>{trackedReport.crisis_score ?? '—'}/100</strong>
                  </div>
                </div>

                <div className="tracked-actions">
                  <small>Operational Guidance</small>
                  <p>{trackedReport.recommendation || 'Report logged. Awaiting field triage confirmation.'}</p>
                </div>

                {/* Phase 3A: TTS Spoken Status Audio Controls & Full Visible Text */}
                <div className="tts-playback-box" role="region" aria-label="Spoken Status Audio Readout">
                  <div className="tts-playback-header">
                    <div className="tts-playback-title">
                      <span aria-hidden="true">🔊</span>
                      <span>Audio Response (Text-to-Speech)</span>
                    </div>

                    <div className="tts-playback-controls">
                      {!isSpeakingStatus ? (
                        <button
                          type="button"
                          className="btn-speak-status"
                          onClick={handleSpeakStatus}
                        >
                          <span>🔊 Read Status Aloud</span>
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="btn-stop-speech"
                          onClick={handleStopSpeech}
                        >
                          <span>⏹️ Stop Speaking</span>
                        </button>
                      )}
                    </div>
                  </div>

                  {spokenStatusText && (
                    <blockquote className="tts-spoken-text">
                      "{spokenStatusText}"
                    </blockquote>
                  )}
                </div>
              </div>
            )}
          </section>
        )}
      </main>

      {/* Demo GPS SOS Confirmation & Manual Fallback Modal */}
      {isSosModalOpen && (
        <div className="sos-modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="sos-modal-title">
          <div className="sos-modal-card">
            <div className="sos-modal-header">
              <span className="sos-modal-alert-icon" aria-hidden="true">🚨</span>
              <div>
                <span className="sos-modal-tag">PROTOTYPE EXERCISE ONLY</span>
                <h2 id="sos-modal-title">Simulated Emergency SOS Beacon</h2>
              </div>
            </div>

            <div className="sos-modal-warning">
              <strong>CRITICAL DISCLAIMER:</strong> This is a prototype decision-support demo. Pressing confirm will <strong>NOT</strong> dispatch real police, fire, or ambulance services. If you or someone is in immediate life-threatening danger, call <strong>112 / 100 / 108</strong> now.
            </div>

            <div className="sos-modal-body">
              <div className="form-group">
                <label htmlFor="sos-disaster-select">Disaster Scenario</label>
                <select
                  id="sos-disaster-select"
                  className="form-input"
                  value={sosDisaster}
                  onChange={(e) => setSosDisaster(e.target.value)}
                >
                  <option value="Flood">🌊 Flood (Rising Water / Trapped)</option>
                  <option value="Fire">🔥 Fire (Smoke / Structural)</option>
                  <option value="Earthquake">🏚️ Earthquake (Tremor / Rubble)</option>
                  <option value="Cyclone">🌀 Cyclone (Gale / Storm Surge)</option>
                </select>
              </div>

              <div className="form-group">
                <div className="label-with-action">
                  <label htmlFor="sos-location-input">Beacon Location / Coordinates</label>
                  <button
                    type="button"
                    className="gps-btn"
                    onClick={acquireSosGps}
                    disabled={isAcquiringSosGps}
                  >
                    {isAcquiringSosGps ? 'Locating GPS…' : '📍 Refresh GPS'}
                  </button>
                </div>

                {sosCoords && (
                  <div className="sos-gps-badge">
                    <span>GPS Acquired: {sosCoords.latitude.toFixed(5)}, {sosCoords.longitude.toFixed(5)}</span>
                    <small>(Accuracy: ±{sosCoords.accuracy ? Math.round(sosCoords.accuracy) : 10}m)</small>
                  </div>
                )}

                <input
                  id="sos-location-input"
                  type="text"
                  className="form-input"
                  placeholder="Street address or nearby landmark"
                  value={sosLocation}
                  onChange={(e) => setSosLocation(e.target.value)}
                  required
                />
              </div>

              <div className="form-group">
                <label htmlFor="sos-notes-input">Emergency Condition (Optional)</label>
                <input
                  id="sos-notes-input"
                  type="text"
                  className="form-input"
                  placeholder="e.g. 4 people trapped on roof, water waist high"
                  value={sosDescription}
                  onChange={(e) => setSosDescription(e.target.value)}
                />
              </div>

              {sosError && (
                <div className="alert-message error" role="alert">
                  {sosError}
                </div>
              )}
            </div>

            <div className="sos-modal-footer">
              <button
                type="button"
                className="btn-cancel-sos"
                onClick={() => setIsSosModalOpen(false)}
                disabled={isTransmittingSos}
              >
                Cancel
              </button>

              {isFullyConnected ? (
                <button
                  type="button"
                  className="btn-confirm-sos"
                  onClick={handleConfirmSosTransmission}
                  disabled={isTransmittingSos}
                >
                  {isTransmittingSos ? 'TRANSMITTING BEACON…' : 'TRANSMIT DEMO SOS'}
                </button>
              ) : (
                <button
                  type="button"
                  className="btn-confirm-sos offline"
                  onClick={handleSaveOfflineSosDraft}
                  disabled={isTransmittingSos}
                >
                  SAVE AS OFFLINE SOS DRAFT
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
