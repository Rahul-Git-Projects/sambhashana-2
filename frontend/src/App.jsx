import { useEffect, useState } from 'react'
import { api } from './api/client'
import HomePage from './pages/HomePage'
import { HistoryPage, FamilyPage } from './pages/OtherPages'

export default function App() {
  const [user, setUser] = useState(undefined)   // undefined=loading, null=signed out
  const [tab, setTab] = useState('call')
  const [contacts, setContacts] = useState([])

  useEffect(() => {
    api.me().then(setUser).catch(() => setUser(null))
  }, [])

  useEffect(() => {
    if (user) api.allowlist().then(setContacts).catch(() => {})
  }, [user])

  if (user === undefined) return <div className="spinner" aria-label="Loading" />

  if (user === null) {
    return (
      <div className="signin">
        <h1>సంభాషణ · Sambha<span>shana</span></h1>
        <p>
          Call family on Google Meet, talk freely in Telugu, and get a warm
          English summary PDF afterwards. Everything runs on this machine —
          only the transcript text is sent to Claude for summarising.
        </p>
        <a className="btn primary" href={api.loginUrl}>Sign in with Google</a>
        <p className="hint">Only Gmail accounts added by the owner can sign in.</p>
      </div>
    )
  }

  const others = contacts.filter((c) => c.email !== user.email)

  return (
    <>
      <header className="masthead">
        <div className="brand">
          <h1>సంభాషణ · Sambha<span>shana</span></h1>
          <p>Telugu calls → English memories</p>
        </div>
        <div className="userchip">
          {user.picture && <img src={user.picture} alt="" referrerPolicy="no-referrer" />}
          <span>{user.name || user.email}</span>
          <button onClick={() => api.logout().then(() => setUser(null))}>Sign out</button>
        </div>
      </header>

      <nav className="tabs" aria-label="Sections">
        {[['call', 'Call'], ['history', 'History'], ['family', 'Family']].map(([id, label]) => (
          <button key={id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
      </nav>

      <main>
        {tab === 'call' && <HomePage contacts={others} />}
        {tab === 'history' && <HistoryPage />}
        {tab === 'family' && <FamilyPage user={user} />}
      </main>
    </>
  )
}
