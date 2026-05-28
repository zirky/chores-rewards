<template>
  <div>
    <!-- Rate info -->
    <div class="card rate-card">
      <span v-if="rate">⚡ 1 CZK = {{ czk2sats(1) }} sats &nbsp;|&nbsp; BTC/CZK: {{ rate.btc_czk.toLocaleString('cs-CZ') }}</span>
      <span v-else class="loading">Načítám kurz...</span>
    </div>

    <!-- Pending completions -->
    <div class="card">
      <h2>⏳ Čeká na schválení ({{ pending.length }})</h2>
      <div v-if="pending.length === 0" class="empty">Všechno schváleno!</div>
      <table v-else class="table">
        <thead>
          <tr><th>Úkol</th><th>Odmena CZK</th><th>Sats</th><th>Akce</th></tr>
        </thead>
        <tbody>
          <tr v-for="c in pending" :key="c.id">
            <td>{{ taskName(c.task_id) }}</td>
            <td>{{ c.reward_czk }} CZK</td>
            <td>{{ rate ? czk2sats(c.reward_czk) : '?' }}</td>
            <td class="actions">
              <button class="btn btn-success" @click="startApprove(c)">Schválit</button>
              <button class="btn btn-danger" @click="startReject(c)">Zamítnout</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Settlement -->
    <div class="card">
      <h2>💸 Týdní výplata</h2>
      <p>Schválené odměny převedeny na Lightning voucher přes LNbits.</p>
      <div class="settlement-info" v-if="lastSettlement">
        <strong>Poslední výplata:</strong> {{ lastSettlement.total_sats }} sats
        &mdash; {{ formatDate(lastSettlement.settled_at) }}
        <div v-if="lastSettlement.voucher_url" class="voucher">
          <a :href="lastSettlement.voucher_url" target="_blank">🔗 Otevřít voucher</a>
        </div>
      </div>
      <button class="btn btn-primary" style="margin-top:1rem" @click="startSettle"
        :disabled="approved.length === 0">
        Vyplatit {{ approved.length }} schválených ({{ approvedSats }} sats)
      </button>
    </div>

    <!-- History -->
    <div class="card">
      <h2>📜 Historie</h2>
      <table class="table">
        <thead>
          <tr><th>Úkol</th><th>Stav</th><th>Odmena</th><th>Sats</th><th>Datum</th></tr>
        </thead>
        <tbody>
          <tr v-for="c in allCompletions" :key="c.id">
            <td>{{ taskName(c.task_id) }}</td>
            <td><span :class="'badge badge-' + c.status">{{ c.status }}</span></td>
            <td>{{ c.reward_czk ? c.reward_czk + ' CZK' : '-' }}</td>
            <td>{{ c.reward_sats || '-' }}</td>
            <td>{{ formatDate(c.created_at) }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- PIN Modal -->
    <PinModal
      v-if="modal.show"
      :title="modal.title"
      :message="modal.message"
      ref="pinModalRef"
      @confirm="onPinConfirm"
      @cancel="modal.show = false"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import PinModal from '../components/PinModal.vue'
import { getTasks, getCompletions, approveCompletion, rejectCompletion, getSettlements, createSettlement, getRate } from '../api.js'

const tasks = ref([])
const allCompletions = ref([])
const settlements = ref([])
const rate = ref(null)
const pinModalRef = ref(null)

const modal = ref({ show: false, title: '', message: '', action: null, target: null })

onMounted(async () => {
  await Promise.all([loadAll()])
})

async function loadAll() {
  const [t, c, s, r] = await Promise.all([getTasks(), getCompletions(), getSettlements(), getRate().catch(() => null)])
  tasks.value = t
  allCompletions.value = c
  settlements.value = s
  if (r) rate.value = r
}

const pending = computed(() => allCompletions.value.filter(c => c.status === 'pending'))
const approved = computed(() => allCompletions.value.filter(c => c.status === 'approved'))
const approvedSats = computed(() => approved.value.reduce((s, c) => s + (c.reward_sats || 0), 0))
const lastSettlement = computed(() => settlements.value[0] || null)

function taskName(id) {
  return tasks.value.find(t => t.id === id)?.name || '#' + id
}

function formatDate(dt) {
  return dt ? new Date(dt).toLocaleDateString('cs-CZ') : '-'
}

function czk2sats(czk) {
  if (!rate.value) return '?'
  return Math.round((czk / rate.value.btc_czk) * 1e8)
}

function startApprove(completion) {
  modal.value = {
    show: true,
    title: 'Schválit úkol',
    message: `Schválit "${taskName(completion.task_id)}" (${completion.reward_czk} CZK)?`,
    action: 'approve',
    target: completion
  }
}

function startReject(completion) {
  modal.value = {
    show: true,
    title: 'Zamítnout úkol',
    message: `Zamítnout "${taskName(completion.task_id)}"?`,
    action: 'reject',
    target: completion
  }
}

function startSettle() {
  modal.value = {
    show: true,
    title: 'Týdní výplata',
    message: `Vyplatit ${approved.value.length} splnených úkolů (${approvedSats.value} sats) přes LNbits?`,
    action: 'settle',
    target: null
  }
}

async function onPinConfirm(pin) {
  const { action, target } = modal.value
  try {
    if (action === 'approve') {
      await approveCompletion(target.id, pin)
    } else if (action === 'reject') {
      await rejectCompletion(target.id, pin)
    } else if (action === 'settle') {
      await createSettlement(pin)
    }
    modal.value.show = false
    await loadAll()
  } catch (e) {
    pinModalRef.value?.setError(e.message)
  }
}
</script>

<style scoped>
.rate-card { background: #1a1a2e; color: #ccc; font-size: 0.9rem; padding: 0.7rem 1.5rem; border-radius: 12px; margin-bottom: 1.5rem; }
.loading, .empty { color: #888; font-style: italic; padding: 1rem 0; }
.table { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
.table th { text-align: left; padding: 0.5rem; border-bottom: 2px solid #eee; color: #1a1a2e; }
.table td { padding: 0.5rem; border-bottom: 1px solid #f0f0f0; vertical-align: middle; }
.actions { display: flex; gap: 0.4rem; }
.settlement-info { margin-top: 0.75rem; color: #444; }
.voucher { margin-top: 0.5rem; }
.voucher a { color: #e94560; font-weight: 600; }
</style>
