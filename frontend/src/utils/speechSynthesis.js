/**
 * Speech Synthesis (Text-to-Speech) utility for CrisisMind 3.0.
 *
 * Provides multilingual spoken audio playback for citizen report status,
 * triage updates, and administrative intelligence in Marathi (mr-IN),
 * Hindi (hi-IN), and Indian English (en-IN).
 *
 * Robust Capabilities:
 * - Dynamic asynchronous voice loading via 'voiceschanged'.
 * - Accurate language & script matching (prefers mr-IN, script-compatible fallback, or browser default).
 * - Avoids forcing incompatible English voices onto Devanagari Marathi text.
 * - Chrome asynchronous cancel-speak race condition prevention.
 * - Module-level utterance persistence preventing V8 premature garbage collection.
 * - Informative error propagation for UI feedback.
 */

export function isSpeechSynthesisSupported() {
  return typeof window !== 'undefined' && 'speechSynthesis' in window && 'SpeechSynthesisUtterance' in window
}

let cachedVoices = []
let activeUtterance = null

export function getAvailableVoices() {
  if (!isSpeechSynthesisSupported()) return []
  try {
    const live = window.speechSynthesis.getVoices()
    if (live && live.length > 0) {
      cachedVoices = live
    }
  } catch {
    // Ignore browser voice query errors
  }
  return cachedVoices.length ? cachedVoices : []
}

// Subscribe to asynchronous voice list updates from browser
if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
  try {
    cachedVoices = window.speechSynthesis.getVoices() || []
    window.speechSynthesis.addEventListener('voiceschanged', () => {
      try {
        cachedVoices = window.speechSynthesis.getVoices() || []
      } catch {
        // Ignore voice list errors
      }
    })
  } catch {
    // Ignore event listener error
  }
}

/**
 * Find the most suitable voice for the requested locale code.
 *
 * Resolution order:
 * 1. Exact match for target locale (e.g. 'mr-IN', 'hi-IN', 'en-IN')
 * 2. Prefix match for language (e.g. 'mr', 'hi', 'en')
 * 3. Devanagari script-compatible voice for Marathi ('hi-IN' / 'hi')
 * 4. Browser default voice ONLY if it shares the language family, otherwise null
 *
 * @param {string} langCode e.g. 'mr-IN', 'hi-IN', 'en-IN'
 * @returns {SpeechSynthesisVoice|null}
 */
export function getBestVoiceForLocale(langCode = 'en-IN') {
  const voices = getAvailableVoices()
  if (!voices || voices.length === 0) return null

  const targetLang = (langCode || 'en-IN').toLowerCase().replace('_', '-')
  const langPrefix = targetLang.split('-')[0] // 'mr', 'hi', 'en'

  // 1. Exact match (e.g. 'mr-in')
  const exact = voices.find((v) => (v.lang || '').toLowerCase().replace('_', '-') === targetLang)
  if (exact) return exact

  // 2. Language prefix match (e.g. 'mr' or 'hi')
  const prefixMatch = voices.find((v) => (v.lang || '').toLowerCase().replace('_', '-').startsWith(langPrefix))
  if (prefixMatch) return prefixMatch

  // 3. For Marathi (mr), if no dedicated mr voice exists in OS, check for Hindi (hi)
  // Both Marathi and Hindi use the Devanagari script and phoneme system
  if (langPrefix === 'mr') {
    const devanagariVoice = voices.find((v) => (v.lang || '').toLowerCase().startsWith('hi'))
    if (devanagariVoice) return devanagariVoice
  }

  // 4. Default system voice only if it matches target language or if target is English
  const defaultVoice = voices.find((v) => v.default)
  if (defaultVoice) {
    const defLang = (defaultVoice.lang || '').toLowerCase()
    if (defLang.startsWith(langPrefix) || (langPrefix === 'en' && defLang.startsWith('en'))) {
      return defaultVoice
    }
  }

  // Return null when no language-compatible voice is present.
  // Leaving utterance.voice null allows the browser/OS to attempt native synthesis
  // based on utterance.lang without forcing an incompatible acoustic model.
  return null
}

/**
 * Returns whether an installed voice or compatible script voice exists for the locale.
 */
export function hasCompatibleVoice(langCode = 'en-IN') {
  return getBestVoiceForLocale(langCode) !== null
}

/**
 * Cancel any ongoing speech synthesis playback.
 */
export function stopSpeaking() {
  if (!isSpeechSynthesisSupported()) return
  if (activeUtterance) {
    activeUtterance.onend = null
    activeUtterance.onerror = null
    activeUtterance = null
  }
  try {
    window.speechSynthesis.cancel()
  } catch {
    // Ignore browser audio cancel errors
  }
}

/**
 * Returns current active utterance reference if speaking.
 */
export function getActiveUtterance() {
  return activeUtterance
}

/**
 * Speak text in the specified language locale.
 *
 * @param {string} text Plain text content to speak
 * @param {Object} options Configuration options
 * @param {string} [options.lang='en-IN'] Language code ('mr-IN', 'hi-IN', 'en-IN')
 * @param {number} [options.rate=0.95] Speech rate (0.8 to 1.2)
 * @param {number} [options.pitch=1.0] Speech pitch (0.8 to 1.2)
 * @param {Function} [options.onStart] Callback when speech begins
 * @param {Function} [options.onEnd] Callback when speech completes
 * @param {Function} [options.onError] Callback when speech fails
 * @returns {boolean} True if speech was queued, False if unsupported or empty
 */
export function speakText(text, options = {}) {
  if (!isSpeechSynthesisSupported()) {
    if (options.onError) {
      options.onError(new Error('SpeechSynthesis not supported in this browser.'))
    }
    return false
  }

  const cleanText = (text || '').trim()
  if (!cleanText) return false

  try {
    const utterance = new SpeechSynthesisUtterance(cleanText)
    const lang = options.lang || 'en-IN'
    utterance.lang = lang
    utterance.rate = options.rate !== undefined ? options.rate : 0.95
    utterance.pitch = options.pitch !== undefined ? options.pitch : 1.0

    // Assign best matching voice if compatible voice exists
    const bestVoice = getBestVoiceForLocale(lang)
    if (bestVoice) {
      utterance.voice = bestVoice
    }

    // Retain module reference to prevent V8 garbage collection mid-speech
    activeUtterance = utterance

    utterance.onstart = (e) => {
      if (options.onStart) options.onStart(e)
    }

    utterance.onend = (e) => {
      activeUtterance = null
      if (options.onEnd) options.onEnd(e)
    }

    utterance.onerror = (e) => {
      activeUtterance = null
      // Ignore user-initiated cancellation
      if (e.error !== 'canceled') {
        if (options.onError) {
          options.onError(e)
        }
      }
    }

    // Chrome audio pipeline race condition fix:
    // If audio is currently playing or pending, cancel first and queue after short micro-tick.
    if (window.speechSynthesis.speaking || window.speechSynthesis.pending) {
      try {
        window.speechSynthesis.cancel()
      } catch {
        // ignore
      }
      setTimeout(() => {
        try {
          window.speechSynthesis.speak(utterance)
        } catch (innerErr) {
          activeUtterance = null
          if (options.onError) options.onError(innerErr)
        }
      }, 50)
    } else {
      window.speechSynthesis.speak(utterance)
    }

    return true
  } catch (err) {
    activeUtterance = null
    if (options.onError) options.onError(err)
    return false
  }
}

/**
 * Returns whether speech synthesis is actively speaking.
 */
export function isCurrentlySpeaking() {
  return isSpeechSynthesisSupported() && window.speechSynthesis.speaking
}
