import { useRef, useState } from 'react'

/**
 * Records the call locally:
 *  - getDisplayMedia → user picks the Meet tab WITH "share tab audio" → Amma's voice
 *  - getUserMedia    → this machine's microphone → your voice
 * Both are mixed into one stream via WebAudio and captured with MediaRecorder.
 * Nothing is uploaded until you press Stop.
 */
export default function CallRecorder({ onRecordingReady, disabled }) {
  const [recording, setRecording] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [error, setError] = useState(null)
  const chunks = useRef([])
  const recorder = useRef(null)
  const streams = useRef([])
  const timer = useRef(null)

  const start = async () => {
    setError(null)
    try {
      const display = await navigator.mediaDevices.getDisplayMedia({
        video: true,   // required by the API; we discard the video track
        audio: true,   // ← "Share tab audio" must be ticked in the picker
      })
      if (display.getAudioTracks().length === 0) {
        display.getTracks().forEach((t) => t.stop())
        throw new Error(
          'No tab audio captured. In the share dialog, choose the Meet TAB ' +
          '(not window/screen) and tick "Also share tab audio".'
        )
      }
      const mic = await navigator.mediaDevices.getUserMedia({ audio: true })
      streams.current = [display, mic]

      const ctx = new AudioContext()
      const dest = ctx.createMediaStreamDestination()
      ctx.createMediaStreamSource(display).connect(dest)
      ctx.createMediaStreamSource(mic).connect(dest)

      chunks.current = []
      const rec = new MediaRecorder(dest.stream, { mimeType: 'audio/webm;codecs=opus' })
      rec.ondataavailable = (e) => { if (e.data.size > 0) chunks.current.push(e.data) }
      rec.onstop = () => {
        streams.current.forEach((s) => s.getTracks().forEach((t) => t.stop()))
        clearInterval(timer.current)
        setRecording(false)
        onRecordingReady(new Blob(chunks.current, { type: 'audio/webm' }))
      }
      // stopping the tab-share from Chrome's own bar also ends the recording
      display.getVideoTracks()[0].addEventListener('ended', () => {
        if (rec.state === 'recording') rec.stop()
      })

      rec.start(1000)
      recorder.current = rec
      setElapsed(0)
      timer.current = setInterval(() => setElapsed((s) => s + 1), 1000)
      setRecording(true)
    } catch (err) {
      setError(err.message)
    }
  }

  const stop = () => recorder.current?.state === 'recording' && recorder.current.stop()

  const mm = String(Math.floor(elapsed / 60)).padStart(2, '0')
  const ss = String(elapsed % 60).padStart(2, '0')

  return (
    <div>
      {!recording ? (
        <button className="btn primary" onClick={start} disabled={disabled}>
          ● Start recording this call
        </button>
      ) : (
        <button className="btn danger" onClick={stop}>
          <span className="rec-dot" /> Stop &amp; summarise — {mm}:{ss}
        </button>
      )}
      {error && <div className="error-banner">{error}</div>}
      {!recording && (
        <p className="hint">
          When the share dialog opens, pick the <b>Google Meet tab</b> and tick
          <b> "Also share tab audio"</b> — that captures Amma's side; your
          microphone captures yours. Recording stays on this machine.
        </p>
      )}
    </div>
  )
}
