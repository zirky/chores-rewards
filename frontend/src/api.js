const BASE = '/api'

function token() { return window.__parentToken || '' }

// ── Dětské přihlášení (token drží jen pro jedno dítě naráz) ──────────────────────
function childAuth() { return window.__childAuth || null }

export function getTodayCompletions()    { return apiFetch('/completions/today') }

export function hasChildToken(childId) {
  const a = childAuth()
  return !!(a && a.childId === childId && a.token)
}

export function childLogout() { window.__childAuth = null }

async function apiFetch(path, opts = {}) {
  const { headers: extraHeaders, ...rest } = opts
  const res = await fetch(BASE + path, {
    ...rest,
    headers: {
      'Content-Type': 'application/json',
      ...(token() ? { Authorization: `Bearer ${token()}` } : {}),
      ...(extraHeaders || {}),
    },
  })
  if (!res.ok) {
    let msg = `HTTP ${res.status}`
    try { const d = await res.json(); msg = d.detail || JSON.stringify(d) } catch {}
    const err = new Error(msg)
    err.status = res.status
    throw err
  }
  const ct = res.headers.get('content-type') || ''
  if (ct.includes('application/json')) return res.json()
  return res.text()
}

// ── Auth ────────────────────────────────────────────────────────────────────────────
function setupPin(pin) {
  return apiFetch('/auth/setup', { method: 'POST', body: JSON.stringify({ pin }) })
}
export { setupPin }
export async function parentLogin(pin) {
  const data = await apiFetch('/auth/verify', { method: 'POST', body: JSON.stringify({ pin }) })
  window.__parentToken = data.access_token
  return data
}

// ── Children ──────────────────────────────────────────────────────────────────────
export function getChildrenPublic()       { return apiFetch('/children/public') }
export function getChildren()             { return apiFetch('/children/') }
export function createChild(body)         { return apiFetch('/children/', { method: 'POST', body: JSON.stringify(body) }) }
export function updateChild(id, body)     { return apiFetch(`/children/${id}`, { method: 'PATCH', body: JSON.stringify(body) }) }
export function deactivateChild(id)       { return apiFetch(`/children/${id}/deactivate`, { method: 'PATCH' }) }
export function activateChild(id)         { return apiFetch(`/children/${id}/activate`, { method: 'PATCH' }) }
export function deleteChild(id)           { return apiFetch(`/children/${id}`, { method: 'DELETE' }) }

// PIN dítěte
export async function childLogin(childId, pin) {
  const data = await apiFetch(`/children/${childId}/login`, {
    method: 'POST',
    body: JSON.stringify({ pin }),
  })
  window.__childAuth = { childId: data.child_id, token: data.access_token }
  return data
}
export function setChildPin(id, pin)      { return apiFetch(`/children/${id}/pin`, { method: 'PUT', body: JSON.stringify({ pin }) }) }
export function clearChildPin(id)         { return apiFetch(`/children/${id}/pin`, { method: 'DELETE' }) }

// ── Tasks ───────────────────────────────────────────────────────────────────────
export function getTasks()                { return apiFetch('/tasks/') }
export function getAllTasks()             { return apiFetch('/tasks/all') }
export function createTask(body)          { return apiFetch('/tasks/', { method: 'POST', body: JSON.stringify(body) }) }
export function updateTask(id, body)      { return apiFetch(`/tasks/${id}`, { method: 'PATCH', body: JSON.stringify(body) }) }
export function deleteTask(id)            { return apiFetch(`/tasks/${id}`, { method: 'DELETE' }) }

// ── Completions ────────────────────────────────────────────────────────────────────
export async function submitCompletion(childId, taskId) {
  const auth = childAuth()
  const headers = (auth && auth.childId === childId && auth.token)
    ? { Authorization: `Bearer ${auth.token}` }
    : {}
  try {
    return await apiFetch('/completions', {
      method: 'POST',
      headers,
      body: JSON.stringify({ child_id: childId, task_id: taskId }),
    })
  } catch (e) {
    if (e.status === 401) childLogout()
    throw e
  }
}
export function getHistory(childId)       { return apiFetch(`/completions/history/${childId}`) }
export function getPending()              { return apiFetch('/completions/pending') }
export function approveCompletion(id)     { return apiFetch(`/completions/${id}/approve`, { method: 'PATCH', body: JSON.stringify({}) }) }
export function rejectCompletion(id)      { return apiFetch(`/completions/${id}/reject`,  { method: 'PATCH', body: JSON.stringify({}) }) }

// ── Settlements / Payouts ─────────────────────────────────────────────────────
export function getBalance(childId)       { return apiFetch(`/settlements/balance/${childId}`) }
export function payChild(childId)         { return apiFetch(`/settlements/pay/${childId}`, { method: 'POST' }) }
export function getPayoutHistory(childId) { return apiFetch(`/settlements/history/${childId}`) }
export function getPayoutStatus(id)       { return apiFetch(`/settlements/status/${id}`) }
export function getVoucherQr(id)          { return apiFetch(`/settlements/voucher-qr/${id}`) }
export function getRate()                 { return apiFetch('/settlements/rate') }

// ── Stats ───────────────────────────────────────────────────────────────────────
export function getEarnings(childId, period = 'current_month') {
  return apiFetch(`/stats/earnings/${childId}?period=${period}`)
}
export function getStatsSummary(childId) {
  return apiFetch(`/stats/summary/${childId}`)
}
export function getStatsOverview() {
  return apiFetch('/stats/overview')
}

// ── Streak ──────────────────────────────────────────────────────────────────────────
export function getStreakStatus(childId, demo = false) {
  return apiFetch(`/streak/status/${childId}${demo ? '?demo=true' : ''}`)
}
export function getStreakConfig(childId)  { return apiFetch(`/streak/config/${childId}`) }
export function saveStreakConfig(childId, cfg) {
  return apiFetch(`/streak/config/${childId}`, { method: 'PUT', body: JSON.stringify(cfg) })
}
export function getStreakBonuses(childId) { return apiFetch(`/streak/bonuses/${childId}`) }
export function approveStreakBonus(childId, bonusId) {
  return apiFetch(`/streak/bonuses/${childId}/approve/${bonusId}`, { method: 'POST' })
}
export function getRankLabels(childId)   { return apiFetch(`/streak/ranks/${childId}`) }
export function saveRankLabels(childId, cfg) {
  return apiFetch(`/streak/ranks/${childId}`, { method: 'PUT', body: JSON.stringify(cfg) })
}
