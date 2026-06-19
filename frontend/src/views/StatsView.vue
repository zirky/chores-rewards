<template>
  <div>
    <!-- Selekce dítěte (pokud předáno víc dětí) -->
    <div v-if="children.length > 1" class="card child-selector">
      <label class="selector-label">📊 Statistiky pro:</label>
      <div class="selector-buttons">
        <button
          v-for="c in children"
          :key="c.id"
          class="btn child-btn"
          :class="{ active: activeChildId === c.id }"
          @click="selectChild(c.id)"
        >
          {{ c.name }}
        </button>
      </div>
    </div>

    <div v-if="!activeChildId" class="card muted-center">👆 Vyber dítě.</div>

    <template v-else>
      <!-- Summary karty -->
      <div v-if="summary" class="summary-grid">
        <div class="stat-card">
          <div class="stat-label">Tento měsíc</div>
          <div class="stat-value">{{ fmt(summary.this_month?.czk) }} Kč</div>
          <div class="stat-sub">{{ summary.this_month?.count ?? 0 }} úkolů</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Celkem za vše</div>
          <div class="stat-value">{{ fmt(summary.overall?.total_czk) }} Kč</div>
          <div class="stat-sub">{{ summary.overall?.total_completions ?? 0 }} úkolů</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Průměr / úkol</div>
          <div class="stat-value">{{ fmt(summary.overall?.avg_czk_per_task) }} Kč</div>
          <div class="stat-sub">od {{ summary.overall?.first_completion ?? '—' }}</div>
        </div>
      </div>

      <!-- Volba období -->
      <div class="card">
        <div class="card-header">
          <h2>Graf výdělků</h2>
          <div class="period-tabs">
            <button
              v-for="p in periods"
              :key="p.value"
              :class="{ active: period === p.value }"
              @click="setPeriod(p.value)"
            >
              {{ p.label }}
            </button>
          </div>
        </div>

        <div v-if="loading" class="chart-placeholder muted-center">Načítám…</div>
        <div v-else-if="chartData.length === 0" class="chart-placeholder muted-center">
          📂 Žádná data pro toto období.
        </div>
        <div v-else class="chart-wrap">
          <div class="chart-bars">
            <div
              v-for="(item, i) in chartData"
              :key="i"
              class="bar-col"
              :title="`${item.label}: ${fmt(item.total_czk)} Kč (${item.count} úkolů)`"
            >
              <div class="bar-value">{{ fmt(item.total_czk) }}</div>
              <div
                class="bar"
                :style="{ height: barHeight(item.total_czk) + 'px' }"
              ></div>
              <div class="bar-label">{{ shortLabel(item.label) }}</div>
            </div>
          </div>
        </div>

        <!-- Tabulka pod grafem -->
        <div v-if="chartData.length > 0" class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Období</th>
                <th class="right">Kč</th>
                <th class="right">Úkoly</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(item, i) in [...chartData].reverse()" :key="i">
                <td>{{ item.label }}</td>
                <td class="right"><strong>{{ fmt(item.total_czk) }}</strong></td>
                <td class="right">{{ item.count }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { getEarnings, getStatsSummary, getStatsOverview } from '../api.js'

const props = defineProps({
  children: { type: Array, default: () => [] },
  initialChildId: { type: Number, default: null },
})

const activeChildId = ref(props.initialChildId)
const period        = ref('current_month')
const chartData     = ref([])
const summary       = ref(null)
const loading       = ref(false)

const periods = [
  { value: 'week',          label: '7 dní' },
  { value: 'month',         label: '30 dní' },
  { value: 'current_month', label: '12 měsíců' },
  { value: 'all',           label: 'Vše' },
]

function fmt(val) {
  if (val == null) return '0'
  return Number(val).toLocaleString('cs-CZ', { minimumFractionDigits: 0, maximumFractionDigits: 0 })
}

function shortLabel(label) {
  if (!label) return ''
  // YYYY-MM → měsíc/rok
  if (/^\d{4}-\d{2}$/.test(label)) {
    const [y, m] = label.split('-')
    const names = ['Led','\u00dano','Bře','Dub','Kvě','\u010cvn','\u010cvl','Srp','Zá\u0159','Říj','Lis','Pro']
    return `${names[parseInt(m) - 1]} ${y.slice(2)}`
  }
  // YYYY-MM-DD → DD.MM
  if (/^\d{4}-\d{2}-\d{2}$/.test(label)) {
    const [, m, d] = label.split('-')
    return `${parseInt(d)}.${parseInt(m)}.`
  }
  return label
}

function barHeight(czk) {
  const max = Math.max(...chartData.value.map(d => d.total_czk || 0))
  if (!max) return 4
  return Math.max(4, Math.round((czk / max) * 160))
}

async function loadData() {
  if (!activeChildId.value) return
  loading.value = true
  try {
    const res = await getEarnings(activeChildId.value, period.value)
    chartData.value = res.data ?? res
  } catch (e) {
    chartData.value = []
  } finally {
    loading.value = false
  }
}

async function loadSummary() {
  if (!activeChildId.value) return
  try {
    summary.value = await getStatsSummary(activeChildId.value)
  } catch { summary.value = null }
}

function selectChild(id) {
  activeChildId.value = id
}

function setPeriod(p) {
  period.value = p
}

watch(activeChildId, () => {
  loadData()
  loadSummary()
})

watch(period, loadData)

onMounted(() => {
  if (activeChildId.value) {
    loadData()
    loadSummary()
  }
})
</script>

<style scoped>
.child-selector { display: flex; align-items: center; gap: 1rem; flex-wrap: wrap; padding: 1rem 1.5rem; }
.selector-label { font-weight: 600; color: #1a1a2e; white-space: nowrap; }
.selector-buttons { display: flex; gap: 0.5rem; flex-wrap: wrap; }
.child-btn {
  background: #f0f2f5;
  border: 2px solid transparent;
  color: #333;
  padding: 0.4rem 1.2rem;
  border-radius: 20px;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s;
}
.child-btn.active, .child-btn:hover {
  background: #e94560;
  color: white;
  border-color: #e94560;
}

/* Summary grid */
.summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 1rem;
  margin-bottom: 1.5rem;
}
.stat-card {
  background: white;
  border-radius: 12px;
  padding: 1.2rem 1.5rem;
  box-shadow: 0 2px 8px rgba(0,0,0,0.08);
  text-align: center;
}
.stat-label { font-size: 0.8rem; color: #888; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 0.4rem; }
.stat-value { font-size: 1.8rem; font-weight: 700; color: #1a1a2e; line-height: 1.1; }
.stat-sub   { font-size: 0.85rem; color: #888; margin-top: 0.3rem; }

/* Card header */
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
  margin-bottom: 1.5rem;
}
.period-tabs { display: flex; gap: 0.4rem; }
.period-tabs button {
  background: #f0f2f5;
  border: none;
  padding: 0.35rem 0.85rem;
  border-radius: 20px;
  font-size: 0.85rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s;
  color: #555;
}
.period-tabs button.active,
.period-tabs button:hover {
  background: #1a1a2e;
  color: white;
}

/* Graf */
.chart-wrap { overflow-x: auto; padding-bottom: 0.5rem; }
.chart-placeholder { padding: 3rem 0; }
.chart-bars {
  display: flex;
  align-items: flex-end;
  gap: 6px;
  min-height: 200px;
  padding: 0.5rem 0 0;
}
.bar-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex: 1;
  min-width: 28px;
  max-width: 60px;
  cursor: default;
}
.bar-value {
  font-size: 0.65rem;
  color: #888;
  margin-bottom: 3px;
  white-space: nowrap;
}
.bar {
  width: 100%;
  background: #e94560;
  border-radius: 4px 4px 0 0;
  transition: height 0.3s ease;
  min-height: 4px;
}
.bar-col:hover .bar { background: #1a1a2e; }
.bar-label {
  font-size: 0.65rem;
  color: #888;
  margin-top: 4px;
  text-align: center;
  white-space: nowrap;
}

/* Tabulka */
.table-wrap {
  margin-top: 1.5rem;
  border-top: 1px solid #eee;
  padding-top: 1rem;
  max-height: 240px;
  overflow-y: auto;
}
table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
th, td { padding: 0.5rem 0.75rem; text-align: left; border-bottom: 1px solid #f0f0f0; }
th { color: #888; font-weight: 600; font-size: 0.8rem; text-transform: uppercase; }
.right { text-align: right; }

.muted-center { text-align: center; color: #888; font-style: italic; }
</style>
