<template>
  <div>
    <!-- PROFIL HEADER s level counts badge -->
    <div class="card child-header">
      <div class="child-header-main">
        <div>
          <h2>👋 Ahoj, {{ childName }}!</h2>
          <p class="subtitle">Splň úkoly a vydělávej saty ⚡</p>
        </div>

        <div
          class="level-counts-badge"
          v-if="levelCounts && levelCounts.length"
        >
          <div class="lcb-title">MAX. DOSAŽENÁ ÚROVEŇ</div>

          <div class="lcb-chips">
            <template
              v-for="(lvl, i) in levelCounts"
              :key="lvl.label"
            >
              <span
                class="lcb-chip"
                :class="
                  lvl.count > 0
                    ? 'lcb-chip--active'
                    : 'lcb-chip--empty'
                "
              >
                {{ lvl.label }}
                {{ lvl.count > 0 ? lvl.count + '×' : '–' }}
              </span>

              <span
                v-if="i < levelCounts.length - 1"
                class="lcb-sep"
              >
                |
              </span>
            </template>
          </div>
        </div>
      </div>
    </div>

    <div class="card rate-card">
      <span
        v-if="rate"
        class="rate-values"
      >
        ⚡ BTC/CZK:
        {{ rate.rate_czk_per_btc.toLocaleString('cs-CZ') }}

        <span class="rate-sep">·</span>

        BTC/USD:
        {{ rate.rate_usd_per_btc.toLocaleString('en-US') }}
      </span>

      <span
        v-else
        class="muted"
      >
        Načítám kurz…
      </span>
    </div>

    <!-- STREAK WIDGET -->
    <StreakWidget
      :childId="childId"
      ref="streakRef"
    />

    <!-- SIMULACE — pouze v DEV módu -->
    <div
      class="card sim-card"
      v-if="isDev"
    >
      <div class="sim-header">
        <h2>🧪 Simulace streaku</h2>

        <button
          class="btn-sim"
          :disabled="simLoading"
          @click="runSimulation"
        >
          {{ simLoading ? 'Probíhá…' : 'Spustit simulaci' }}
        </button>
      </div>

      <div
        v-if="simError"
        class="sim-error"
      >
        ❌ {{ simError }}
      </div>

      <div
        v-if="simResult"
        class="sim-result"
      >
        <div class="sim-meta">
          <span class="sim-badge">✅ OK</span>

          <span>
            Schválené dny:
            <strong>{{ simResult.approved_days_count }}</strong>
          </span>

          <span>
            Task ID:
            <strong>{{ simResult.task_id_used }}</strong>
          </span>
        </div>

        <div class="sim-section">
          <div class="sim-section-title">
            Streakové runy
          </div>

          <table class="sim-table">
            <thead>
              <tr>
                <th>Start</th>
                <th>Konec</th>
                <th>Dní</th>
                <th>Max/den</th>
                <th>Stav</th>
              </tr>
            </thead>

            <tbody>
              <tr
                v-for="(r, i) in simResult.runs"
                :key="i"
                :class="{ 'run-open': !r.closed }"
              >
                <td>{{ r.start }}</td>
                <td>{{ r.end }}</td>
                <td>
                  <strong>{{ r.days }}</strong>
                </td>
                <td>{{ r.max_per_day }}</td>
                <td>
                  <span
                    :class="
                      r.closed
                        ? 'badge-closed'
                        : 'badge-open'
                    "
                  >
                    {{ r.closed ? 'Uzavřen' : 'Běží ▶' }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="sim-section">
          <div class="sim-section-title">
            Zapsané bonusy
          </div>

          <div
            v-if="simResult.bonuses_written.length === 0"
            class="sim-empty"
          >
            Žádné bonusy (žádný run není uzavřen na milníku).
          </div>

          <table
            v-else
            class="sim-table"
          >
            <thead>
              <tr>
                <th>Run od</th>
                <th>Dní runu</th>
                <th>Milník</th>
                <th>Faktor</th>
                <th>Sats</th>
              </tr>
            </thead>

            <tbody>
              <tr
                v-for="(b, i) in simResult.bonuses_written"
                :key="i"
              >
                <td>{{ b.run_start }}</td>
                <td>{{ b.run_days }}</td>
                <td>{{ b.milestone_days }}</td>
                <td>× {{ b.factor }}</td>
                <td>
                  <strong class="sats">
                    {{ b.sats }} ⚡
                  </strong>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div
        v-else-if="!simLoading"
        class="sim-hint"
      >
        Klikni na tlačítko a otestuj výpočet streak bonusů.
      </div>
    </div>

    <div class="card">
      <h2>📝 Moje úkoly</h2>

      <div
        v-if="loading"
        class="skeleton-list"
      >
        <div
          v-for="i in 3"
          :key="i"
          class="skeleton-row"
        ></div>
      </div>

      <div
        v-else-if="tasks.length === 0"
        class="empty-state"
      >
        <span class="empty-icon">📭</span>
        <p>Rodič zatím nepřidal žádné úkoly.</p>
      </div>

      <ChoreList
        v-else
        :tasks="tasks"
        :childId="childId"
        :history="history"
        @submitted="onSubmitted"
      />
    </div>

    <!-- SATY — rozpad na složky -->
    <div class="card stats">
      <h2>⚡ Mé saty</h2>

      <div class="stat-row">
        <!-- 1. Čeká na schválení -->
        <div class="stat">
          <span class="stat-value">
            {{ pendingCount }}
          </span>

          <span class="stat-label">
            Čeká na schválení
          </span>
        </div>

        <!-- 2. Aktuálně schváleno -->
        <div class="stat">
          <span class="stat-value">
            {{ baseSats }}
          </span>

          <span class="stat-label">
            Aktuálně schváleno
          </span>
        </div>

        <!-- 3. Odhad po multiplikátoru -->
        <div
          class="stat"
          v-if="multiplierBonusSats > 0"
        >
          <span class="stat-value stat-value--bonus">
            +{{ multiplierBonusSats }}
          </span>

          <span class="stat-label">
            Odhad multiplikátoru ✨
          </span>
        </div>

        <!-- 4. Streak bonusy schválené -->
        <div
          class="stat"
          v-if="bonusSats > 0"
        >
          <span class="stat-value stat-value--bonus">
            +{{ bonusSats }}
          </span>

          <span class="stat-label">
            Streak bonusy 🔥
          </span>
        </div>

        <!-- 5. Celkem ke proplacení -->
        <div class="stat stat--total">
          <span class="stat-value stat-value--total">
            {{ totalSats }}
          </span>

          <span class="stat-label">
            Celkem ke proplacení
          </span>

          <!-- OPRAVA: hodnota odpovídající totalSats -->
          <span class="stat-czk">
            ≈ {{ totalCzk }} Kč
          </span>
        </div>

        <!-- 6. Celkem vyplaceno -->
        <div class="stat">
          <span class="stat-value settled">
            {{ settledSats }}
          </span>

          <span class="stat-label">
            Celkem vyplaceno (sats)
          </span>
        </div>
      </div>
    </div>

    <div class="card">
      <h2>📊 Můj postup</h2>

      <div
        v-if="historyLoading"
        class="muted"
      >
        Načítám…
      </div>

      <div
        v-else-if="history.length === 0"
        class="empty-state"
      >
        <span class="empty-icon">🗒️</span>
        <p>Zatím žádné záznamy. Splň první úkol!</p>
      </div>

      <div
        v-else
        class="table-scroll"
      >
        <table class="table">
          <thead>
            <tr>
              <th>Úkol</th>
              <th>Stav</th>
              <th>Odměna</th>
              <th>Datum</th>
            </tr>
          </thead>

          <tbody>
            <tr
              v-for="c in history"
              :key="c.id"
            >
              <td>{{ c.task_title }}</td>

              <td>
                <span
                  :class="'badge badge-' + c.status"
                >
                  {{ statusLabel(c.status) }}
                </span>
              </td>

              <td>
                {{ c.reward_czk ? c.reward_czk + ' Kč' : '–' }}
              </td>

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
import StreakWidget from '../components/StreakWidget.vue'
import { useStreak } from '../composables/useStreak.js'
import {
  getTasks,
  getHistory,
  getRate,
  getBalance,
} from '../api.js'

const props = defineProps({
  childId: {
    type: Number,
    required: true,
  },
  childName: {
    type: String,
    default: 'tebe',
  },
})

const isDev = import.meta.env.VITE_ENV === 'development'

const tasks = ref([])
const history = ref([])
const loading = ref(true)
const historyLoading = ref(false)
const rate = ref(null)
const streakRef = ref(null)
const simLoading = ref(false)
const simResult = ref(null)
const simError = ref(null)
const balanceData = ref(null)

const {
  levelCounts,
  load: loadStreak,
} = useStreak(props.childId)

onMounted(async () => {
  await Promise.all([
    loadTasks(),
    loadHistory(),
    loadRate(),
    loadStreak(),
    loadBalance(),
  ])

  loading.value = false
})

async function loadTasks() {
  try {
    tasks.value = await getTasks()
  } catch {}
}

async function loadHistory() {
  historyLoading.value = true

  try {
    history.value = await getHistory(props.childId)
  } catch {}

  finally {
    historyLoading.value = false
  }
}

async function loadRate() {
  try {
    rate.value = await getRate()
  } catch {}
}

async function loadBalance() {
  try {
    balanceData.value = await getBalance(props.childId)
  } catch {}
}

async function runSimulation() {
  simLoading.value = true
  simResult.value = null
  simError.value = null

  try {
    const apiBase =
      import.meta.env.VITE_API_URL ||
      'http://localhost:8000'

    const res = await fetch(
      `${apiBase}/api/simulate/streak/${props.childId}`,
      {
        method: 'POST',
      },
    )

    if (!res.ok) {
      const err = await res.json().catch(() => ({}))
      throw new Error(
        err.detail || `HTTP ${res.status}`,
      )
    }

    simResult.value = await res.json()

    if (streakRef.value?.reload) {
      streakRef.value.reload()
    }

    await loadStreak()
  } catch (e) {
    simError.value = e.message
  } finally {
    simLoading.value = false
  }
}

async function onSubmitted() {
  await loadHistory()
  await loadBalance()

  if (streakRef.value?.reload) {
    streakRef.value.reload()
  }

  await loadStreak()
}

function fmt(dt) {
  return dt
    ? new Date(dt).toLocaleDateString('cs-CZ')
    : '–'
}

function statusLabel(status) {
  return {
    submitted: 'Čeká',
    approved: 'Schváleno',
    rejected: 'Zamítnuto',
    settled: 'Vyplaceno',
  }[status] || status
}

const pendingCount = computed(() =>
  history.value.filter(
    c => c.status === 'submitted',
  ).length,
)

// Základ schválených odměn bez multiplikátoru
const baseSats = computed(() =>
  balanceData.value?.approved_base_sats
  ?? history.value
    .filter(c => c.status === 'approved')
    .reduce(
      (sum, completion) =>
        sum + (completion.reward_sats || 0),
      0,
    ),
)

// Odhad bonusu z multiplikátoru
const multiplierBonusSats = computed(() =>
  balanceData.value?.estimated_multiplier_bonus_sats
  ?? 0,
)

// Schválené streak bonusy
const bonusSats = computed(() =>
  balanceData.value?.approved_bonus_sats
  ?? 0,
)

// Celkový počet sats odpovídající výplatě
const totalSats = computed(() =>
  balanceData.value?.total_sats
  ?? (
    baseSats.value
    + multiplierBonusSats.value
    + bonusSats.value
  ),
)

// Aktuální kurzovní hodnota celkových sats
const totalCzk = computed(() =>
  Number(balanceData.value?.total_czk ?? 0).toLocaleString(
    'cs-CZ',
    {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    },
  ),
)

// Celkem vyplaceno
const settledSats = computed(() =>
  history.value
    .filter(c => c.status === 'settled')
    .reduce(
      (sum, completion) =>
        sum + (completion.reward_sats || 0),
      0,
    ),
)
</script>

<style scoped>
.child-header h2 {
  font-size: 1.6rem;
  margin-bottom: 0.25rem;
}

.child-header .subtitle {
  color: var(--text-muted);
  font-size: 0.95rem;
}

.child-header-main {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  flex-wrap: wrap;
}

/* Level counts badge */
.level-counts-badge {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  padding: 0.5rem 0.9rem;
  border-radius: 12px;
  border: 1px solid var(--border);
  background: var(--surface-2);
}

.lcb-title {
  font-size: 0.62rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--text-muted);
  font-weight: 700;
}

.lcb-chips {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.3rem;
}

.lcb-chip {
  font-size: 0.82rem;
  white-space: nowrap;
}

.lcb-chip--active {
  color: var(--text);
  font-weight: 600;
}

.lcb-chip--empty {
  color: var(--text-muted);
}

.lcb-sep {
  color: var(--text-faint);
  font-size: 0.75rem;
  user-select: none;
}

.muted {
  color: var(--text-muted);
  font-style: italic;
  padding: 1rem 0;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.5rem;
  padding: 2rem 0;
  color: var(--text-muted);
}

.empty-icon {
  font-size: 2.5rem;
}

.rate-card {
  background: var(--navy);
  color: var(--navy-text);
  font-size: 0.9rem;
  padding: 0.7rem 1.5rem;
  border-radius: 12px;
  margin-bottom: 1.5rem;
  display: flex;
  align-items: center;
  border: 1px solid var(--border);
}

.rate-values {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.rate-sep {
  color: var(--text-faint);
}

.sim-card {
  border: 2px dashed #2a2a4a;
  background: #0f0f1e;
  color: #e0e0e0;
  border-radius: 16px;
  padding: 1.25rem 1.5rem;
  margin-bottom: 1.5rem;
}

.sim-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1rem;
}

.sim-header h2 {
  margin: 0;
  font-size: 1.1rem;
  color: #e0e0e0;
}

.btn-sim {
  padding: 0.4rem 1.1rem;
  border-radius: 9999px;
  background: var(--accent);
  color: #fff;
  font-weight: 700;
  font-size: 0.85rem;
  border: none;
  cursor: pointer;
  transition: background 0.15s;
}

.btn-sim:hover:not(:disabled) {
  background: var(--accent-hover);
}

.btn-sim:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.sim-hint {
  color: #666;
  font-size: 0.9rem;
  font-style: italic;
}

.sim-error {
  color: var(--accent);
  font-size: 0.9rem;
  margin-bottom: 0.5rem;
}

.sim-result {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.sim-meta {
  display: flex;
  align-items: center;
  gap: 1rem;
  font-size: 0.9rem;
  color: #bbb;
  flex-wrap: wrap;
}

.sim-badge {
  background: #1a3a1a;
  color: #4caf50;
  padding: 0.15rem 0.6rem;
  border-radius: 9999px;
  font-size: 0.8rem;
  font-weight: 700;
}

.sim-section-title {
  font-size: 0.78rem;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  color: #888;
  margin-bottom: 0.5rem;
}

.sim-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.88rem;
}

.sim-table th {
  text-align: left;
  padding: 0.35rem 0.5rem;
  border-bottom: 1px solid #2a2a4a;
  color: #aaa;
  font-weight: 600;
}

.sim-table td {
  padding: 0.35rem 0.5rem;
  border-bottom: 1px solid #1e1e30;
  color: #ddd;
}

.run-open td {
  color: #f9a825;
}

.badge-closed {
  background: #1a3a1a;
  color: #4caf50;
  padding: 0.1rem 0.5rem;
  border-radius: 9999px;
  font-size: 0.78rem;
}

.badge-open {
  background: #3a2a00;
  color: #f9a825;
  padding: 0.1rem 0.5rem;
  border-radius: 9999px;
  font-size: 0.78rem;
}

.sats {
  color: #f9a825;
}

.sim-empty {
  color: #666;
  font-size: 0.88rem;
  font-style: italic;
}

.table-scroll {
  max-height: 320px;
  overflow-y: auto;
  border-radius: 8px;
  border: 1px solid var(--scroll-border);
}

.table-scroll thead th {
  position: sticky;
  top: 0;
  background: var(--table-head-bg);
  z-index: 1;
  box-shadow: var(--sticky-shadow);
}

.table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.95rem;
}

.table th {
  text-align: left;
  padding: 0.5rem;
  border-bottom: 2px solid var(--border-strong);
  color: var(--text-muted);
}

.table td {
  padding: 0.5rem;
  border-bottom: 1px solid var(--table-row-sep);
  color: var(--text);
}

/* Stats sekce */
.stats .stat-row {
  display: flex;
  gap: 1.5rem;
  margin-top: 0.5rem;
  flex-wrap: wrap;
  align-items: flex-end;
}

.stat {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  min-width: 100px;
}

.stat-value {
  font-size: 1.8rem;
  font-weight: 700;
  color: var(--accent);
}

.stat-value.settled {
  color: var(--info-text);
}

.stat-value--bonus {
  color: var(--success-text, #4caf50);
  font-size: 1.5rem;
}

.stat-value--total {
  color: var(--accent);
  font-size: 2rem;
}

.stat-label {
  font-size: 0.78rem;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.03em;
}

.stat-czk {
  font-size: 0.82rem;
  color: var(--text-muted);
  margin-top: 0.1rem;
}

/* Celkem — vizuálně odlišeno */
.stat--total {
  padding-left: 1.25rem;
  border-left: 2px solid var(--border);
}

.skeleton-list {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 0.5rem 0;
}

.skeleton-row {
  height: 2.5rem;
  border-radius: 8px;
  background: linear-gradient(
    90deg,
    var(--skeleton-a) 25%,
    var(--skeleton-b) 50%,
    var(--skeleton-a) 75%
  );
  background-size: 200% 100%;
  animation: shimmer 1.4s ease-in-out infinite;
}

@keyframes shimmer {
  0% {
    background-position: -200% 0;
  }

  100% {
    background-position: 200% 0;
  }
}

.badge {
  padding: 0.2rem 0.6rem;
  border-radius: 9999px;
  font-size: 0.8rem;
  font-weight: 600;
}

.badge-submitted {
  background: var(--warn-bg);
  color: var(--warn-text);
}

.badge-approved {
  background: var(--success-bg);
  color: var(--success-text);
}

.badge-rejected {
  background: var(--danger-bg);
  color: var(--danger-text);
}

.badge-settled {
  background: var(--info-bg);
  color: var(--info-text);
}
</style>
