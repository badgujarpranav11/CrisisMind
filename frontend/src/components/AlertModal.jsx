import { useEffect } from 'react'
import './AlertModal.css'

function playCriticalTone() {
  try {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext
    if (!AudioContextClass) return
    const context = new AudioContextClass()
    const oscillator = context.createOscillator()
    const gain = context.createGain()
    oscillator.type = 'square'
    oscillator.frequency.setValueAtTime(880, context.currentTime)
    gain.gain.setValueAtTime(0.04, context.currentTime)
    oscillator.connect(gain)
    gain.connect(context.destination)
    oscillator.start()
    oscillator.stop(context.currentTime + 0.32)
    oscillator.addEventListener('ended', () => context.close())
  } catch {
    // Browser audio policies may block sound; the visual alert remains available.
  }
}

function AlertModal({ alert, onDismiss }) {
  useEffect(() => {
    if (alert?.severity === 'CRITICAL') playCriticalTone()
  }, [alert])

  if (!alert) return null

  return (
    <div className="alert-modal-backdrop" role="presentation">
      <section className="alert-modal" role="alertdialog" aria-modal="true" aria-labelledby="alert-modal-title">
        <span className="alert-modal-icon" aria-hidden="true">{alert.icon || '⚠'}</span>
        <p>EMERGENCY MODE</p>
        <h2 id="alert-modal-title">{alert.severity} ALERT</h2>
        <strong>{alert.location || 'Emergency incident'}</strong>
        <p className="alert-modal-message">{alert.message}</p>
        <div><span>CRISIS SCORE <b>{alert.crisis_score}/100</b></span><span>PRIORITY <b>P{alert.priority}</b></span></div>
        <button type="button" onClick={() => onDismiss?.(alert.alert_id)}>ACKNOWLEDGE ALERT</button>
      </section>
    </div>
  )
}

export default AlertModal
