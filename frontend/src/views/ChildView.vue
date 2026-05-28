<template>
  <div>
    <div class="card">
      <h2>📝 Moje úkoly</h2>
      <div v-if="loading" class="loading">Načítám...</div>
      <div v-else-if="tasks.length === 0" class="empty">Zatím žádné úkoly.</div>
      <ChoreList v-else :tasks="tasks" @submitted="loadCompletions" />
    </div>

    <div class="card">
      <h2>📊 Můj postup</h2>
      <div v-if="completions.length === 0" class="empty">Zatím žádné záznamy.</div>
      <table v-else class="table">
        <thead>
          <tr><th>Úkol</th><th>Stav</th><th>Odmena</th><th>Datum</th></tr>
        </thead>
        <tbody>
          <tr v-for="c in completions" :key="c.id">
            <td>{{ taskName(c.task_id) }}</td>
            <td><span :class="'badge badge-' + c.status">{{ c.status }}</span></td>
            <td>{{ c.reward_czk ? c.reward_czk + ' CZK' : '-' }}</td>
            <td>{{ formatDate(c.created_at) }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="card stats">
      <h2>⚡ Mé saty</h2>
      <div class="stat-row">
        <div class="stat">
          <span class="stat-value">{{ pendingCount }}</span>
          <span class="stat-label">Ceká na schválení</span>
        </div>
        <div class="stat">
          <span class="stat-value">{{ approvedCzk }} CZK</span>
          <span class="stat-label">Schváleno (tento týden)</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import ChoreList from '../components/ChoreList.vue'
import { getTasks, getCompletions } from '../api.js'

const tasks = ref([])
const completions = ref([])
const loading = ref(true)

onMounted(async () => {
  await Promise.all([loadTasks(), loadCompletions()])
  loading.value = false
})

async function loadTasks() {
  tasks.value = await getTasks()
}

async function loadCompletions() {
  completions.value = await getCompletions()
}

function taskName(id) {
  return tasks.value.find(t => t.id === id)?.name || '#' + id
}

function formatDate(dt) {
  return new Date(dt).toLocaleDateString('cs-CZ')
}

const pendingCount = computed(() =>
  completions.value.filter(c => c.status === 'pending').length
)

const approvedCzk = computed(() =>
  completions.value
    .filter(c => c.status === 'approved')
    .reduce((s, c) => s + (c.reward_czk || 0), 0)
)
</script>

<style scoped>
.loading, .empty { color: #888; font-style: italic; padding: 1rem 0; }
.table { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
.table th { text-align: left; padding: 0.5rem; border-bottom: 2px solid #eee; color: #1a1a2e; }
.table td { padding: 0.5rem; border-bottom: 1px solid #f0f0f0; }
.stats .stat-row { display: flex; gap: 2rem; margin-top: 0.5rem; }
.stat { display: flex; flex-direction: column; }
.stat-value { font-size: 1.8rem; font-weight: 700; color: #e94560; }
.stat-label { font-size: 0.8rem; color: #888; }
</style>
