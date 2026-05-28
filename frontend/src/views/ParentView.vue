<template>
  <div>
    <!-- Kurz -->
    <div class="card rate-card">
      <span v-if="rate">⚡ BTC/CZK: {{ rate.rate_czk_per_btc.toLocaleString('cs-CZ') }}</span>
      <span v-else class="muted">Načítám kurz…</span>
    </div>

    <!-- Čeká na schválení -->
    <div class="card">
      <h2>⏳ Čeká na schválení ({{ pending.length }})</h2>
      <div v-if="pending.length === 0" class="empty">Vše schváleno ✓</div>
      <table v-else class="table">
        <thead><tr><th>Dítě</th><th>Úkol</th><th>Odměna</th><th>Akce</th></tr></thead>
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
            {{ balances[child.id].pending_count }} schválených
            · {{ balances[child.id].total_sats }} sats
            · {{ balances[child.id].total_czk }} CZK
          </span>
          <span class="muted" v-else>Načítám…</span>
          <span class="addr" v-if="child.ln_address">⚡ {{ child.ln_address }}</span>
          <span class="addr voucher-label" v-else>📱 Voucher (QR) fallback</span>
        </div>
        <button
          class="btn btn-primary"
          :disabled="!balances[child.id] || balances[child.id].pending_count === 0 || paying[child.id]"
          @click="startPay(child)"
        >
          {{ paying[child.id] ? 'Odesílám…' : 'Vyplatit' }}
        </button>
      </div>
    </div>

    <!-- Historie výplat -->
    <div class="card" v-if="activeChildren.length > 0">
      <h2>📜 Historie výplat</h2>
      <div class="child-tabs" v-if="activeChildren.length > 1">
        <button
          v-for="child in activeChildren" :key="child.id"
          class="btn" :class="selectedChild?.id === child.id ? 'btn-primary' : 'btn-ghost'"
          @click="loadPayoutHistory(child)"
        >{{ child.name }}</button>
      </div>
      <div v-if="payoutHistory.length === 0" class="empty">Zatím žádné výplaty.</div>
      <table v-else class="table">
        <thead><tr><th>Datum</th><th>Sats</th><th>CZK</th><th>Metoda</th><th>Stav</th><th></th></tr></thead>
        <tbody>
          <tr v-for="p in payoutHistory" :key="p.id">
            <td>{{ fmt(p.paid_at || p.created_at) }}</td>
            <td>{{ p.total_sats }}</td>
            <td>{{ p.total_czk }}</td>
            <td>
              <span class="method-badge" :class="p.payout_method">
                {{ p.payout_method === 'ln_address' ? '⚡ LN' : '📱 QR' }}
              </span>
            </td>
            <td><span :class="'badge badge-' + p.status">{{ statusLabel(p.status) }}</span></td>
            <td class="actions">
              <!-- Status check pro LN platby -->
              <button
                v-if="p.payout_method === 'ln_address' && p.status === 'paid'"
                class="btn btn-ghost btn-sm"
                @click="checkStatus(p)"
                :disabled="checking[p.id]"
                title="Ověřit v LNbits"
              >↻</button>
              <!-- QR tlačítko pro vouchery -->
              <button
                v-if="p.payout_method === 'voucher'"
                class="btn btn-ghost btn-sm"
                @click="showVoucherQr(p)"
                :disabled="loadingQr[p.id]"
                title="Zobrazit QR kód"
              >{{ loadingQr[p.id] ? '…' : 'QR' }}</button>
            </td>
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

    <!-- Voucher QR Modal -->
    <div v-if="qrModal.show" class="overlay" @click.self="qrModal.show = false">
      <div class="qr-modal">
        <h3>📱 Voucher QR kód</h3>
        <p class="qr-hint">Dítě naskenuje QR kód svým Lightning peněženkou.</p>
        <img
          :src="'data:image/png;base64,' + qrModal.qr"
          alt="LNURL-withdraw QR"
          class="qr-img"
          width="260" height="260"
        />
        <p class="lnurl-str">{{ qrModal.lnurl }}</p>
        <button class="btn btn-primary" @click="qrModal.show = false">Zavřít</button>
      </div>
    </div>

    <!-- Status feedback toast -->
    <div v-if="toast.show" class="toast" :class="'toast-' + toast.type">
      {{ toast.msg }}
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, reactive } from 'vue'
import PinModal from '../components/PinModal.vue'
import {
  getPending, approveCompletion, rejectCompletion,
  getChildren, getBalance, payChild,
  getPayoutHistory, getPayoutStatus, getVoucherQr,
  getRate, parentLogin
} from '../api.js'

const pending       = ref([])
const children      = ref([])
const balances      = reactive({})
const paying        = reactive({})
const checking      = reactive({})    // { [payout_id]: bool }
const loadingQr     = reactive({})    // { [payout_id]: bool }
const rate          = ref(null)
const payoutHistory = ref([])
const selectedChild = ref(null)
const pinModalRef   = ref(null)
const modal         = ref({ show: false, title: '', message: '', action: null, target: null })
const qrModal       = ref({ show: false, qr: '', lnurl: '' })
const toast         = ref({ show: false, msg: '', type: 'ok' })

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
  return dt ? new Date(dt).toLocaleDateString('cs-CZ', { day: '2-digit', month: '2-digit', year: 'numeric' }) : '–'
}

function statusLabel(s) {
  return { open: 'Otevřeno', paid: 'Zaplaceno', failed: 'Chyba' }[s] || s
}

// ── Akce – PIN Modal ─────────────────────────────────────────────────────────

function startApprove(c) {
  modal.value = {
    show: true, action: 'approve', target: c,
    title: 'Schválit úkol',
    message: `Schválit „${c.task_title}“ pro ${childName(c.child_id)} (${c.reward_czk} CZK)?`
  }
}

function startReject(c) {
  modal.value = {
    show: true, action: 'reject', target: c,
    title: 'Zamítnout úkol',
    message: `Zamítnout „${c.task_title}“ pro ${childName(c.child_id)}?`
  }
}

function startPay(child) {
  const bal = balances[child.id]
  const dest = child.ln_address
    ? `Lightning adresu ${child.ln_address}`
    : 'LNURL-withdraw voucher (QR kód)'
  modal.value = {
    show: true, action: 'pay', target: child,
    title: `Výplata – ${child.name}`,
    message: `Odeslat ${bal.total_sats} sats (${bal.total_czk} CZK) na ${dest}?`
  }
}

async function onPinConfirm(pin) {
  const { action, target } = modal.value
  try {
    await parentLogin(pin)

    if (action === 'approve') {
      await approveCompletion(target.id)
      showToast('Schváleno ✓', 'ok')
    } else if (action === 'reject') {
      await rejectCompletion(target.id)
      showToast('Zamítnuto', 'warn')
    } else if (action === 'pay') {
      paying[target.id] = true
      const result = await payChild(target.id)
      paying[target.id] = false

      // Pokud je voucher – rovnou ukaž QR
      if (result.id && (!target.ln_address || target.payout_method === 'voucher')) {
        await _fetchAndShowQr(result.id)
      } else {
        showToast(`Odeslaño ⚡ ${result.total_sats} sats`, 'ok')
      }

      await loadPayoutHistory(target)
    }

    modal.value.show = false
    await loadAll()
  } catch (e) {
    paying[modal.value.target?.id] = false
    pinModalRef.value?.setError(e.message)
  }
}

// ── Status check ────────────────────────────────────────────────────────────

async function checkStatus(payout) {
  checking[payout.id] = true
  try {
    const res = await getPayoutStatus(payout.id)
    if (res.lnbits_confirmed === true) {
      showToast('✓ LNbits potvrzuje platbu', 'ok')
      // aktualizuj lokální historii
      const idx = payoutHistory.value.findIndex(p => p.id === payout.id)
      if (idx !== -1) payoutHistory.value[idx].status = res.status
    } else if (res.lnbits_confirmed === false) {
      showToast('⚠️ LNbits: platba zatím nezaplacena', 'warn')
    } else {
      showToast('LNbits nedostupné – zkuste znovu', 'warn')
    }
  } catch (e) {
    showToast(e.message, 'err')
  } finally {
    checking[payout.id] = false
  }
}

// ── Voucher QR ──────────────────────────────────────────────────────────────

async function showVoucherQr(payout) {
  loadingQr[payout.id] = true
  try {
    await _fetchAndShowQr(payout.id)
  } catch (e) {
    showToast(e.message, 'err')
  } finally {
    loadingQr[payout.id] = false
  }
}

async function _fetchAndShowQr(payoutId) {
  const data = await getVoucherQr(payoutId)
  qrModal.value = { show: true, qr: data.qr_png_base64, lnurl: data.lnurl }
}

// ── Toast ────────────────────────────────────────────────────────────────────

function showToast(msg, type = 'ok') {
  toast.value = { show: true, msg, type }
  setTimeout(() => { toast.value.show = false }, 3000)
}
</script>

<style scoped>
.rate-card { background: #1a1a2e; color: #ccc; font-size: 0.9rem; padding: 0.7rem 1.5rem; border-radius: 12px; margin-bottom: 1.5rem; }
.muted  { color: #888; font-style: italic; }
.empty  { color: #888; font-style: italic; padding: 1rem 0; }
.addr   { font-size: 0.8rem; color: #666; }
.voucher-label { color: #b07a00; }
.table  { width: 100%; border-collapse: collapse; font-size: 0.95rem; }
.table th { text-align: left; padding: 0.5rem; border-bottom: 2px solid #eee; }
.table td { padding: 0.5rem; border-bottom: 1px solid #f0f0f0; vertical-align: middle; }
.actions { display: flex; gap: 0.4rem; }
.child-payout-row { display: flex; align-items: center; justify-content: space-between; padding: 0.75rem 0; border-bottom: 1px solid #f0f0f0; }
.child-payout-row:last-child { border-bottom: none; }
.child-info { display: flex; flex-direction: column; gap: 0.2rem; }
.child-tabs  { display: flex; gap: 0.5rem; flex-wrap: wrap; margin-bottom: 1rem; }
.btn         { padding: 0.4rem 1rem; border-radius: 8px; font-size: 0.9rem; cursor: pointer; border: none; }
.btn-sm      { padding: 0.25rem 0.6rem; font-size: 0.8rem; }
.btn-primary { background: #e94560; color: #fff; }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-success { background: #2ecc71; color: #fff; }
.btn-danger  { background: #e74c3c; color: #fff; }
.btn-ghost   { background: #f0f0f0; color: #333; }
.badge { padding: 0.2rem 0.6rem; border-radius: 9999px; font-size: 0.8rem; }
.badge-paid   { background: #d4edda; color: #155724; }
.badge-open   { background: #fff3cd; color: #856404; }
.badge-failed { background: #f8d7da; color: #721c24; }
.method-badge { font-size: 0.8rem; padding: 0.15rem 0.5rem; border-radius: 6px; background: #f0f0f0; }
.method-badge.voucher { background: #fff3cd; color: #856404; }
/* QR Modal */
.overlay  { position: fixed; inset: 0; background: rgba(0,0,0,.55); display: flex; align-items: center; justify-content: center; z-index: 100; }
.qr-modal { background: #fff; border-radius: 16px; padding: 2rem; display: flex; flex-direction: column; align-items: center; gap: 1rem; max-width: 320px; width: 90%; }
.qr-modal h3 { margin: 0; font-size: 1.2rem; }
.qr-hint { font-size: 0.85rem; color: #666; text-align: center; margin: 0; }
.qr-img  { border-radius: 8px; border: 1px solid #eee; }
.lnurl-str { font-size: 0.65rem; color: #aaa; word-break: break-all; text-align: center; max-width: 280px; }
/* Toast */
.toast { position: fixed; bottom: 1.5rem; left: 50%; transform: translateX(-50%); padding: 0.6rem 1.4rem; border-radius: 9999px; font-size: 0.9rem; font-weight: 500; z-index: 200; animation: fadein .2s ease; }
.toast-ok   { background: #d4edda; color: #155724; }
.toast-warn { background: #fff3cd; color: #856404; }
.toast-err  { background: #f8d7da; color: #721c24; }
@keyframes fadein { from { opacity: 0; transform: translateX(-50%) translateY(8px); } to { opacity: 1; transform: translateX(-50%) translateY(0); } }
</style>
