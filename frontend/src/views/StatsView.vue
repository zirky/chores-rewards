<template>
  <div>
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
      <div class="stats-layout">
        <!-- LEVÝ SLOUPEC -->
        <div class="stats-left">
          <div v-if="periodStats" class="summary-stack">
            <div class="stat-card" v-for="(s, i) in periodStats" :key="i">
              <div class="stat-label">{{ s.label }}</div>
              <div class="stat-value">{{ fmtVal(s.value, s.decimals) }} Kč</div>
              <div class="stat-sub">{{ s.sub }}</div>
            </div>
          </div>

          <div class="card table-card" v-if="chartData.length > 0">
            <h3 class="table-title">Detail období</h3>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr><th>Období</th><th class="right">Kč</th><th class="right">Úkoly</th></tr>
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
        </div>

        <!-- PRAVÝ SLOUPEC -->
        <div class="stats-right">
          <div class="card chart-card">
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
            <div v-else-if="chartData.length === 0" class="chart-placeholder muted-center">📂 Žádná data pro toto období.</div>
            <div v-else class="chart-wrap">
              <div class="chart-bars">
                <div
                  v-for="(item, i) in chartData"
                  :key="i"
                  class="bar-col"
                  :title="`${item.label}: ${fmt(item.total_czk)} Kč (${item.count} úkolů)`"
                >
                  <div class="bar-value">{{ fmt(item.total_czk) }}</div>
                  <div class="bar" :style="{ height: barHeight(item.total_czk) + 'px' }"></div>
                  <div class="bar-label">{{ shortLabel(item.label) }}</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { getEarnings } from '../api.js'

const props = defineProps({
  children:       { type: Array,  default: () => [] },
  initialChildId: { type: Number, default: null },
})

const activeChildId = ref(props.initialChildId)
const period        = ref('current_month')
const chartData     = ref([])
const loading       = ref(false)

const periods = [
  { value: 'week',          label: '7 dní' },
  { value: 'month',         label: '30 dní' },
  { value: 'current_month', label: '12 měs.' },
  { value: 'all',           label: 'Vše' },
]

const periodStats = computed(() => {
  if (!chartData.value.length) return null
  const data = chartData.value
  const totalCzk   = data.reduce((s, d) => s + (d.total_czk || 0), 0)
  const totalCount = data.reduce((s, d) => s + (d.count    || 0), 0)
  const best       = [...data].sort((a, b) => b.total_czk - a.total_czk)[0]
  const avgPerTask = totalCount ? +(totalCzk / totalCount).toFixed(2) : 0

  if (period.value === 'week') {
    return [
      { label: 'Posledních 7 dní', value: totalCzk,                   sub: `${totalCount} úkolů`, decimals: 0 },
      { label: 'Průměr / den',     value: +(totalCzk / 7).toFixed(2),  sub: 'za 7 dní',           decimals: 2 },
      { label: 'Průměr / úkol',    value: avgPerTask,                  sub: `${totalCount} úkolů celkem`, decimals: 2 },
    ]
  }
  if (period.value === 'month') {
    return [
      { label: 'Posledních 30 dní', value: totalCzk,                    sub: `${totalCount} úkolů`, decimals: 0 },
      { label: 'Průměr / den',      value: +(totalCzk / 30).toFixed(2), sub: 'za 30 dní',          decimals: 2 },
      { label: 'Průměr / úkol',     value: avgPerTask,                  sub: `${totalCount} úkolů celkem`, decimals: 2 },
    ]
  }
  if (period.value === 'current_month') {
    return [
      { label: 'Posledních 12 měsíců', value: totalCzk,                      sub: `${totalCount} úkolů`, decimals: 0 },
      { label: 'Průměr / den',           value: +(totalCzk / 365).toFixed(2), sub: 'za 365 dní',        decimals: 2 },
      { label: 'Průměr / úkol',          value: avgPerTask,                   sub: `${totalCount} úkolů celkem`, decimals: 2 },
    ]
  }
  // all
  return [
    { label: 'Celkem za vše',  value: totalCzk,              sub: `${totalCount} úkolů`,       decimals: 0 },
    { label: 'Nejlepší měsíc', value: best?.total_czk ?? 0, sub: best ? shortLabel(best.label) : '—', decimals: 0 },
    { label: 'Průměr / úkol',  value: avgPerTask,            sub: totalCount ? `z ${totalCount} úkolů` : '', decimals: 2 },
  ]
})

// fmt bez desetinných míst (pro tabulku a graf)
function fmt(val) {
  if (val == null) return '0'
  return Number(val).toLocaleString('cs-CZ', { minimumFractionDigits: 0, maximumFractionDigits: 0 })
}
// fmtVal s volitelnou přesností pro karty
function fmtVal(val, decimals = 0) {
  if (val == null) return '0'
  return Number(val).toLocaleString('cs-CZ', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })
}

function shortLabel(label) {
  if (!label) return ''
  if (/^\d{4}-\d{2}$/.test(label)) {
    const [y, m] = label.split('-')
    const names = ['Led','Úno','Bře','Dub','Kvě','Čvn','Čvl','Srp','Zář','Říj','Lis','Pro']
    return `${names[parseInt(m) - 1]} ${y.slice(2)}`
  }
  if (/^\d{4}-\d{2}-\d{2}$/.test(label)) {
    const [, m, d] = label.split('-')
    return `${parseInt(d)}.${parseInt(m)}.`
  }
  return label
}
function barHeight(czk) {
  const max = Math.max(...chartData.value.map(d => d.total_czk || 0))
  if (!max) return 4
  return Math.max(4, Math.round((czk / max) * 200))
}
async function loadData() {
  if (!activeChildId.value) return
  loading.value = true
  try {
    const res = await getEarnings(activeChildId.value, period.value)
    chartData.value = res.data ?? res
  } catch { chartData.value = [] }
  finally { loading.value = false }
}
function selectChild(id) { activeChildId.value = id }
function setPeriod(p)    { period.value = p }

watch(activeChildId, loadData)
watch(period, loadData)
onMounted(() => { if (activeChildId.value) loadData() })
</script>

<style scoped>
.child-selector { display: flex; align-items: center; gap: 1rem; flex-wrap: wrap; padding: 1rem 1.5rem; }
.selector-label { font-weight: 600; color: var(--text); white-space: nowrap; }
.selector-buttons { display: flex; gap: 0.5rem; flex-wrap: wrap; }
.child-btn {
  background: var(--surface-2);
  border: 2px solid transparent;
  color: var(--text);
  padding: 0.4rem 1.2rem;
  border-radius: 20px;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s;
}
.child-btn.active, .child-btn:hover {
  background: var(--accent);
  color: #fff;
  border-color: var(--accent);
}

.stats-layout {
  display: grid;
  grid-template-columns: 300px 1fr;
  gap: 1.25rem;
  align-items: start;
}
@media (max-width: 768px) {
  .stats-layout { grid-template-columns: 1fr; }
}
.stats-left  { display: flex; flex-direction: column; gap: 1rem; }
.summary-stack { display: flex; flex-direction: column; gap: 0.75rem; }

.stat-card {
  background: var(--surface);
  border-radius: 12px;
  padding: 1rem 1.25rem;
  box-shadow: var(--shadow);
  border: 1px solid var(--border);
  transition: box-shadow 0.2s;
}
.stat-label { font-size: 0.75rem; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 0.3rem; }
.stat-value { font-size: 1.6rem; font-weight: 700; color: var(--text); line-height: 1.1; }
.stat-sub   { font-size: 0.8rem; color: var(--text-muted); margin-top: 0.25rem; }

.table-card  { padding: 1rem 1.25rem; }
.table-title { font-size: 0.85rem; font-weight: 700; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 0.75rem; }
.table-wrap  { max-height: 280px; overflow-y: auto; }
table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
th, td { padding: 0.4rem 0.5rem; text-align: left; border-bottom: 1px solid var(--table-row-sep); color: var(--text); }
th { color: var(--text-muted); font-weight: 600; font-size: 0.75rem; text-transform: uppercase; }
.right { text-align: right; }

.stats-right { position: sticky; top: 1rem; }
.chart-card  { height: 100%; }
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
  margin-bottom: 1.25rem;
}
.period-tabs { display: flex; gap: 0.4rem; }
.period-tabs button {
  background: var(--surface-2);
  border: 1px solid var(--border);
  padding: 0.3rem 0.75rem;
  border-radius: 20px;
  font-size: 0.8rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s;
  color: var(--text-muted);
}
.period-tabs button.active,
.period-tabs button:hover {
  background: var(--navy);
  color: var(--navy-text);
  border-color: var(--navy);
}

.chart-wrap { overflow-x: auto; padding-bottom: 0.5rem; }
.chart-placeholder { padding: 3rem 0; }
.chart-bars {
  display: flex;
  align-items: flex-end;
  gap: 5px;
  min-height: 240px;
  padding: 0.5rem 0 0;
}
.bar-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex: 1;
  min-width: 24px;
  max-width: 56px;
  cursor: default;
}
.bar-value { font-size: 0.6rem; color: var(--text-faint); margin-bottom: 3px; white-space: nowrap; }
.bar {
  width: 100%;
  background: var(--accent);
  border-radius: 4px 4px 0 0;
  transition: height 0.3s ease;
  min-height: 4px;
}
.bar-col:hover .bar { background: var(--navy); }
.bar-label { font-size: 0.6rem; color: var(--text-faint); margin-top: 4px; text-align: center; white-space: nowrap; }

.btn { padding: 0.4rem 1rem; border-radius: 8px; font-size: 0.9rem; cursor: pointer; border: none; font-weight: 600; }
.muted-center { text-align: center; color: var(--text-muted); font-style: italic; }
</style>
