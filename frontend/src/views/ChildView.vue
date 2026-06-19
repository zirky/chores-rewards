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

    <div class="card">
      <h2>📝 Moje úkoly</h2>
      <div v-if="loading" class="skeleton-list">
        <div v-for="i in 3" :key="i" class="skeleton-row"></div>
      </div>
      <div v-else-if="tasks.length === 0" class="empty-state">
        <span class="empty-icon">📭</span>
        <p>Rodič zatím nepřidal žádné úkoly.</p>
      </div>
      <ChoreList v-else :tasks="tasks" :childId="childId" @submitted="loadHistory" />
    </div>

    <div class="card stats">
      <h2>⚡ Mé saty</h2>
      <div class="stat-row">
        <div class="stat">
          <span class="stat-value">{{ pendingCount }}</span>
          <span class="stat-label">Čeká na schválení</span>
        </div>
        <div class="stat">
          <span class="stat-value">{{ approvedSats }}</span>
          <span class="stat-label">Sats ke proplacení</span>
        </div>
        <div class="stat">
          <span class="stat-value">{{ approvedCzk }} Kč</span>
          <span class="stat-label">Schváleno (nevyplaceno)</span>
        </div>
        <div class="stat">
          <span class="stat-value settled">{{ settledSats }}</span>
          <span class="stat-label">Celkem vyplaceno (sats)</span>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="chart-header">
        <h2>📈 Výdělky</h2>
        <div class="period-toggle">
          <button :class="['btn-period', earningsPeriod === 'week'          ? 'active' : '']" @click="switchPeriod('week')">7 dní</button>
          <button :class="['btn-period', earningsPeriod === 'month'         ? 'active' : '']" @click="switchPeriod('month')">30 dní</button>
          <button :class="['btn-period', earningsPeriod === 'current_month' ? 'active' : '']" @click="switchPeriod('current_month')">Měsíce</button>
          <button :class="['btn-period', earningsPeriod === 'all'           ? 'active' : '']" @click="switchPeriod('all')">Vše</button>
        </div>
      </div>
      <div v-if="earningsLoading" class="muted">Načítám graf…</div>
      <div v-else-if="earnings.length === 0" class="empty-state">
        <span class="empty-icon">📊</span>
        <p>Zatím žádné schválené výdělky.</p>
      </div>
      <div v-else class="chart-wrap">
        <canvas ref="chartCanvas"></canvas>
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
          <thead>
            <tr><th>Úkol</th><th>Stav</th><th>Odměna</th><th>Datum</th></tr>
          </thead>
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
import { ref, computed, onMounted, nextTick } from 'vue'
import ChoreList from '../components/ChoreList.vue'
import { getTasks, getHistory, getRate, getEarnings } from '../api.js'

const MONTH_NAMES = ['Led','Úno','Bře','Dub','Kvě','Čvn','Čvc','Srp','Zář','Říj','Lis','Pro']

const props = defineProps({
  childId:   { type: Number, required: true },
  childName: { type: String, default: 'tebe' }
})

const tasks           = ref([])
const history         = ref([])
const earnings        = ref([])
const loading         = ref(true)
const historyLoading  = ref(false)
const earningsLoading = ref(false)
const earningsPeriod  = ref('all')
const rate            = ref(null)
const chartCanvas     = ref(null)
let chartInstance     = null

onMounted(async () => {
  await Promise.all([loadTasks(), loadHistory(), loadRate(), loadEarnings()])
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

async function loadEarnings() {
  earningsLoading.value = true
  try {
    earnings.value = await getEarnings(props.childId, earningsPeriod.value)
  } catch {}
  finally {
    earningsLoading.value = false
    await nextTick()
    await nextTick()
    renderChart()
  }
}

async function switchPeriod(p) {
  earningsPeriod.value = p
  await loadEarnings()
}

function formatLabel(r) {
  if (earningsPeriod.value === 'current_month') {
    // r.month = 'YYYY-MM'
    const [year, month] = r.month.split('-')
    return MONTH_NAMES[parseInt(month) - 1] + ' ' + year
  }
  const d = new Date(r.day)
  return d.toLocaleDateString('cs-CZ', { day: '2-digit', month: '2-digit' })
}

function renderChart() {
  if (!chartCanvas.value || earnings.value.length === 0) return
  if (chartInstance) { chartInstance.destroy(); chartInstance = null }

  const labels = earnings.value.map(r => formatLabel(r))
  const data   = earnings.value.map(r => Number(r.total_czk) || 0)

  chartInstance = new window.Chart(chartCanvas.value, {
    type: 'bar',
    data: {
      labels,
      datasets: [{
        label: 'Výdělky (Kč)',
        data,
        backgroundColor: 'rgba(233, 69, 96, 0.7)',
        borderColor: '#e94560',
        borderWidth: 1,
        borderRadius: 6,
      }]
    },
    options: {
      responsive: true,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: ctx => ` ${ctx.parsed.y} Kč` } }
      },
      scales: {
        y: { beginAtZero: true, ticks: { callback: v => v + ' Kč' } }
      }
    }
  })
}

function fmt(dt) {
  return dt ? new Date(dt).toLocaleDateString('cs-CZ') : '–'
}

function statusLabel(s) {
  return { submitted: 'Čeká', approved: 'Schváleno', rejected: 'Zamítnuto', settled: 'Vyplaceno' }[s] || s
}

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
.rate-card {
  background: #1a1a2e; color: #ccc; font-size: 0.9rem;
  padding: 0.7rem 1.5rem; border-radius: 12px; margin-bottom: 1.5rem;
  display: flex; align-items: center;
}
.rate-values { display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; }
.rate-sep { color: #555; }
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
.skeleton-row  {
  height: 2.5rem; border-radius: 8px;
  background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%);
  background-size: 200% 100%; animation: shimmer 1.4s ease-in-out infinite;
}
@keyframes shimmer {
  0%   { background-position: -200% 0; }
  100% { background-position:  200% 0; }
}
.badge { padding: 0.2rem 0.6rem; border-radius: 9999px; font-size: 0.8rem; font-weight: 600; }
.badge-submitted { background: #fff3cd; color: #856404; }
.badge-approved  { background: #d4edda; color: #155724; }
.badge-rejected  { background: #f8d7da; color: #721c24; }
.badge-settled   { background: #cce5ff; color: #004085; }
.chart-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.75rem; }
.chart-header h2 { margin: 0; }
.period-toggle { display: flex; gap: 0.4rem; flex-wrap: wrap; }
.btn-period {
  padding: 0.25rem 0.75rem; border-radius: 9999px;
  border: 2px solid #e94560; background: transparent; color: #e94560;
  font-size: 0.82rem; font-weight: 600; cursor: pointer;
  transition: background .15s, color .15s;
}
.btn-period.active { background: #e94560; color: #fff; }
.chart-wrap { position: relative; max-height: 260px; }
.chart-wrap canvas { max-height: 260px; }
</style>
