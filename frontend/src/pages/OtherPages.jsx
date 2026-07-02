import { useEffect, useState } from 'react'
import { api } from '../api/client'

export function HistoryPage() {
  const [rows, setRows] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => { api.listCalls().then(setRows).catch((e) => setError(e.message)) }, [])

  if (error) return <div className="error-banner">{error}</div>
  if (!rows) return <div className="spinner" aria-label="Loading" />
  if (!rows.length) return <p className="hint">No calls yet — start one from the Call tab.</p>

  return (
    <div className="card">
      <h2>Past calls</h2>
      {rows.map((r) => (
        <div className="history-row" key={r.id}>
          <div>
            <div className="who">{r.title}</div>
            <div className="when">
              {r.invitee_email} · {new Date(r.created_at).toLocaleString()}
              {r.duration_sec ? ` · ${Math.round(r.duration_sec / 60)} min` : ''}
            </div>
          </div>
          <span className={`pill ${r.status}`}>{r.status}</span>
          {r.pdf_available
            ? <a className="btn secondary" style={{ marginTop: 0 }} href={api.pdfUrl(r.id)}>PDF</a>
            : <span />}
        </div>
      ))}
    </div>
  )
}

export function FamilyPage({ user }) {
  const [entries, setEntries] = useState(null)
  const [email, setEmail] = useState('')
  const [label, setLabel] = useState('')
  const [error, setError] = useState(null)

  useEffect(() => { api.allowlist().then(setEntries).catch((e) => setError(e.message)) }, [])

  const add = async () => {
    setError(null)
    try {
      setEntries(await api.allowlistAdd(email.trim(), label.trim()))
      setEmail(''); setLabel('')
    } catch (e) { setError(e.message) }
  }

  const remove = async (target) => {
    setError(null)
    try {
      await api.allowlistRemove(target)
      setEntries(entries.filter((x) => x.email !== target))
    } catch (e) { setError(e.message) }
  }

  if (!entries) return <div className="spinner" aria-label="Loading" />

  return (
    <div className="card">
      <h2>Family &amp; friends</h2>
      <p className="sub">
        Gmail accounts listed here can sign in to Sambhashana and appear as call
        suggestions. Only the owner can change this list.
      </p>
      {entries.map((x) => (
        <div className="history-row" key={x.email}>
          <div>
            <div className="who">{x.label || '—'}</div>
            <div className="when">{x.email}</div>
          </div>
          <span />
          {user.is_owner && x.email !== user.email ? (
            <button className="btn secondary" style={{ marginTop: 0 }}
                    onClick={() => remove(x.email)}>Remove</button>
          ) : <span className="pill done">{x.email === user.email ? 'you' : ''}</span>}
        </div>
      ))}
      {user.is_owner && (
        <>
          <label htmlFor="fam-email">Gmail address</label>
          <input id="fam-email" type="email" value={email}
                 onChange={(e) => setEmail(e.target.value)} placeholder="amma@gmail.com" />
          <label htmlFor="fam-label">Name (e.g. Amma)</label>
          <input id="fam-label" type="text" value={label}
                 onChange={(e) => setLabel(e.target.value)} placeholder="Amma" />
          <button className="btn primary" onClick={add} disabled={!email.includes('@')}>
            Add to family
          </button>
        </>
      )}
      {error && <div className="error-banner">{error}</div>}
    </div>
  )
}
