<template>
  <div>
    <div class="card child-header">
      <h2>👋 Ahoj, {{ childName }}!</h2>
      <p class="subtitle">Splň úkoly a vydělávej saty ⚡</p>
    </div>

    <div class="card rate-card">
      <span v-if="rate" class="rate-values">
        ⚡ BTC/CZK: {{ rate.rate_czk_per_btc.toLocaleString('cs-CZ') }}
        <span class="rate-sep">·</span>
        BTC/USD: {{ rate.rate_usd_per_btc.toLocaleString('en-US') }}
      </span>
      <span v-else class="muted">Načítám kurz…</span>
    </div>

    <!-- STREAK WIDGET -->
    <div class="card streak-card" v-if="streak">
      <div class="streak-top">
        <!-- Levý blok: ikona + streak + rank -->
        <div class="streak-rank">
          <span class="streak-icon">{{ streak.rank.icon }}</span>
          <div>
            <div class="streak-label">{{ streak.rank.label }}</div>
            <div class="streak-days">
              <span class="streak-num">{{ streak.current_streak }}</span>
              <span class="streak-unit">{{ streak.current_streak === 1 ? 'den v řadě' : streak.current_streak < 5 ? 'dny v řadě' : 'dní v řadě' }}</span>
            </div>
          </div>
        </div>

        <!-- Pravé bloky: dosaženo + další bonus -->
        <div class="streak-right-blocks">
          <!-- Dosažený milestone -->
          <div class="streak-next streak-achieved" v-if="streak.current_milestone">
            <div class="streak-next-label">✅ Dosaženo</div>
            <div class="streak-next-val">{{ streak.current_milestone.days }} dní</div>
            <div class="streak-next-sats">~{{ streak.current_bonus_sats }} sats</div>
          </div>

          <!-- Další bonus -->
          <div class="streak-next" v-if="streak.next_milestone">
            <div class="streak-next-label">Další bonus za</div>
            <div class="streak-next-val">{{ streak.next_milestone.days - streak.current_streak }} dní</div>
            <div class="streak-next-sats">~{{ streak.bonus_preview }} sats</div>
          </div>
          <div class="streak-next" v-else-if="!streak.current_milestone">
            <div class="streak-next-label">🏆 Dosáhl jsi</div>
            <div class="streak-next-val">maxima!</div>
          </div>
        </div>
      </div>

      <div class="streak-bars">
        <div v-for="d in streak.days_data" :key="d.date" class="streak-bar-col">
          <div
            class="streak-bar"
            :class="barClass(d)"
            :style="{ height: barHeight(d) + 'px' }"
            :title="barTitle(d)"
          ></div>
          <div class="streak-bar-label">{{ shortDay(d.date) }}</div>
        </div>
      </div>

      <!-- Legenda -->
      <div class="streak-legend">
        <span class="legend-dot legend-approved"></span><span>Schváleno</span>
        <span class="legend-dot legend-pending"></span><span>Čeká na schválení</span>
      </div>

      <div class="streak-progress" v-if="streak.next_milestone">
        <div class="streak-progress-bar">
          <div class="streak-progress-fill" :style="{ width: progressPct + '%' }"></div>
        </div>
        <div class="streak-progress-text">{{ streak.current_streak }} / {{ streak.next_milestone.days }} dní</div>
      </div>

      <div class="streak-demo-hint" v-if="streakDemo">⚠️ Demo režim – zobrazuji testovací data</div>
    </div>

    <!-- BEST LEVEL PANEL -->
    <div class="card best-level-card" v-if="streak && streak.best_level">
      <div class="best-level-title">🏆 Nejlepší měsíc</div>
      <div class="best-level-icon">{{ streak.best_level.icon }}</div>
      <div class="best-level-label">{{ streak.best_level.label }}</div>
      <div class="best-level-count">{{ streak.best_level.count }}× dosaženo</div>
    </div>

    <div v-else-if="streakLoading" class="card muted">Načítám streak…</div>

    <!-- SIMULACE — pouze v DEV módu -->
    <div class="card sim-card" v-if="isDev">
      <div class="sim-header">
        <h2>🧪 Simulace streaku</h2>
        <button class="btn-sim" :disabled="simLoading" @click="runSimulation">
          {{ simLoading ? 'Probíhá…' : 'Spustit simulaci' }}
        </button>
      </div>

      <div v-if="simError" class="sim-error">❌ {{ simError }}</div>

      <div v-if="simResult" class="sim-result">
        <div class="sim-meta">
          <span class="sim-badge">✅ OK</span>
          <span>Schválené dny: <strong>{{ simResult.approved_days_count }}</strong></span>
          <span>Task ID: <strong>{{ simResult.task_id_used }}</strong></span>
        </div>
        <div class="sim-section">
          <div class="sim-section-title">Streakové runy</div>
          <table class="sim-table">
            <thead><tr><th>Start</th><th>Konec</th><th>Dní</th><th>Max/den</th><th>Stav</th></tr></thead>
            <tbody>
              <tr v-for="(r, i) in simResult.runs" :key="i" :class="{ 'run-open': !r.closed }">
                <td>{{ r.start }}</td><td>{{ r.end }}</td>
                <td><strong>{{ r.days }}</strong></td><td>{{ r.max_per_day }}</td>
                <td><span :class="r.closed ? 'badge-closed' : 'badge-open'">{{ r.closed ? 'Uzavřen' : 'Běží ▶' }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="sim-section">
          <div class="sim-section-title">Zapsané bonusy</div>
          <div v-if="simResult.bonuses_written.length === 0" class="sim-empty">Žádné bonusy (žádný run není uzavřen na milníku).</div>
          <table v-else class="sim-table">
            <thead><tr><th>Run od</th><th>Dní runu</th><th>Milník</th><th>Faktor</th><th>Sats</th></tr></thead>
            <tbody>
              <tr v-for="(b, i) in simResult.bonuses_written" :key="i">
                <td>{{ b.run_start }}</td><td>{{ b.run_days }}</td><td>{{ b.milestone_days }}</td>
                <td>× {{ b.factor }}</td><td><strong class="sats">{{ b.sats }} ⚡</strong></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-else-if="!simLoading" class="sim-hint">Klikni na tlačítko a otestuj výpočet streak bonusů.</div>
    </div>

    <div class="card">
      <h2>📝 Moje úkoly</h2>
      <div v-if="loading" class="skeleton-list">
        <div v-for="i in 3" :key="i" class="skeleton-row"></div>
      </div>
      <div v-else-if="tasks.length === 0" class="empty-state">
        <span class="empty-icon">📭</span>
        <p>Rodič zatím nepřidal žádné úkoly.</p>
      </div>
      <ChoreList v-else :tasks="tasks" :childId="childId" @submitted="onSubmitted" />
    </div>

    <div class="card stats">
      <h2>⚡ Mé saty</h2>
      <div class="stat-row">
        <div class="stat"><span class="stat-value">{{ pendingCount }}</span><span class="stat-label">Čeká na schválení</span></div>
        <div class="stat"><span class="stat-value">{{ approvedSats }}</span><span class="stat-label">Sats ke proplacení</span></div>
        <div class="stat"><span class="stat-value">{{ approvedCzk }} Kč</span><span class="stat-label">Schváleno (nevyplaceno)</span></div>
        <div class="stat"><span class="stat-value settled">{{ settledSats }}</span><span class="stat-label">Celkem vyplaceno (sats)</span></div>
      </div>
    </div>

    <div class="card">
      <h2>📊 Můj postup</h2>
      <div v-if="historyLoading" class="muted">Načítám…</div>
      <div v-else-if="history.length === 0" class="empty-state">
        <span class="empty-icon">🗒️</span>
        <p>Zatím žádné záznamy. Splň první úkol!</p>
      </div>
      <div v-else class="table-scroll">
        <table class="table">
          <thead><tr><th>Úkol</th><th>Stav</th><th>Odměna</th><th>Datum</th></tr></thead>
          <tbody>
            <tr v-for="c in history" :key="c.id">
              <td>{{ c.task_title }}</td>
              <td><span :class="'badge badge-' + c.status">{{ statusLabel(c.status) }}</span></td>
              <td>{{ c.reward_czk ? c.reward_czk + ' Kč' : '–' }}</td>
              <td>{{ fmt(c.submitted_at) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import ChoreList from '../components/ChoreList.vue'
import { getTasks, getHistory, getRate, getStreakStatus } from '../api.js'

const DAY_SHORT = ['Ne','Po','Út','St','Čt','Pá','So']

const props = defineProps({
  childId:   { type: Number, required: true },
  childName: { type: String, default: 'tebe' }
})

const isDev = import.meta.env.VITE_ENV === 'development'

const tasks          = ref([])
const history        = ref([])
const streak         = ref(null)
const streakLoading  = ref(true)
const streakDemo     = ref(false)
const loading        = ref(true)
const historyLoading = ref(false)
const rate           = ref(null)

const simLoading = ref(false)
const simResult  = ref(null)
const simError   = ref(null)

const todayStr = new Date().toISOString().slice(0, 10)

onMounted(async () => {
  await Promise.all([loadTasks(), loadHistory(), loadRate(), loadStreak()])
  loading.value = false
})

async function loadTasks() {
  try { tasks.value = await getTasks() } catch {}
}
async function loadHistory() {
  historyLoading.value = true
  try { history.value = await getHistory(props.childId) } catch {}
  finally { historyLoading.value = false }
}
async function loadRate() {
  try { rate.value = await getRate() } catch {}
}
async function loadStreak() {
  streakLoading.value = true
  try {
    const data = await getStreakStatus(props.childId, false)
    if (data.current_streak === 0 && data.days_data.every(d => d.count === 0 && (d.pending || 0) === 0)) {
      const demo = await getStreakStatus(props.childId, true)
      streak.value = demo; streakDemo.value = true
    } else {
      streak.value = data; streakDemo.value = false
    }
  } catch {}
  finally { streakLoading.value = false }
}

async function runSimulation() {
  simLoading.value = true; simResult.value = null; simError.value = null
  try {
    const apiBase = import.meta.env.VITE_API_URL || 'http://localhost:8000'
    const res = await fetch(`${apiBase}/api/simulate/streak/${props.childId}`, { method: 'POST' })
    if (!res.ok) {
      const err = await res.json().catch(() => ({}))
      throw new Error(err.detail || `HTTP ${res.status}`)
    }
    simResult.value = await res.json()
    await loadStreak()
  } catch (e) {
    simError.value = e.message
  } finally {
    simLoading.value = false
  }
}

async function onSubmitted() { await loadHistory(); await loadStreak() }

function fmt(dt) { return dt ? new Date(dt).toLocaleDateString('cs-CZ') : '–' }
function statusLabel(s) { return { submitted: 'Čeká', approved: 'Schváleno', rejected: 'Zamítnuto', settled: 'Vyplaceno' }[s] || s }
function shortDay(dateStr) { return DAY_SHORT[new Date(dateStr + 'T12:00:00').getDay()] }

function barHeight(d) {
  const total = (d.count || 0) + (d.pending || 0)
  const maxCount = Math.max(...(streak.value?.days_data.map(x => (x.count || 0) + (x.pending || 0)) || [1]), 1)
  return Math.max(4, Math.round((total / maxCount) * 40))
}

function barClass(d) {
  const isToday = d.date === todayStr
  if (d.count > 0) return isToday ? 'approved today' : 'approved'
  if ((d.pending || 0) > 0) return isToday ? 'pending today' : 'pending'
  return isToday ? 'today-empty' : ''
}

function barTitle(d) {
  const parts = []
  if (d.count > 0) parts.push(`${d.count} schválených`)
  if ((d.pending || 0) > 0) parts.push(`${d.pending} čeká na schválení`)
  return d.date + (parts.length ? ': ' + parts.join(', ') : ': žádné úkoly')
}

const progressPct  = computed(() => {
  if (!streak.value?.next_milestone) return 100
  return Math.min(100, Math.round((streak.value.current_streak / streak.value.next_milestone.days) * 100))
})
const pendingCount = computed(() => history.value.filter(c => c.status === 'submitted').length)
const approvedSats = computed(() => history.value.filter(c => c.status === 'approved').reduce((s, c) => s + (c.reward_sats || 0), 0))
const approvedCzk  = computed(() => history.value.filter(c => c.status === 'approved').reduce((s, c) => s + (c.reward_czk  || 0), 0).toFixed(2))
const settledSats  = computed(() => history.value.filter(c => c.status === 'settled' ).reduce((s, c) => s + (c.reward_sats || 0), 0))
</script>

<style scoped>
.child-header h2   { font-size: 1.6rem; margin-bottom: 0.25rem; }
.child-header .subtitle { color: #888; font-size: 0.95rem; }
.muted { color: #888; font-style: italic; padding: 1rem 0; }
.empty-state { display: flex; flex-direction: column; align-items: center; gap: 0.5rem; padding: 2rem 0; color: #888; }
.empty-icon  { font-size: 2.5rem; }
.rate-card { background: #1a1a2e; color: #ccc; font-size: 0.9rem; padding: 0.7rem 1.5rem; border-radius: 12px; margin-bottom: 1.5rem; display: flex; align-items: center; }
.rate-values { display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; }
.rate-sep { color: #555; }
.streak-card { background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%); color: #e0e0e0; border-radius: 16px; padding: 1.25rem 1.5rem; margin-bottom: 0.75rem; }
.streak-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; margin-bottom: 1rem; }
.streak-rank { display: flex; align-items: center; gap: 0.75rem; }
.streak-icon { font-size: 2.2rem; line-height: 1; }
.streak-label { font-size: 0.8rem; color: #aaa; text-transform: uppercase; letter-spacing: 0.05em; }
.streak-days { display: flex; align-items: baseline; gap: 0.35rem; }
.streak-num  { font-size: 2.4rem; font-weight: 800; color: #f9a825; line-height: 1; }
.streak-unit { font-size: 0.9rem; color: #ccc; }
.streak-right-blocks { display: flex; gap: 1.25rem; align-items: flex-start; }
.streak-next { text-align: right; }
.streak-achieved { border-right: 1px solid #2a2a4a; padding-right: 1.25rem; }
.streak-next-label { font-size: 0.75rem; color: #aaa; }
.streak-next-val   { font-size: 1.3rem; font-weight: 700; color: #e0e0e0; }
.streak-next-sats  { font-size: 0.8rem; color: #f9a825; }
.streak-bars { display: flex; gap: 0.4rem; align-items: flex-end; height: 56px; margin-bottom: 0.4rem; }
.streak-bar-col { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; }
.streak-bar {
  width: 100%;
  background: #333;
  border-radius: 4px 4px 0 0;
  transition: height 0.3s ease;
  min-height: 4px;
}
.streak-bar.approved        { background: #4caf50; }
.streak-bar.approved.today  { background: #69f07a; box-shadow: 0 0 6px #4caf5088; }
.streak-bar.pending         { background: #f9a825; }
.streak-bar.pending.today   { background: #ffcc55; box-shadow: 0 0 6px #f9a82588; }
.streak-bar.today-empty     { background: #444; }
.streak-bar-label  { font-size: 0.65rem; color: #888; }
.streak-legend { display: flex; align-items: center; gap: 0.75rem; font-size: 0.9rem; color: #ccc; margin-bottom: 0.6rem; flex-wrap: wrap; }
.legend-dot { width: 13px; height: 13px; border-radius: 3px; display: inline-block; flex-shrink: 0; }
.legend-approved { background: #4caf50; }
.legend-pending  { background: #f9a825; }
.streak-progress { margin-top: 0.6rem; }
.streak-progress-bar { height: 6px; background: #333; border-radius: 9999px; overflow: hidden; margin-bottom: 0.3rem; }
.streak-progress-fill { height: 100%; background: linear-gradient(90deg, #f9a825, #e94560); border-radius: 9999px; transition: width 0.5s ease; }
.streak-progress-text { font-size: 0.75rem; color: #888; text-align: right; }
.streak-demo-hint { margin-top: 0.5rem; font-size: 0.72rem; color: #f9a825; opacity: 0.7; }
/* Best level panel */
.best-level-card {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  color: #e0e0e0;
  border-radius: 16px;
  padding: 1rem 1.5rem;
  margin-bottom: 1.5rem;
  display: flex;
  align-items: center;
  gap: 0.75rem;
}
.best-level-title { font-size: 0.75rem; color: #aaa; text-transform: uppercase; letter-spacing: 0.05em; white-space: nowrap; }
.best-level-icon  { font-size: 1.6rem; line-height: 1; }
.best-level-label { font-size: 1rem; font-weight: 700; color: #e0e0e0; }
.best-level-count { font-size: 0.8rem; color: #f9a825; margin-left: auto; white-space: nowrap; }
/* sim */
.sim-card { border: 2px dashed #2a2a4a; background: #0f0f1e; color: #e0e0e0; border-radius: 16px; padding: 1.25rem 1.5rem; margin-bottom: 1.5rem; }
.sim-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
.sim-header h2 { margin: 0; font-size: 1.1rem; }
.btn-sim { padding: 0.4rem 1.1rem; border-radius: 9999px; background: #e94560; color: #fff; font-weight: 700; font-size: 0.85rem; border: none; cursor: pointer; transition: background .15s; }
.btn-sim:hover:not(:disabled) { background: #c73652; }
.btn-sim:disabled { opacity: 0.5; cursor: not-allowed; }
.sim-hint { color: #666; font-size: 0.9rem; font-style: italic; }
.sim-error { color: #e94560; font-size: 0.9rem; margin-bottom: 0.5rem; }
.sim-result { display: flex; flex-direction: column; gap: 1rem; }
.sim-meta { display: flex; align-items: center; gap: 1rem; font-size: 0.9rem; color: #bbb; flex-wrap: wrap; }
.sim-badge { background: #1a3a1a; color: #4caf50; padding: 0.15rem 0.6rem; border-radius: 9999px; font-size: 0.8rem; font-weight: 700; }
.sim-section-title { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.07em; color: #888; margin-bottom: 0.5rem; }
.sim-table { width: 100%; border-collapse: collapse; font-size: 0.88rem; }
.sim-table th { text-align: left; padding: 0.35rem 0.5rem; border-bottom: 1px solid #2a2a4a; color: #aaa; font-weight: 600; }
.sim-table td { padding: 0.35rem 0.5rem; border-bottom: 1px solid #1e1e30; color: #ddd; }
.run-open td { color: #f9a825; }
.badge-closed { background: #1a3a1a; color: #4caf50; padding: 0.1rem 0.5rem; border-radius: 9999px; font-size: 0.78rem; }
.badge-open   { background: #3a2a00; color: #f9a825; padding: 0.1rem 0.5rem; border-radius: 9999px; font-size: 0.78rem; }
.sats { color: #f9a825; }
.sim-empty { color: #666; font-size: 0.88rem; font-style: italic; }
.table-scroll { max-height: 320px; overflow-y: auto; border-radius: 8px; border: 1px solid #f0f0f0; }
.table-scroll thead th { position: sticky; top: 0; background: #fff; z-index: 1; box-shadow: 0 1px 0 #eee; }
.table { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
.table th { text-align: left; padding: 0.5rem; border-bottom: 2px solid #eee; }
.table td { padding: 0.5rem; border-bottom: 1px solid #f0f0f0; }
.stats .stat-row { display: flex; gap: 1.5rem; margin-top: 0.5rem; flex-wrap: wrap; }
.stat { display: flex; flex-direction: column; gap: 0.15rem; min-width: 100px; }
.stat-value  { font-size: 1.8rem; font-weight: 700; color: #e94560; }
.stat-value.settled { color: #0d6efd; }
.stat-label  { font-size: 0.78rem; color: #888; text-transform: uppercase; letter-spacing: 0.03em; }
.skeleton-list { display: flex; flex-direction: column; gap: 0.75rem; padding: 0.5rem 0; }
.skeleton-row  { height: 2.5rem; border-radius: 8px; background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%); background-size: 200% 100%; animation: shimmer 1.4s ease-in-out infinite; }
@keyframes shimmer { 0% { background-position: -200% 0; } 100% { background-position: 200% 0; } }
.badge { padding: 0.2rem 0.6rem; border-radius: 9999px; font-size: 0.8rem; font-weight: 600; }
.badge-submitted { background: #fff3cd; color: #856404; }
.badge-approved  { background: #d4edda; color: #155724; }
.badge-rejected  { background: #f8d7da; color: #721c24; }
.badge-settled   { background: #cce5ff; color: #004085; }
</style>
