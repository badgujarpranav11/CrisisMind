/**
 * Token Recognition and Status Speech Formatting Utility for CrisisMind 3.0.
 *
 * Provides:
 * - Robust regex and phonetic extraction of tracking tokens from multilingual speech.
 * - Format validation for CrisisMind tracking tokens (CM-XXXXXXXX...).
 * - Localized, privacy-hardened spoken responses for Marathi, Hindi, and English.
 */

/**
 * Normalizes speech transcript and attempts to extract a valid CrisisMind tracking token.
 *
 * @param {string} rawText Raw transcribed speech
 * @returns {string|null} Extracted token in uppercase (e.g. 'CM-7A2F4B8C1E0D3A9F') or null
 */
export function extractTrackingTokenFromSpeech(rawText) {
  if (!rawText || typeof rawText !== 'string') return null

  let cleaned = rawText.trim()

  // 1. Direct match if standard token already in text
  const directMatch = cleaned.match(/\bCM-([A-Fa-f0-9]{4,32})\b/)
  if (directMatch) {
    return directMatch[0].toUpperCase()
  }

  // 2. Normalize common spoken phonetic separators & Devanagari acronyms
  cleaned = cleaned
    .replace(/(?:dash|hyphen|minus|डॅश|डैश|माइनस)/gi, '-')
    .replace(/(?:सी\s*एम|सी\.एम\.|सीएम|see\s*em|c\s+m)(?=[^a-z0-9]|$)/gi, 'CM')

  // Direct check after prefix normalization (e.g. "सीएम-7A2F4B8C" or "CM 7A2F4B8C")
  const normMatch = cleaned.match(/\bCM\s*[-_]?\s*([A-Fa-f0-9]{4,32})\b/i)
  if (normMatch) {
    return `CM-${normMatch[1].toUpperCase()}`
  }

  // 3. Spaced out characters: "C M - 7 A 2 F 4 B 8 C"
  const spacedMatch = cleaned.match(/\bC\s*M\s*[-_]?\s*([A-Fa-f0-9](?:\s+[A-Fa-f0-9]){3,31})\b/i)
  if (spacedMatch) {
    const compactHex = spacedMatch[1].replace(/\s+/g, '').toUpperCase()
    return `CM-${compactHex}`
  }

  // 4. Fallback: match standalone hex token without CM prefix
  const rawHexMatch = cleaned.match(/\b([A-Fa-f0-9]{12,32})\b/)
  if (rawHexMatch) {
    return `CM-${rawHexMatch[1].toUpperCase()}`
  }

  return null
}

/**
 * Validates whether a token string adheres to the CrisisMind tracking token format.
 *
 * @param {string} token
 * @returns {boolean}
 */
export function isValidTrackingToken(token) {
  if (!token || typeof token !== 'string') return false
  return /^CM-[A-F0-9]{4,32}$/i.test(token.trim())
}

/**
 * Formats a localized, privacy-compliant spoken status readout from a tracked report.
 *
 * Strict Privacy Rules:
 * - NEVER reads the tracking token aloud.
 * - Only speaks verified fields: disaster, location, status, severity.
 * - Never invents rescue arrival times or claims dispatch unless status is 'responding'.
 * - No PII or internal notes.
 *
 * @param {Object} report Tracked report data object from API
 * @param {string} [lang='en-IN'] Language code ('mr-IN', 'hi-IN', 'en-IN')
 * @returns {string} Formatted plain text to speak
 */
export function formatStatusForSpeech(report, lang = 'en-IN') {
  if (!report) return ''

  const disaster = report.disaster || 'Emergency'
  const location = report.location || 'Reported Location'
  const status = String(report.status || 'reported').toLowerCase()
  const severity = report.severity || ''

  if (lang.startsWith('mr')) {
    const statusMap = {
      reported: 'नोंदणीकृत असून प्राथमिक तपासणीच्या प्रतीक्षेत',
      responding: 'मदत पथके कार्यरत',
      resolved: 'सोडवलेला',
      verified: 'पडताळणी पूर्ण',
      false_alarm: 'खोटा इशारा',
    }
    const statusText = statusMap[status] || status
    let text = `आपला ${location} येथील ${disaster} अहवाल सध्या '${statusText}' स्थितीत आहे.`
    if (severity) {
      text += ` आपत्तीची नोंदवलेली तीव्रता ${severity} आहे.`
    }
    if (status === 'responding') {
      text += ` प्रतिसाद पथके या घटनेवर प्रत्यक्ष कार्यरत आहेत.`
    }
    return text
  }

  if (lang.startsWith('hi')) {
    const statusMap = {
      reported: 'दर्ज किया गया है और प्राथमिक जांच की प्रतीक्षा में',
      responding: 'राहत कार्य सक्रिय रूप से जारी',
      resolved: 'समाधान हो चुका',
      verified: 'सत्यापित',
      false_alarm: 'गलत सूचना',
    }
    const statusText = statusMap[status] || status
    let text = `आपका ${location} का ${disaster} रिपोर्ट वर्तमान में '${statusText}' स्थिति में है।`
    if (severity) {
      text += ` रिपोर्ट की गई गंभीरता ${severity} है।`
    }
    if (status === 'responding') {
      text += ` आपातकालीन टीमें इस घटना पर सक्रिय रूप से कार्य कर रही हैं।`
    }
    return text
  }

  // English default
  const statusMap = {
    reported: 'reported and awaiting field triage',
    responding: 'under active emergency response',
    resolved: 'resolved',
    verified: 'verified by coordinators',
    false_alarm: 'marked as a false alarm',
  }
  const statusText = statusMap[status] || status
  let text = `Your ${disaster} report for ${location} is currently ${statusText}.`
  if (severity) {
    text += ` Assessed severity level is ${severity}.`
  }
  if (status === 'responding') {
    text += ` Response teams are actively responding to this incident.`
  }
  return text
}
