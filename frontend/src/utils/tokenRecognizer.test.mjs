import assert from 'node:assert/strict'
import {
  extractTrackingTokenFromSpeech,
  isValidTrackingToken,
  formatStatusForSpeech,
} from './tokenRecognizer.js'

console.log('Testing Token Recognition & Status Speech Formatting...')

// 1. extractTrackingTokenFromSpeech tests
{
  const enDirect = extractTrackingTokenFromSpeech('Please check my report CM-7A2F4B8C1E0D3A9F right away')
  assert.equal(enDirect, 'CM-7A2F4B8C1E0D3A9F')

  const enSpokenDash = extractTrackingTokenFromSpeech('My token is C M dash 7A2F4B8C')
  assert.equal(enSpokenDash, 'CM-7A2F4B8C')

  const mrSpoken = extractTrackingTokenFromSpeech('माझा अहवाल तपासा सीएम डॅश 7A2F4B8C1E0D')
  assert.equal(mrSpoken, 'CM-7A2F4B8C1E0D')

  const hiSpoken = extractTrackingTokenFromSpeech('स्टेटस बताओ सी एम 7A2F4B8C1E0D')
  assert.equal(hiSpoken, 'CM-7A2F4B8C1E0D')

  const noToken = extractTrackingTokenFromSpeech('Hello I want to report a flood near bridge')
  assert.equal(noToken, null)

  const emptyText = extractTrackingTokenFromSpeech('')
  assert.equal(emptyText, null)
}
console.log('  [PASS] extractTrackingTokenFromSpeech')

// 2. isValidTrackingToken tests
{
  assert.equal(isValidTrackingToken('CM-7A2F4B8C1E0D3A9F'), true)
  assert.equal(isValidTrackingToken('CM-ABCD'), true)
  assert.equal(isValidTrackingToken('cm-1234abcd'), true)
  assert.equal(isValidTrackingToken('INVALID_TOKEN'), false)
  assert.equal(isValidTrackingToken('CM-'), false)
  assert.equal(isValidTrackingToken(''), false)
  assert.equal(isValidTrackingToken(null), false)
}
console.log('  [PASS] isValidTrackingToken')

// 3. formatStatusForSpeech tests
{
  const mockReport = {
    tracking_token: 'CM-SECRET999',
    disaster: 'Flood',
    location: 'Warje, Pune',
    status: 'responding',
    severity: 'High',
  }

  // English
  const enSpeech = formatStatusForSpeech(mockReport, 'en-IN')
  assert.match(enSpeech, /Flood/)
  assert.match(enSpeech, /Warje, Pune/)
  assert.match(enSpeech, /High/)
  assert.match(enSpeech, /active emergency response/)
  // Verify token is NEVER read aloud
  assert.ok(!enSpeech.includes('CM-SECRET999'), 'Privacy violation: tracking token must never be spoken')

  // Marathi
  const mrSpeech = formatStatusForSpeech(mockReport, 'mr-IN')
  assert.match(mrSpeech, /Warje, Pune/)
  assert.match(mrSpeech, /Flood/)
  assert.match(mrSpeech, /मदत पथके कार्यरत/)
  assert.ok(!mrSpeech.includes('CM-SECRET999'), 'Privacy violation: tracking token must never be spoken')

  // Hindi
  const hiSpeech = formatStatusForSpeech(mockReport, 'hi-IN')
  assert.match(hiSpeech, /Warje, Pune/)
  assert.match(hiSpeech, /Flood/)
  assert.match(hiSpeech, /राहत कार्य/)
  assert.ok(!hiSpeech.includes('CM-SECRET999'), 'Privacy violation: tracking token must never be spoken')

  // Status unconfirmed dispatch guard
  const reportedOnly = {
    tracking_token: 'CM-111',
    disaster: 'Fire',
    location: 'Connaught Place',
    status: 'reported',
    severity: 'Moderate',
  }
  const speechReported = formatStatusForSpeech(reportedOnly, 'en-IN')
  assert.ok(!speechReported.includes('actively responding to this incident'))
  assert.match(speechReported, /awaiting field triage/)
}
console.log('  [PASS] formatStatusForSpeech')

console.log('ALL TOKEN RECOGNITION & TTS SPEECH TESTS PASSED!')

