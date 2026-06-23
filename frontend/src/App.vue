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
            :class="{ active: selectedChild?.id === child.id }"
            @click="selectedChild = child"
          >
            {{ child.name }}
          </button>
          <span v-if="children.length === 0" class="muted">
            {{ loadingChildren ? 'Načítám…' : 'Žádné děti – přidej v rodičovském pohledu.' }}
          </span>
        </div>
      </div>

      <ChildView
        v-if="view === 'child' && selectedChild"
        :key="selectedChild.id"
        :childId="selectedChild.id"
        :childName="selectedChild.name"
      />
      <div v-else-if="view === 'child' && children.length > 0 && !selectedChild" class="card muted-center">
        👆 Vyber, kdo tu dnes pracuje.
      </div>

      <StatsView
        v-if="view === 'stats'"
        :children="children"
        :initialChildId="selectedChild?.id ?? (children[0]?.id ?? null)"
      />

      <ParentView v-if="view === 'parent'" />
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import ChildView  from './views/ChildView.vue'
import ParentView from './views/ParentView.vue'
import StatsView  from './views/StatsView.vue'
import { getChildrenPublic } from './api.js'
import { useTheme } from './composables/useTheme.js'

const { theme, toggle } = useTheme()

const view            = ref('child')
const children        = ref([])
const selectedChild   = ref(null)
const loadingChildren = ref(true)

onMounted(async () => {
  try {
    children.value = await getChildrenPublic()
    if (children.value.length === 1) {
      selectedChild.value = children.value[0]
    }
  } catch (e) {}
  finally {
    loadingChildren.value = false
  }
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
