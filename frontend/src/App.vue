<template>
  <div id="app">
    <nav class="navbar">
      <span class="brand">🏠 Chores &amp; Rewards</span>
      <div class="nav-links">
        <button :class="{ active: view === 'child' }"  @click="view = 'child'">👦 Dítě</button>
        <button :class="{ active: view === 'stats' }"  @click="view = 'stats'">📊 Statistiky</button>
        <button :class="{ active: view === 'parent' }" @click="view = 'parent'">👨 Rodič</button>
        <button class="theme-btn" @click="toggle" :aria-label="theme === 'dark' ? 'Přepnout na světlý režim' : 'Přepnout na tmavý režim'">
          {{ theme === 'dark' ? '☀️' : '🌙' }}
        </button>
      </div>
    </nav>

    <main>
      <div v-if="view === 'child'" class="child-selector card">
        <label class="selector-label">Kdo jsi?</label>
        <div class="selector-buttons">
          <button
            v-for="child in children"
            :key="child.id"
            class="btn child-btn"
            :class="{ active: selectedChild?.id === child.id || pinChild?.id === child.id }"
            @click="selectChild(child)"
          >
            {{ child.name }}<span v-if="child.has_pin" class="pin-lock"> 🔒</span>
          </button>
          <span v-if="children.length === 0" class="muted">
            {{ loadingChildren ? 'Načítám…' : 'Žádné děti – přidej v rodičovském pohledu.' }}
          </span>
        </div>
      </div>

      <!-- PIN dítěte -->
      <div v-if="view === 'child' && pinChild" class="card pin-card">
        <h2 class="pin-title">🔒 Ahoj, {{ pinChild.name }}! Zadej svůj PIN</h2>

        <p v-if="infoMessage" class="pin-info">{{ infoMessage }}</p>

        <input
          ref="pinInput"
          class="pin-input"
          type="password"
          inputmode="numeric"
          autocomplete="off"
          maxlength="6"
          placeholder="••••"
          :value="pin"
          :disabled="pinBusy"
          @input="onPinInput"
          @keyup.enter="submitPin"
        />

        <div class="pin-pad">
          <button
            v-for="d in ['1','2','3','4','5','6','7','8','9']"
            :key="d"
            type="button"
            class="pin-key"
            :disabled="pinBusy"
            @click="addDigit(d)"
          >{{ d }}</button>
          <button type="button" class="pin-key pin-key--ghost" :disabled="pinBusy" @click="clearPin">C</button>
          <button type="button" class="pin-key" :disabled="pinBusy" @click="addDigit('0')">0</button>
          <button type="button" class="pin-key pin-key--ghost" :disabled="pinBusy" @click="backspace">⌫</button>
        </div>

        <p v-if="pinError" class="pin-error">❌ {{ pinError }}</p>

        <div class="pin-actions">
          <button class="btn btn-ghost" type="button" :disabled="pinBusy" @click="cancelPin">Zrušit</button>
          <button class="btn btn-primary" type="button" :disabled="pinBusy || pin.length < 4" @click="submitPin">
            {{ pinBusy ? 'Ověřuji…' : 'Přihlásit' }}
          </button>
        </div>
      </div>

      <ChildView
        v-if="view === 'child' && selectedChild"
        :key="selectedChild.id"
        :childId="selectedChild.id"
        :childName="selectedChild.name"
      />
      <div
        v-else-if="view === 'child' && children.length > 0 && !selectedChild && !pinChild"
        class="card muted-center"
      >
        👆 Vyber, kdo tu dnes pracuje.
      </div>

      <StatsView
        v-if="view === 'stats'"
        :children="children"
        :initialChildId="selectedChild?.id ?? (children[0]?.id ?? null)"
      />

      <ParentView v-if="view === 'parent'" @children-changed="reloadChildren" />
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import ChildView  from './views/ChildView.vue'
import ParentView from './views/ParentView.vue'
import StatsView  from './views/StatsView.vue'
import { getChildrenPublic, childLogin, childLogout, hasChildToken } from './api.js'
import { useTheme } from './composables/useTheme.js'

const { theme, toggle } = useTheme()

const view            = ref('child')
const children        = ref([])
const selectedChild   = ref(null)
const loadingChildren = ref(true)

// PIN dítěte
const pinChild    = ref(null)
const pin         = ref('')
const pinError    = ref('')
const pinBusy     = ref(false)
const pinInput    = ref(null)
const infoMessage = ref('')

let lockTimer = null
let lastChildId = null

function clearLockTimer() {
  if (lockTimer) {
    clearTimeout(lockTimer)
    lockTimer = null
  }
}

function lockExpiredChild() {
  childLogout()
  clearLockTimer()
  selectedChild.value = null
  infoMessage.value = 'Přihlášení vypršelo. Zadej PIN znovu.'
  const expired = children.value.find(c => c.has_pin && c.id === lastChildId)
  if (expired) {
    openPin(expired)
  }
}

function startLockTimer(seconds) {
  clearLockTimer()
  lockTimer = setTimeout(lockExpiredChild, seconds * 1000)
}

function onChildAuthExpired(e) {
  const id = e.detail?.childId
  if (id != null) lastChildId = id
  lockExpiredChild()
}

function resetPinForm() {
  pin.value = ''
  pinError.value = ''
  pinBusy.value = false
}

async function openPin(child) {
  selectedChild.value = null
  pinChild.value = child
  resetPinForm()
  await nextTick()
  pinInput.value?.focus()
}

function selectChild(child) {
  infoMessage.value = ''

  if (child.has_pin && !hasChildToken(child.id)) {
    openPin(child)
    return
  }

  pinChild.value = null
  resetPinForm()
  lastChildId = child.id
  selectedChild.value = child
}

function cancelPin() {
  pinChild.value = null
  infoMessage.value = ''
  resetPinForm()
}

function onPinInput(e) {
  pin.value = e.target.value.replace(/\D/g, '').slice(0, 6)
  e.target.value = pin.value
}

function addDigit(d) {
  if (pin.value.length < 6) pin.value += d
}

function backspace() {
  pin.value = pin.value.slice(0, -1)
}

function clearPin() {
  pin.value = ''
}

async function submitPin() {
  if (!pinChild.value || pin.value.length < 4 || pinBusy.value) return

  pinBusy.value = true
  pinError.value = ''

  try {
    const data = await childLogin(pinChild.value.id, pin.value)
    const child = pinChild.value
    lastChildId = child.id
    pinChild.value = null
    infoMessage.value = ''
    resetPinForm()
    selectedChild.value = child
    startLockTimer(data.expires_in_seconds)
  } catch (e) {
    pinError.value = e.message || 'Nesprávný PIN.'
    pin.value = ''
    pinBusy.value = false
    await nextTick()
    pinInput.value?.focus()
  }
}

async function reloadChildren() {
  try {
    children.value = await getChildrenPublic()
  } catch (e) {}
}

onMounted(async () => {
  window.addEventListener('child-auth-expired', onChildAuthExpired)
  try {
    children.value = await getChildrenPublic()
    if (children.value.length === 1) {
      selectChild(children.value[0])
    }
  } catch (e) {}
  finally {
    loadingChildren.value = false
  }
})

onUnmounted(() => {
  clearLockTimer()
  window.removeEventListener('child-auth-expired', onChildAuthExpired)
})
</script>

<style>
/* ─── Design tokens ─────────────────────────────────────────── */
:root, [data-theme="light"] {
  --bg:           #f0f2f5;
  --surface:      #ffffff;
  --surface-2:    #f8f9fa;
  --border:       #e8e8e8;
  --border-strong:#dddddd;
  --text:         #1a1a2e;
  --text-muted:   #666666;
  --text-faint:   #999999;
  --text-inverse: #ffffff;
  --accent:       #e94560;
  --accent-hover: #c73652;
  --accent-bg:    #fff5f7;
  --navy:         #1a1a2e;
  --navy-text:    #cccccc;
  --success-bg:   #d4edda;
  --success-text: #155724;
  --warn-bg:      #fff3cd;
  --warn-text:    #856404;
  --danger-bg:    #f8d7da;
  --danger-text:  #721c24;
  --info-bg:      #cce5ff;
  --info-text:    #004085;
  --shadow:       0 2px 8px rgba(0,0,0,0.08);
  --shadow-md:    0 4px 16px rgba(0,0,0,0.12);
  --input-border: #dddddd;
  --input-bg:     #ffffff;
  --table-head-bg:#ffffff;
  --table-row-sep:#f0f0f0;
  --scroll-border:#f0f0f0;
  --sticky-shadow:0 1px 0 #eeeeee;
  --skeleton-a:   #f0f0f0;
  --skeleton-b:   #e0e0e0;
  --limit-day-bg: #e8f4fd;
  --limit-day-txt:#1a6a9a;
  --limit-wk-bg:  #f0ebff;
  --limit-wk-txt: #5c35a0;
  --ln-color:     #016e5b;

  /* ── Streak tokens (light) ── */
  --streak-bg-from:    #1c1b19;
  --streak-bg-to:      #201f1d;
  --streak-border:     #393836;
  --streak-text:       #cdccca;
  --streak-muted:      #797876;
  --streak-faint:      #5a5957;
  --streak-teal:       #4f98a3;
  --streak-teal-glow:  rgba(79, 152, 163, 0.35);
  --streak-gold:       #e8af34;
  --streak-gold-light: #fdab43;
  --streak-gold-bg:    rgba(232, 175, 52, 0.12);
  --streak-gold-border:rgba(232, 175, 52, 0.25);
  --streak-flame-glow: rgba(232, 175, 52, 0.4);
  --streak-pending-bar:rgba(232, 175, 52, 0.55);
  --streak-empty-bar:  rgba(255, 255, 255, 0.07);
  --streak-stat-bg:    rgba(255, 255, 255, 0.04);
  --streak-stat-border:rgba(255, 255, 255, 0.07);
  --streak-track-bg:   rgba(255, 255, 255, 0.08);
}

[data-theme="dark"] {
  --bg:           #111113;
  --surface:      #1c1b19;
  --surface-2:    #252422;
  --border:       #2e2d2b;
  --border-strong:#393836;
  --text:         #cdccca;
  --text-muted:   #888785;
  --text-faint:   #555452;
  --text-inverse: #1c1b19;
  --accent:       #f0607a;
  --accent-hover: #d94a62;
  --accent-bg:    #2a1a1e;
  --navy:         #252422;
  --navy-text:    #9a9896;
  --success-bg:   #1a3326;
  --success-text: #6daa82;
  --warn-bg:      #2e2410;
  --warn-text:    #d4a843;
  --danger-bg:    #2e1516;
  --danger-text:  #e08080;
  --info-bg:      #0e1f33;
  --info-text:    #6aacdd;
  --shadow:       0 2px 8px rgba(0,0,0,0.35);
  --shadow-md:    0 4px 16px rgba(0,0,0,0.45);
  --input-border: #393836;
  --input-bg:     #252422;
  --table-head-bg:#1c1b19;
  --table-row-sep:#252422;
  --scroll-border:#2e2d2b;
  --sticky-shadow:0 1px 0 #2e2d2b;
  --skeleton-a:   #252422;
  --skeleton-b:   #2e2d2b;
  --limit-day-bg: #0e2030;
  --limit-day-txt:#6aacdd;
  --limit-wk-bg:  #1e1530;
  --limit-wk-txt: #a882e0;
  --ln-color:     #4fad8c;

  /* ── Streak tokens (dark) ── */
  --streak-bg-from:    #1c1b19;
  --streak-bg-to:      #201f1d;
  --streak-border:     #393836;
  --streak-text:       #cdccca;
  --streak-muted:      #797876;
  --streak-faint:      #5a5957;
  --streak-teal:       #4f98a3;
  --streak-teal-glow:  rgba(79, 152, 163, 0.35);
  --streak-gold:       #e8af34;
  --streak-gold-light: #fdab43;
  --streak-gold-bg:    rgba(232, 175, 52, 0.12);
  --streak-gold-border:rgba(232, 175, 52, 0.25);
  --streak-flame-glow: rgba(232, 175, 52, 0.4);
  --streak-pending-bar:rgba(232, 175, 52, 0.55);
  --streak-empty-bar:  rgba(255, 255, 255, 0.07);
  --streak-stat-bg:    rgba(255, 255, 255, 0.04);
  --streak-stat-border:rgba(255, 255, 255, 0.07);
  --streak-track-bg:   rgba(255, 255, 255, 0.08);
}

@media (prefers-color-scheme: dark) {
  :root:not([data-theme]) {
    --bg:           #111113;
    --surface:      #1c1b19;
    --surface-2:    #252422;
    --border:       #2e2d2b;
    --border-strong:#393836;
    --text:         #cdccca;
    --text-muted:   #888785;
    --text-faint:   #555452;
    --text-inverse: #1c1b19;
    --accent:       #f0607a;
    --accent-hover: #d94a62;
    --accent-bg:    #2a1a1e;
    --navy:         #252422;
    --navy-text:    #9a9896;
    --success-bg:   #1a3326;
    --success-text: #6daa82;
    --warn-bg:      #2e2410;
    --warn-text:    #d4a843;
    --danger-bg:    #2e1516;
    --danger-text:  #e08080;
    --info-bg:      #0e1f33;
    --info-text:    #6aacdd;
    --shadow:       0 2px 8px rgba(0,0,0,0.35);
    --shadow-md:    0 4px 16px rgba(0,0,0,0.45);
    --input-border: #393836;
    --input-bg:     #252422;
    --table-head-bg:#1c1b19;
    --table-row-sep:#252422;
    --scroll-border:#2e2d2b;
    --sticky-shadow:0 1px 0 #2e2d2b;
    --skeleton-a:   #252422;
    --skeleton-b:   #2e2d2b;
    --limit-day-bg: #0e2030;
    --limit-day-txt:#6aacdd;
    --limit-wk-bg:  #1e1530;
    --limit-wk-txt: #a882e0;
    --ln-color:     #4fad8c;
    /* ── Streak tokens (system dark) ── */
    --streak-bg-from:    #1c1b19;
    --streak-bg-to:      #201f1d;
    --streak-border:     #393836;
    --streak-text:       #cdccca;
    --streak-muted:      #797876;
    --streak-faint:      #5a5957;
    --streak-teal:       #4f98a3;
    --streak-teal-glow:  rgba(79, 152, 163, 0.35);
    --streak-gold:       #e8af34;
    --streak-gold-light: #fdab43;
    --streak-gold-bg:    rgba(232, 175, 52, 0.12);
    --streak-gold-border:rgba(232, 175, 52, 0.25);
    --streak-flame-glow: rgba(232, 175, 52, 0.4);
    --streak-pending-bar:rgba(232, 175, 52, 0.55);
    --streak-empty-bar:  rgba(255, 255, 255, 0.07);
    --streak-stat-bg:    rgba(255, 255, 255, 0.04);
    --streak-stat-border:rgba(255, 255, 255, 0.07);
    --streak-track-bg:   rgba(255, 255, 255, 0.08);
  }
}

/* ─── Reset & base ──────────────────────────────────────────── */
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: 'Segoe UI', sans-serif;
  background: var(--bg);
  color: var(--text);
  transition: background 0.2s, color 0.2s;
}
#app { min-height: 100vh; }

/* ─── Navbar ────────────────────────────────────────────────── */
.navbar {
  background: var(--navy);
  color: var(--navy-text);
  padding: 1rem 2rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.brand { font-size: 1.4rem; font-weight: bold; color: var(--text-inverse); }
.nav-links { display: flex; align-items: center; gap: 0.25rem; }
.nav-links button {
  background: transparent;
  border: 2px solid rgba(255,255,255,0.35);
  color: rgba(255,255,255,0.85);
  padding: 0.4rem 1.2rem;
  border-radius: 20px;
  cursor: pointer;
  margin-left: 0.25rem;
  font-size: 1rem;
  transition: background 0.2s, border-color 0.2s;
}
.nav-links button.active,
.nav-links button:hover {
  background: var(--accent);
  border-color: var(--accent);
  color: #fff;
}
.theme-btn {
  font-size: 1.1rem !important;
  padding: 0.3rem 0.6rem !important;
  border-radius: 50% !important;
  line-height: 1;
  border: 2px solid rgba(255,255,255,0.2) !important;
  background: rgba(255,255,255,0.06) !important;
  color: rgba(255,255,255,0.8) !important;
}
.theme-btn:hover {
  background: rgba(255,255,255,0.15) !important;
  border-color: rgba(255,255,255,0.4) !important;
}

/* ─── Layout ─────────────────────────────────────────────────── */
main { max-width: 900px; margin: 0 auto; padding: 1.5rem 1rem; }
.card {
  background: var(--surface);
  border-radius: 16px;
  padding: 1.5rem;
  margin-bottom: 1.5rem;
  box-shadow: var(--shadow);
  border: 1px solid var(--border);
}
.section-title { font-size: 1.15rem; font-weight: 700; margin-bottom: 1rem; color: var(--text); }
.muted { color: var(--text-muted); font-style: italic; }
.muted-center { text-align: center; color: var(--text-muted); font-style: italic; }

/* ─── Child selector ─────────────────────────────────────────── */
.child-selector { display: flex; align-items: center; gap: 1rem; flex-wrap: wrap; padding: 1rem 1.5rem; }
.selector-label { font-weight: 600; color: var(--text); white-space: nowrap; }
.selector-buttons { display: flex; gap: 0.5rem; flex-wrap: wrap; }
.child-btn {
  background: var(--surface-2);
  border: 2px solid var(--border);
  color: var(--text);
  padding: 0.4rem 1.2rem;
  border-radius: 20px;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s;
}
.child-btn.active,
.child-btn:hover {
  background: var(--accent);
  color: #fff;
  border-color: var(--accent);
}

/* ─── PIN dítěte ─────────────────────────────────────────────── */
.pin-card {
  max-width: 340px;
  margin-left: auto;
  margin-right: auto;
  text-align: center;
}
.pin-title { font-size: 1.1rem; margin-bottom: 1rem; color: var(--text); }
.pin-info {
  background: var(--warn-bg);
  color: var(--warn-text);
  border-radius: 8px;
  padding: 0.4rem 0.75rem;
  font-size: 0.88rem;
  margin-bottom: 0.75rem;
}
.pin-input {
  width: 100%;
  text-align: center;
  font-size: 1.8rem;
  letter-spacing: 0.5rem;
  padding: 0.5rem;
  border: 2px solid var(--input-border);
  border-radius: 12px;
  background: var(--input-bg);
  color: var(--text);
  margin-bottom: 1rem;
}
.pin-input:focus { outline: none; border-color: var(--accent); }
.pin-pad {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.5rem;
  margin-bottom: 1rem;
}
.pin-key {
  font-size: 1.4rem;
  font-weight: 700;
  padding: 0.8rem 0;
  border-radius: 12px;
  border: 2px solid var(--border);
  background: var(--surface-2);
  color: var(--text);
  cursor: pointer;
  transition: background 0.1s, border-color 0.1s;
}
.pin-key:hover:not(:disabled) { border-color: var(--accent); }
.pin-key:active:not(:disabled) { background: var(--accent); color: #fff; }
.pin-key:disabled { opacity: 0.5; cursor: not-allowed; }
.pin-key--ghost { color: var(--text-muted); }
.pin-error { color: var(--danger-text); font-size: 0.9rem; margin-bottom: 0.75rem; }
.pin-actions { display: flex; gap: 0.5rem; justify-content: center; }

/* ─── Buttons ────────────────────────────────────────────────── */
.btn {
  padding: 0.5rem 1.2rem;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  font-size: 0.95rem;
  font-weight: 600;
  transition: opacity 0.2s, background 0.15s;
}
.btn:hover    { opacity: 0.88; }
.btn:disabled { opacity: 0.45; cursor: not-allowed; }
.btn-primary   { background: var(--accent);        color: #fff; }
.btn-success   { background: var(--success-text);  color: #fff; }
.btn-danger    { background: var(--danger-text);   color: #fff; }
.btn-warning   { background: var(--warn-text);     color: #fff; }
.btn-secondary { background: var(--text-muted);    color: #fff; }
.btn-ghost     { background: transparent; border: 1px solid var(--border); color: var(--text); }
.btn-ghost:hover { background: var(--surface-2); opacity: 1; }
.btn-sm  { font-size: 0.82rem; padding: 0.3rem 0.75rem; }
.btn-xs  { font-size: 0.75rem; padding: 0.2rem 0.45rem; }
.btn-icon { padding: 0.3rem 0.55rem; min-width: 2rem; font-size: 0.9rem; }

/* ─── Badges ─────────────────────────────────────────────────── */
.badge {
  display: inline-block;
  padding: 0.2rem 0.6rem;
  border-radius: 12px;
  font-size: 0.8rem;
  font-weight: 600;
}
.badge-pending  { background: var(--warn-bg);    color: var(--warn-text); }
.badge-approved { background: var(--success-bg); color: var(--success-text); }
.badge-rejected { background: var(--danger-bg);  color: var(--danger-text); }
.badge-settled  { background: var(--info-bg);    color: var(--info-text); }
</style>
