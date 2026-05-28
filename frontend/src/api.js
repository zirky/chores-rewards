const BASE = import.meta.env.VITE_API_URL || ''

export async function getTasks() {
  const r = await fetch(`${BASE}/tasks`)
  if (!r.ok) throw new Error('getTasks failed')
  return r.json()
}

export async function getCompletions(status = null) {
  const url = status ? `${BASE}/completions?status=${status}` : `${BASE}/completions`
  const r = await fetch(url)
  if (!r.ok) throw new Error('getCompletions failed')
  return r.json()
}

export async function submitCompletion(taskId) {
  const r = await fetch(`${BASE}/completions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ task_id: taskId })
  })
  if (!r.ok) throw new Error('submitCompletion failed')
  return r.json()
}

export async function approveCompletion(id, pin) {
  const r = await fetch(`${BASE}/completions/${id}/approve`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ pin })
  })
  if (!r.ok) {
    const err = await r.json().catch(() => ({}))
    throw new Error(err.detail || 'approveCompletion failed')
  }
  return r.json()
}

export async function rejectCompletion(id, pin) {
  const r = await fetch(`${BASE}/completions/${id}/reject`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ pin })
  })
  if (!r.ok) {
    const err = await r.json().catch(() => ({}))
    throw new Error(err.detail || 'rejectCompletion failed')
  }
  return r.json()
}

export async function getSettlements() {
  const r = await fetch(`${BASE}/settlements`)
  if (!r.ok) throw new Error('getSettlements failed')
  return r.json()
}

export async function createSettlement(pin) {
  const r = await fetch(`${BASE}/settlements`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ pin })
  })
  if (!r.ok) {
    const err = await r.json().catch(() => ({}))
    throw new Error(err.detail || 'createSettlement failed')
  }
  return r.json()
}

export async function getRate() {
  const r = await fetch(`${BASE}/rate`)
  if (!r.ok) throw new Error('getRate failed')
  return r.json()
}
