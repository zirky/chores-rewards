<template>
  <div>
    <!-- Kurz -->
    <div class="card rate-card">
      <span v-if="rate">⚡ BTC/CZK: {{ rate.rate_czk_per_btc.toLocaleString('cs-CZ') }}</span>
      <span v-else class="muted">Načítám kurz...</span>
    </div>

    <!-- Čeká na schválení -->
    <div class="card">
      <h2>⏳ Čeká na schválení ({{ pending.length }})</h2>
      <div v-if="pending.length === 0" class="empty">Vše schváleno ✓</div>
      <table v-else class="table">
        <thead>
          <tr><th>Dítě</th><th>Úkol</th><th>Odměna</th><th>Akce</th></tr>
        </thead>
        <tbody>
          <tr v-for="c in pending" :key="c.id">
            <td>{{ childName(c.child_id) }}</td>
            <td>{{ c.task_title }}</td>
            <td>{{ c.reward_czk }} CZK</td>
            <td class="actions">
              <button class="btn btn-success" @click="startApprove(c)">✓ Schválit</button>
              <button class="btn btn-danger"  @click="startReject(c)">✕ Zamítnout</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Výplata per dítě -->
    <div class="card">
      <h2>💸 Výplata odměn</h2>
      <div v-if="activeChildren.length === 0" class="empty">Žádné aktivní děti.</div>
      <div v-for="child in activeChildren" :key="child.id" class="child-payout-row">
        <div class="child-info">
          <strong>{{ child.name }}</strong>
          <span class="muted" v-if="balances[child.id]">
            {{ balances[child.id].pending_count }} schválených ·
            {{ balances[child.id].total_sats }} sats ·
            {{ balances[child.id].total_czk }} CZK
          </span>
          <span class="muted" v-else>Načítám...</span>
        </div>
        <button
          class="btn btn-primary"
          :disabled="!balances[child.id] || balances[child.id].pending_count === 0 || paying[child.id]"
          @click="startPay(child)"
        >
          {{ paying[child.id] ? 'Odesílám...' : 'Vyplatit' }}
        </button>
      </div>
    </div>

    <!-- Historie výplat -->
    <div class="card" v-if="activeChildren.length > 0">
      <h2>📜 Historie výplat</h2>
      <div class="child-tabs" v-if="activeChildren.length > 1">
        <button
          v-for="child in activeChildren" :key="child.id"
          class="btn"
          :class="selectedChild?.id === child.id ? 'btn-primary' : 'btn-ghost'"
          @click="loadPayoutHistory(child)"
        >{{ child.name }}</button>
      </div>
      <div v-if="payoutHistory.length === 0" class="empty">Zatím žádné výplaty.</div>
      <table v-else class="table">
        <thead>
          <tr><th>Datum</th><th>Sats</th><th>CZK</th><th>Stav</th></tr>
        </thead>
        <tbody>
          <tr v-for="p in payoutHistory" :key="p.id">
            <td>{{ fmt(p.paid_at) }}</td>
            <td>{{ p.total_sats }}</td>
            <td>{{ p.total_czk }}</td>
            <td><span :class="'badge badge-' + p.status">{{ p.status }}</span></td>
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
import { ref, computed, onMounted, reactive } from 'vue'
import PinModal from '../components/PinModal.vue'
import {
  getPending, approveCompletion, rejectCompletion,
  getChildren, getBalance, payChild, getPayoutHistory, getRate, parentLogin
} from '../api.js'

const pending  = ref([])
const children = ref([])
const balances = reactive({})   // { [child_id]: PayoutResponse }
const paying   = reactive({})   // { [child_id]: bool }
const rate     = ref(null)
const payoutHistory = ref([])
const selectedChild = ref(null)
const pinModalRef = ref(null)
const modal = ref({ show: false, title: '', message: '', action: null, target: null })

const activeChildren = computed(() => children.value.filter(c => c.active))

onMounted(async () => {
  await loadAll()
  if (activeChildren.value.length > 0) {
    await loadPayoutHistory(activeChildren.value[0])
  }
})

async function loadAll() {
  const [p, ch, r] = await Promise.all([
    getPending(),
    getChildren(),
    getRate().catch(() => null)
  ])
  pending.value  = p
  children.value = ch
  if (r) rate.value = r
  for (const child of ch.filter(c => c.active)) {
    getBalance(child.id).then(b => { balances[child.id] = b }).catch(() => {})
  }
}

async function loadPayoutHistory(child) {
  selectedChild.value = child
  payoutHistory.value = await getPayoutHistory(child.id)
}

function childName(id) {
  return children.value.find(c => c.id === id)?.name || `#${id}`
}

function fmt(dt) {
  return dt ? new Date(dt).toLocaleDateString('cs-CZ') : '-'
}

// ── Akce ──────────────────────────────────────────────────────────────────────

function startApprove(c) {
  modal.value = {
    show: true, action: 'approve', target: c,
    title: 'Schválit úkol',
    message: `Schválit „${c.task_title}" pro ${childName(c.child_id)} (${c.reward_czk} CZK)?`
  }
}

function startReject(c) {
  modal.value = {
    show: true, action: 'reject', target: c,
    title: 'Zamítnout úkol',
    message: `Zamítnout „${c.task_title}" pro ${childName(c.child_id)}?`
  }
}

function startPay(child) {
  const bal = balances[child.id]
  modal.value = {
    show: true, action: 'pay', target: child,
    title: `Výplata – ${child.name}`,
    message: `Odeslat ${bal.total_sats} sats (${bal.total_czk} CZK) na Lightning adresu ${child.ln_address || '(voucher fallback)'}?`
  }
}

async function onPinConfirm(pin) {
  const { action, target } = modal.value
  try {
    await parentLogin(pin)
    if (action === 'approve') {
      await approveCompletion(target.id)
    } else if (action === 'reject') {
      await rejectCompletion(target.id)
    } else if (action === 'pay') {
      paying[target.id] = true
      await payChild(target.id)
      paying[target.id] = false
      await loadPayoutHistory(target)
    }
    modal.value.show = false
    await loadAll()
  } catch (e) {
    paying[modal.value.target?.id] = false
    pinModalRef.value?.setError(e.message)
  }
}
</script>

<style scoped>
.rate-card { background: #1a1a2e; color: #ccc; font-size: 0.9rem; padding: 0.7rem 1.5rem; border-radius: 12px; margin-bottom: 1.5rem; }
.muted { color: #888; font-style: italic; }
.empty { color: #888; font-style: italic; padding: 1rem 0; }
.table { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
.table th { text-align: left; padding: 0.5rem; border-bottom: 2px solid #eee; }
.table td { padding: 0.5rem; border-bottom: 1px solid #f0f0f0; vertical-align: middle; }
.actions { display: flex; gap: 0.4rem; }
.child-payout-row { display: flex; align-items: center; justify-content: space-between; padding: 0.75rem 0; border-bottom: 1px solid #f0f0f0; }
.child-payout-row:last-child { border-bottom: none; }
.child-info { display: flex; flex-direction: column; gap: 0.2rem; }
.child-tabs { display: flex; gap: 0.5rem; flex-wrap: wrap; margin-bottom: 1rem; }
.btn { padding: 0.4rem 1rem; border-radius: 8px; font-size: 0.9rem; cursor: pointer; border: none; }
.btn-primary { background: #e94560; color: #fff; }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-success { background: #2ecc71; color: #fff; }
.btn-danger  { background: #e74c3c; color: #fff; }
.btn-ghost   { background: #f0f0f0; color: #333; }
.badge { padding: 0.2rem 0.6rem; border-radius: 9999px; font-size: 0.8rem; }
.badge-paid   { background: #d4edda; color: #155724; }
.badge-open   { background: #fff3cd; color: #856404; }
.badge-failed { background: #f8d7da; color: #721c24; }
</style>
