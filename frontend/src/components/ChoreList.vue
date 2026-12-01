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
        :title="isExhausted(task) ? 'Dnes již nelze splnit' : undefined"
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
import { ref, computed } from 'vue'
import { submitCompletion } from '../api.js'

const props = defineProps({
  tasks:   { type: Array,  default: () => [] },
  childId: { type: Number, required: true },
  // pole záznamů z history (getHistory) — pro výpočet dnešních splnění
  history: { type: Array,  default: () => [] }
})
const emit = defineEmits(['submitted'])

const submitted = ref(new Set())
const loading   = ref(null)

// dnešní datum jako YYYY-MM-DD (lokálně)
const todayStr = new Date().toLocaleDateString('sv-SE') // sv-SE → ISO formát

// počet splnění úkolu dnes (submitted + approved + settled, ne rejected)
function doneToday(taskId) {
  const inSession = submitted.value.has(taskId) ? 1 : 0
  const fromHistory = props.history.filter(c =>
    c.task_id === taskId &&
    ['submitted', 'approved', 'settled'].includes(c.status) &&
    c.submitted_at && c.submitted_at.slice(0, 10) === todayStr
  ).length
  return fromHistory + inSession
}

// kolik zbývá splnění dnes (null = neomezeno → badge se nezobrazuje)
function remaining(task) {
  const limit = task.daily_limit ?? 1
  if (limit === 0) return null // neomezeno
  const done = doneToday(task.id)
  const rem = limit - done
  return rem > 1 ? rem : null // badge jen když je víc než 1 (při 1 ho nepotřebujeme)
}

// je úkol dnes vyčerpán?
function isExhausted(task) {
  const limit = task.daily_limit ?? 1
  if (limit === 0) return false // neomezeno
  if (!task.shared) {
    // nesdílený → každé dítě má vlastní limit
    return doneToday(task.id) >= limit
  }
  // sdílený → backend hlídá celkový limit, my hlídáme jen naši část
  return doneToday(task.id) >= limit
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
    emit('submitted')
  } catch (e) {
    if (e.status === 401) {
      // PIN dítěte chybí nebo vypršel – App.vue znovu zobrazí zadání PINu
      window.dispatchEvent(
        new CustomEvent('child-auth-expired', { detail: { childId: props.childId } })
      )
    } else {
      alert('Chyba při odesílání: ' + e.message)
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
