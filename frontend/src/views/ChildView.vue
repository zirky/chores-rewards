<template>
  <div>
    <div class="card">
      <h2>📝 Moje úkoly</h2>
      <div v-if="loading" class="muted">Načítám...</div>
      <div v-else-if="tasks.length === 0" class="empty">Zatím žádné úkoly.</div>
      <ChoreList v-else :tasks="tasks" :childId="childId" @submitted="loadHistory" />
    </div>

    <div class="card">
      <h2>📊 Můj postup</h2>
      <div v-if="history.length === 0" class="empty">Zatím žádné záznamy.</div>
      <table v-else class="table">
        <thead>
          <tr><th>Úkol</th><th>Stav</th><th>Odměna</th><th>Datum</th></tr>
        </thead>
        <tbody>
          <tr v-for="c in history" :key="c.id">
            <td>{{ c.task_title }}</td>
            <td><span :class="'badge badge-' + c.status">{{ statusLabel(c.status) }}</span></td>
            <td>{{ c.reward_czk ? c.reward_czk + ' CZK' : '-' }}</td>
            <td>{{ fmt(c.submitted_at) }}</td>
          </tr>
        </tbody>
      </table>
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
          <span class="stat-label">Sats ke sbíru</span>
        </div>
        <div class="stat">
          <span class="stat-value">{{ approvedCzk }} CZK</span>
          <span class="stat-label">Schváleno (nevyplaceno)</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import ChoreList from '../components/ChoreList.vue'
import { getTasks, getHistory } from '../api.js'

const props = defineProps({ childId: { type: Number, required: true } })

const tasks   = ref([])
const history = ref([])
const loading = ref(true)

onMounted(async () => {
  await Promise.all([loadTasks(), loadHistory()])
  loading.value = false
})

async function loadTasks() {
  tasks.value = await getTasks()
}

async function loadHistory() {
  history.value = await getHistory(props.childId)
}

function fmt(dt) {
  return dt ? new Date(dt).toLocaleDateString('cs-CZ') : '-'
}

function statusLabel(s) {
  return { submitted: 'Čeká', approved: 'Schváleno', rejected: 'Zamítnuto', settled: 'Vyplaceno' }[s] || s
}

const pendingCount = computed(() =>
  history.value.filter(c => c.status === 'submitted').length
)

const approvedSats = computed(() =>
  history.value
    .filter(c => c.status === 'approved')
    .reduce((s, c) => s + (c.reward_sats || 0), 0)
)

const approvedCzk = computed(() =>
  history.value
    .filter(c => c.status === 'approved')
    .reduce((s, c) => s + (c.reward_czk || 0), 0)
    .toFixed(2)
)
</script>

<style scoped>
.muted, .empty { color: #888; font-style: italic; padding: 1rem 0; }
.table { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
.table th { text-align: left; padding: 0.5rem; border-bottom: 2px solid #eee; }
.table td { padding: 0.5rem; border-bottom: 1px solid #f0f0f0; }
.stats .stat-row { display: flex; gap: 2rem; margin-top: 0.5rem; flex-wrap: wrap; }
.stat { display: flex; flex-direction: column; }
.stat-value { font-size: 1.8rem; font-weight: 700; color: #e94560; }
.stat-label  { font-size: 0.8rem; color: #888; }
.badge { padding: 0.2rem 0.6rem; border-radius: 9999px; font-size: 0.8rem; }
.badge-submitted { background: #fff3cd; color: #856404; }
.badge-approved  { background: #d4edda; color: #155724; }
.badge-rejected  { background: #f8d7da; color: #721c24; }
.badge-settled   { background: #cce5ff; color: #004085; }
</style>
