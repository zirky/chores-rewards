const BASE = import.meta.env.VITE_API_URL || ''

// ── Auth ────────────────────────────────────────────────────────────────────

export async function parentLogin(pin) {
  const r = await fetch(`${BASE}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ pin })
  })
  if (!r.ok) {
    const err = await r.json().catch(() => ({}))
    throw new Error(err.detail || 'Login selhal')
  }
  const data = await r.json()
  window.__parentToken = data.access_token
  return data
}

function authHeaders() {
  return window.__parentToken
    ? { 'Authorization': `Bearer ${window.__parentToken}`, 'Content-Type': 'application/json' }
    : { 'Content-Type': 'application/json' }
}

// ── Tasks ───────────────────────────────────────────────────────────────────

export async function getTasks() {
  const r = await fetch(`${BASE}/api/tasks`)
  if (!r.ok) throw new Error('getTasks selhal')
  return r.json()
}

// ── Completions ─────────────────────────────────────────────────────────────

export async function submitCompletion(childId, taskId) {
  const r = await fetch(`${BASE}/api/completions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ child_id: childId, task_id: taskId })
  })
  if (!r.ok) {
    const err = await r.json().catch(() => ({}))
    throw new Error(err.detail || 'submitCompletion selhal')
  }
  return r.json()
}

export async function getPending() {
  const r = await fetch(`${BASE}/api/completions/pending`, { headers: authHeaders() })
  if (!r.ok) throw new Error('getPending selhal')
  return r.json()
}

export async function getHistory(childId) {
  const r = await fetch(`${BASE}/api/completions/history/${childId}`, { headers: authHeaders() })
  if (!r.ok) throw new Error('getHistory selhal')
  return r.json()
}

export async function approveCompletion(id, note = '') {
  const r = await fetch(`${BASE}/api/completions/${id}/approve`, {
    method: 'PATCH',
    headers: authHeaders(),
    body: JSON.stringify({ note })
  })
  if (!r.ok) {
    const err = await r.json().catch(() => ({}))
    throw new Error(err.detail || 'approveCompletion selhal')
  }
  return r.json()
}

export async function rejectCompletion(id, note = '') {
  const r = await fetch(`${BASE}/api/completions/${id}/reject`, {
    method: 'PATCH',
    headers: authHeaders(),
    body: JSON.stringify({ note })
  })
  if (!r.ok) {
    const err = await r.json().catch(() => ({}))
    throw new Error(err.detail || 'rejectCompletion selhal')
  }
  return r.json()
}

// ── Children ────────────────────────────────────────────────────────────────

// Veřejný endpoint – jen id + name aktivních dětí (používá child selector)
export async function getChildrenPublic() {
  const r = await fetch(`${BASE}/api/children/public`)
  if (!r.ok) throw new Error('getChildrenPublic selhal')
  return r.json()
}

// Autorizovaný endpoint – plná data včetně ln_address (používá ParentView)
export async function getChildren() {
  const r = await fetch(`${BASE}/api/children/`, { headers: authHeaders() })
  if (!r.ok) throw new Error('getChildren selhal')
  return r.json()
}

export async function createChild(payload) {
  const r = await fetch(`${BASE}/api/children/`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify(payload)
  })
  if (!r.ok) {
    const err = await r.json().catch(() => ({}))
    throw new Error(err.detail || 'createChild selhal')
  }
  return r.json()
}

export async function updateChild(childId, payload) {
  const r = await fetch(`${BASE}/api/children/${childId}`, {
    method: 'PATCH',
    headers: authHeaders(),
    body: JSON.stringify(payload)
  })
  if (!r.ok) {
    const err = await r.json().catch(() => ({}))
    throw new Error(err.detail || 'updateChild selhal')
  }
  return r.json()
}

export async function deactivateChild(childId) {
  const r = await fetch(`${BASE}/api/children/${childId}/deactivate`, {
    method: 'PATCH',
    headers: authHeaders()
  })
  if (!r.ok) {
    const err = await r.json().catch(() => ({}))
    throw new Error(err.detail || 'deactivateChild selhal')
  }
  return r.json()
}

// ── Settlements / Payouts ──────────────────────────────────────────────────

export async function getBalance(childId) {
  const r = await fetch(`${BASE}/api/settlements/balance/${childId}`, { headers: authHeaders() })
  if (!r.ok) throw new Error('getBalance selhal')
  return r.json()
}

export async function payChild(childId) {
  const r = await fetch(`${BASE}/api/settlements/pay/${childId}`, {
    method: 'POST',
    headers: authHeaders()
  })
  if (!r.ok) {
    const err = await r.json().catch(() => ({}))
    throw new Error(err.detail || 'payChild selhal')
  }
  return r.json()
}

export async function getPayoutStatus(payoutId) {
  const r = await fetch(`${BASE}/api/settlements/status/${payoutId}`, { headers: authHeaders() })
  if (!r.ok) throw new Error('getPayoutStatus selhal')
  return r.json()
}

export async function getVoucherQr(payoutId) {
  const r = await fetch(`${BASE}/api/settlements/voucher-qr/${payoutId}`, { headers: authHeaders() })
  if (!r.ok) {
    const err = await r.json().catch(() => ({}))
    throw new Error(err.detail || 'getVoucherQr selhal')
  }
  return r.json()
}

export async function getPayoutHistory(childId) {
  const r = await fetch(`${BASE}/api/settlements/history/${childId}`, { headers: authHeaders() })
  if (!r.ok) throw new Error('getPayoutHistory selhal')
  return r.json()
}

// ── Rate ────────────────────────────────────────────────────────────────────

export async function getRate() {
  const r = await fetch(`${BASE}/api/settlements/rate`)
  if (!r.ok) throw new Error('getRate selhal')
  return r.json()
}
