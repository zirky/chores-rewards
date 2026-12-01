<template>
  <ul class="chore-list">
    <li v-for="task in tasks" :key="task.id" class="chore-item">
      <div class="chore-info">
        <span class="chore-name">{{ task.title || task.name }}</span>
        <span class="chore-reward">⚡ {{ task.reward_czk }} CZK</span>
      </div>
      <button
        class="btn btn-primary"
        :class="{
          'btn-success':  submitted.has(task.id),
          'btn-exhausted': isExhausted(task) && !submitted.has(task.id)
        }"
        :disabled="isExhausted(task) || submitted.has(task.id) || loading === task.id"
        :title="isExhausted(task) ? exhaustedTitle(task) : undefined"
        @click="submit(task.id)"
      >
        <!-- loading -->
        <span v-if="loading === task.id">Odesílám…</span>
        <!-- právě odesláno v této session -->
        <span v-else-if="submitted.has(task.id)">Odesláno ✓</span>
        <!-- vyčerpán denní limit -->
        <span v-else-if="isExhausted(task)" class="btn-inner">
          <span class="exhausted-icon">✓</span>
          Hotovo
        </span>
        <!-- dostupný úkol + badge s počtem zbývajících -->
        <span v-else class="btn-inner">
          <span v-if="remaining(task) !== null" class="badge-remaining">{{ remaining(task) }}</span>
          Hotovo!
        </span>
      </button>
    </li>
  </ul>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { submitCompletion, getTodayCompletions } from '../api.js'

const props = defineProps({
  tasks:   { type: Array,  default: () => [] },
  childId: { type: Number, required: true },
  // historie dítěte (getHistory) – změna spouští obnovení dnešních počtů
  history: { type: Array,  default: () => [] }
})
const emit = defineEmits(['submitted'])

const submitted = ref(new Set())
const loading   = ref(null)
// řádky ze serveru: [{ task_id, child_id, cnt }] za dnešní den (bez zamítnutých)
const todayRows = ref([])

async function loadToday() {
  try {
    todayRows.value = await getTodayCompletions()
  } catch {}
}

onMounted(loadToday)
watch(() => props.history, loadToday)

// kolikrát byl úkol dnes splněn, podle pravidel limitu:
//  - běžný úkol (shared = false): limit je společný → počítají se všechny děti
//  - sdílený úkol (shared = true): každé dítě má vlastní limit → jen moje splnění
function doneToday(task) {
  const rows = todayRows.value.filter(r => r.task_id === task.id)
  if (task.shared) {
    return rows
      .filter(r => r.child_id === props.childId)
      .reduce((sum, r) => sum + r.cnt, 0)
  }
  return rows.reduce((sum, r) => sum + r.cnt, 0)
}

// kolik zbývá splnění dnes (null = neomezeno nebo jen 1 → badge se nezobrazuje)
function remaining(task) {
  const limit = task.daily_limit ?? 1
  if (limit === 0) return null // neomezeno
  const rem = limit - doneToday(task)
  return rem > 1 ? rem : null // badge jen když je víc než 1 (při 1 ho nepotřebujeme)
}

// je úkol dnes vyčerpán?
function isExhausted(task) {
  const limit = task.daily_limit ?? 1
  if (limit === 0) return false // neomezeno
  return doneToday(task) >= limit
}

function exhaustedTitle(task) {
  return task.shared
    ? 'Dnes už jsi tento úkol splnil(a)'
    : 'Tento úkol už dnes někdo splnil'
}

function playFanfare() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)()
    const master = ctx.createGain()
    master.gain.setValueAtTime(0.28, ctx.currentTime)
    master.connect(ctx.destination)

    function note(freq, startTime, duration, type = 'triangle') {
      const osc  = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.connect(gain)
      gain.connect(master)
      osc.type = type
      osc.frequency.setValueAtTime(freq, startTime)
      gain.gain.setValueAtTime(0.001, startTime)
      gain.gain.linearRampToValueAtTime(1.0, startTime + 0.03)
      gain.gain.setValueAtTime(1.0, startTime + duration - 0.05)
      gain.gain.exponentialRampToValueAtTime(0.001, startTime + duration)
      osc.start(startTime)
      osc.stop(startTime + duration + 0.05)
    }

    const t = ctx.currentTime
    note(440, t + 0.00, 0.15)
    note(660, t + 0.17, 0.15)
    setTimeout(() => ctx.close(), 500)
  } catch {}
}

async function submit(taskId) {
  if (loading.value || submitted.value.has(taskId)) return
  loading.value = taskId
  try {
    await submitCompletion(props.childId, taskId)
    submitted.value = new Set([...submitted.value, taskId])
    playFanfare()
    await loadToday()
    emit('submitted')
  } catch (e) {
    if (e.status === 401) {
      // PIN dítěte chybí nebo vypršel – App.vue znovu zobrazí zadání PINu
      window.dispatchEvent(
        new CustomEvent('child-auth-expired', { detail: { childId: props.childId } })
      )
    } else {
      alert('Chyba při odesílání: ' + e.message)
      await loadToday()
    }
  } finally {
    loading.value = null
  }
}
</script>

<style scoped>
.chore-list {
  list-style: none;
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 0.5rem;
}
@media (max-width: 540px) {
  .chore-list { grid-template-columns: 1fr; }
}
.chore-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.75rem 1rem;
  border-radius: 10px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  gap: 0.5rem;
}
.chore-info { display: flex; flex-direction: column; gap: 0.2rem; min-width: 0; }
.chore-name   { font-weight: 600; font-size: 0.95rem; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.chore-reward { color: var(--accent); font-size: 0.82rem; }

.btn {
  padding: 0.4rem 0.9rem;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  font-size: 0.85rem;
  font-weight: 600;
  transition: opacity 0.2s, background 0.3s;
  min-width: 88px;
  flex-shrink: 0;
}
.btn:hover:not(:disabled) { opacity: 0.85; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary  { background: var(--accent); color: white; }
.btn-success  { background: #28a745 !important; }
.btn-exhausted { background: #28a745 !important; }

/* Vnitřní wrapper pro badge + text */
.btn-inner {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

/* Badge — počet zbývajících opakování */
.badge-remaining {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: rgba(255,255,255,0.25);
  color: inherit;
  font-size: 0.72rem;
  font-weight: 700;
  min-width: 1.2em;
  height: 1.2em;
  border-radius: 9999px;
  padding: 0 0.3em;
  line-height: 1;
}

/* Ikona checkmarku u vyčerpaného úkolu */
.exhausted-icon {
  font-size: 0.85em;
  opacity: 0.8;
}
</style>
