import { useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import CallRecorder from '../components/CallRecorder'

const STEP_LABEL = {
  recorded: 'Recording uploaded — starting transcription…',
  transcribing: 'Transcribing Telugu locally (Whisper)…',
  summarizing: 'Writing the English summary (Claude)…',
}

export default function HomePage({ contacts }) {
  const [invitee, setInvitee] = useState('')
  const [title, setTitle] = useState('Call with Amma')
  const [call, setCall] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const poll = useRef(null)

  useEffect(() => {
    if (contacts.length && !invitee) {
      const amma = contacts.find((c) => /amma|mother|mom/i.test(c.label)) || contacts[0]
      setInvitee(amma.email)
      if (amma.label) setTitle(`Call with ${amma.label}`)
    }
  }, [contacts])          // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => () => clearInterval(poll.current), [])

  const startCall = async () => {
    setBusy(true); setError(null)
    try {
      const c = await api.createCall(invitee, title)
      setCall(c)
      window.open(c.meet_link, '_blank', 'noopener')
    } catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }

  const onRecordingReady = async (blob) => {
    setBusy(true); setError(null)
    try {
      const updated = await api.uploadRecording(call.id, blob)
      setCall(updated)
      poll.current = setInterval(async () => {
        const fresh = await api.getCall(call.id)
        setCall(fresh)
        if (fresh.status === 'done' || fresh.status === 'failed') {
          clearInterval(poll.current)
        }
      }, 3000)
    } catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }

  const reset = () => { clearInterval(poll.current); setCall(null) }

  return (
    <>
      {!call && (
        <div className="card">
          <h2>Start a call</h2>
          <p className="sub">Creates a Google Meet link and emails the invitation.</p>
          <label htmlFor="invitee">Who are you calling?</label>
          <input id="invitee" type="email" value={invitee}
                 onChange={(e) => setInvitee(e.target.value)}
                 placeholder="amma@gmail.com" list="contact-list" />
          <datalist id="contact-list">
            {contacts.map((c) => <option key={c.email} value={c.email}>{c.label}</option>)}
          </datalist>
          <label htmlFor="title">Call title (appears on the PDF)</label>
          <input id="title" type="text" value={title} onChange={(e) => setTitle(e.target.value)} />
          <button className="btn primary" onClick={startCall} disabled={busy || !invitee}>
            Create Meet link &amp; open call
          </button>
        </div>
      )}

      {call && call.status === 'created' && (
        <div className="card">
          <h2>Call in progress</h2>
          <p className="sub">
            Meet link: <a href={call.meet_link} target="_blank" rel="noopener noreferrer">{call.meet_link}</a>
          </p>
          <div className="consent">
            Before recording, tell the other person the call is being recorded —
            it's both courteous and the right thing to do.
          </div>
          <CallRecorder onRecordingReady={onRecordingReady} disabled={busy} />
        </div>
      )}

      {call && ['recorded', 'transcribing', 'summarizing'].includes(call.status) && (
        <div className="card">
          <h2>Working on it…</h2>
          <p className="sub">{STEP_LABEL[call.status]}</p>
          <div className="spinner" aria-label="Processing" />
          <p className="hint">Transcription runs on this machine — a long call can take a few minutes on CPU.</p>
        </div>
      )}

      {call && call.status === 'done' && (
        <div className="card">
          <h2>Summary ready 🎉</h2>
          <p className="sub">{call.title} · {Math.round((call.duration_sec || 0) / 60)} min</p>
          <div className="summary-view">{call.summary_en}</div>
          <a className="btn primary" href={api.pdfUrl(call.id)}>Download English PDF</a>
          <button className="btn secondary" onClick={reset} style={{ marginLeft: 10 }}>
            Start another call
          </button>
        </div>
      )}

      {call && call.status === 'failed' && (
        <div className="card">
          <h2>Something went wrong</h2>
          <div className="error-banner">{call.error || 'Processing failed.'}</div>
          <button className="btn secondary" onClick={reset}>Try again</button>
        </div>
      )}

      {error && <div className="error-banner">{error}</div>}
    </>
  )
}
