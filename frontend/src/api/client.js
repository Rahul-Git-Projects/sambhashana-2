const BASE = '/api/v1'

async function handle(res) {
  if (res.status === 401) throw new Error('UNAUTHENTICATED')
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try { const b = await res.json(); if (b.detail) detail = b.detail } catch {}
    throw new Error(detail)
  }
  return res.json()
}

const opts = { credentials: 'include' }

export const api = {
  health: () => fetch(`${BASE}/health`, opts).then(handle),
  me: () => fetch(`${BASE}/auth/me`, opts).then(handle),
  loginUrl: `${BASE}/auth/login`,
  logout: () => fetch(`${BASE}/auth/logout`, { ...opts, method: 'POST' }).then(handle),

  allowlist: () => fetch(`${BASE}/allowlist`, opts).then(handle),
  allowlistAdd: (email, label) =>
    fetch(`${BASE}/allowlist`, {
      ...opts, method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, label }),
    }).then(handle),
  allowlistRemove: (email) =>
    fetch(`${BASE}/allowlist/${encodeURIComponent(email)}`, { ...opts, method: 'DELETE' }).then(handle),

  createCall: (invitee_email, title) =>
    fetch(`${BASE}/calls`, {
      ...opts, method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ invitee_email, title }),
    }).then(handle),
  listCalls: () => fetch(`${BASE}/calls`, opts).then(handle),
  getCall: (id) => fetch(`${BASE}/calls/${id}`, opts).then(handle),
  uploadRecording: (id, blob) => {
    const form = new FormData()
    form.append('file', blob, `${id}.webm`)
    return fetch(`${BASE}/calls/${id}/recording`, { ...opts, method: 'POST', body: form }).then(handle)
  },
  pdfUrl: (id) => `${BASE}/calls/${id}/pdf`,
}
