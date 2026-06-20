<template>
  <div class="streak-config">
    <h3>🔥 Streak bonusy – {{ childName }}</h3>

    <!-- Záložky -->
    <div class="tabs">
      <button
        v-for="tab in tabs"
        :key="tab.id"
        class="tab-btn"
        :class="{ active: activeTab === tab.id }"
        @click="activeTab = tab.id"
      >{{ tab.label }}</button>
    </div>

    <!-- Milníky -->
    <div v-if="activeTab === 'milestones'" class="section">
      <p class="section-hint">Počet dní ↔ základní odměna v satoshi</p>
      <div v-for="(m, i) in milestones" :key="i" class="row">
        <input type="number" v-model.number="m.days" min="1" placeholder="Dní" />
        <span>→</span>
        <input type="number" v-model.number="m.base_sats" min="1" placeholder="Sats" />
        <span>sats</span>
        <button class="btn-remove" @click="milestones.splice(i, 1)" title="Odebrat">&times;</button>
      </div>
      <button class="btn-add" @click="milestones.push({ days: 0, base_sats: 0 })">+ Přidat milník</button>
    </div>

    <!-- Multiplikátory -->
    <div v-if="activeTab === 'multipliers'" class="section">
      <p class="section-hint">Průměrný počet úkolů/den ↔ násobitel odměny</p>
      <div v-for="(m, i) in multipliers" :key="i" class="row">
        <span>&ge;</span>
        <input type="number" v-model.number="m.min_avg" step="0.5" min="0" placeholder="Průměr" />
        <span>úkolů/den →</span>
        <input type="number" v-model.number="m.factor" step="0.1" min="1" placeholder="Faktor" />
        <span>&times;</span>
        <button class="btn-remove" @click="multipliers.splice(i, 1)" title="Odebrat">&times;</button>
      </div>
      <button class="btn-add" @click="multipliers.push({ min_avg: 0, factor: 1 })">+ Přidat hranici</button>
    </div>

    <!-- Úrovně -->
    <div v-if="activeTab === 'ranks'" class="section">
      <p class="section-hint">Název a ikona úrovně dle minimálního počtu dní streaku</p>
      <div v-for="(r, i) in ranks" :key="i" class="row rank-row">
        <input
          type="number"
          v-model.number="r.min_days"
          min="1"
          placeholder="Dní"
          class="input-days"
        />
        <span>dní</span>
        <!-- Emoji picker trigger -->
        <div class="emoji-wrap">
          <button
            type="button"
            class="emoji-btn"
            :title="'Vybrat ikonu'"
            @click.stop="togglePicker(i)"
          >{{ r.icon || '🔥' }}</button>
          <div v-if="pickerOpen === i" class="emoji-picker" @click.stop>
            <div class="emoji-picker-header">
              <span class="emoji-picker-title">Vyber ikonu</span>
              <button type="button" class="emoji-picker-close" @click="pickerOpen = null">&times;</button>
            </div>
            <div class="emoji-picker-grid">
              <button
                v-for="e in EMOJI_LIST"
                :key="e"
                type="button"
                class="emoji-option"
                @click="pickEmoji(i, e)"
              >{{ e }}</button>
            </div>
          </div>
        </div>
        <input
          type="text"
          v-model="r.label"
          placeholder="Název úrovně"
          class="input-label"
        />
        <button class="btn-remove" @click="ranks.splice(i, 1)" title="Odebrat">&times;</button>
      </div>
      <button class="btn-add" @click="ranks.push({ min_days: 1, icon: '🔥', label: '' })">+ Přidat úroveň</button>
    </div>

    <!-- Akce -->
    <div class="actions">
      <button class="btn-cancel" @click="$emit('close')">Zrušit</button>
      <button class="btn-save" :disabled="saving" @click="save">
        {{ saving ? 'Ukládám…' : 'Uložit' }}
      </button>
      <span v-if="saved" class="saved-msg">&#10003; Uloženo</span>
    </div>

    <!-- Čekající bonusy -->
    <div class="section bonuses-section" v-if="bonuses.length">
      <h4>Bonusy ke schválení</h4>
      <div v-for="b in bonuses" :key="b.id" class="bonus-row">
        <span class="bonus-info">
          {{ b.streak_days }} dní
          <span class="run-dates" v-if="b.run_start">({{ b.run_start }} – {{ b.run_end }})</span>
          · <strong>{{ b.sats }} sats</strong>
        </span>
        <span class="badge" :class="'badge-' + b.status">{{ statusLabel(b.status) }}</span>
        <button v-if="b.status === 'pending'" class="btn-approve" @click="approve(b.id)">&#10003; Schválit</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import {
  getStreakConfig, saveStreakConfig,
  getStreakBonuses, approveStreakBonus,
  getRankLabels, saveRankLabels
} from '../api.js'

const props = defineProps({
  childId:   { type: Number, required: true },
  childName: { type: String, default: '' },
})
defineEmits(['close'])

const EMOJI_LIST = [
  '🔥','🔥🔥','🔥🔥🔥','⚡','☄️','🌋','🏆','💎','🥋','🎯',
  '🚀','💪','🦁','🐉','👑','🌟','⭐','🎖️','🏅','🤩',
  '💯','🔑','🗡️','🛡️','⚔️','🧠','👊','🥇','🥈','🥉',
]

const tabs = [
  { id: 'milestones',  label: 'Milníky' },
  { id: 'multipliers', label: 'Multiplikátory' },
  { id: 'ranks',       label: 'Úrovně' },
]
const activeTab  = ref('milestones')
const pickerOpen = ref(null)

const milestones  = ref([])
const multipliers = ref([])
const ranks       = ref([])
const bonuses     = ref([])
const saving      = ref(false)
const saved       = ref(false)

function togglePicker(i) {
  pickerOpen.value = pickerOpen.value === i ? null : i
}

function pickEmoji(i, emoji) {
  ranks.value[i].icon = emoji
  pickerOpen.value = null
}

function closePicker(e) {
  if (!e.target.closest('.emoji-wrap')) pickerOpen.value = null
}

onMounted(async () => {
  document.addEventListener('click', closePicker)
  try {
    const cfg = await getStreakConfig(props.childId)
    milestones.value  = cfg.milestones
    multipliers.value = cfg.multipliers
  } catch {}
  try {
    const r = await getRankLabels(props.childId)
    ranks.value = r.ranks
  } catch {}
  try {
    bonuses.value = await getStreakBonuses(props.childId)
  } catch {}
})

onBeforeUnmount(() => {
  document.removeEventListener('click', closePicker)
})

async function save() {
  saving.value = true
  try {
    await saveStreakConfig(props.childId, {
      milestones:  milestones.value,
      multipliers: multipliers.value,
    })
    const sorted = [...ranks.value].sort((a, b) => b.min_days - a.min_days)
    await saveRankLabels(props.childId, { ranks: sorted })
    saved.value = true
    setTimeout(() => { saved.value = false }, 2000)
  } finally {
    saving.value = false
  }
}

async function approve(bonusId) {
  await approveStreakBonus(props.childId, bonusId)
  const b = bonuses.value.find(x => x.id === bonusId)
  if (b) b.status = 'approved'
}

function statusLabel(s) {
  return { pending: 'Čeká', approved: 'Schváleno' }[s] || s
}
</script>

<style scoped>
.streak-config { font-family: inherit; }
.streak-config h3 { margin-bottom: 1rem; font-size: 1.05rem; }

/* Tabs */
.tabs {
  display: flex;
  gap: 0.25rem;
  margin-bottom: 1.25rem;
  border-bottom: 2px solid #2a2a2a;
  padding-bottom: 0;
}
.tab-btn {
  padding: 0.4rem 0.9rem;
  border: none;
  background: none;
  color: #888;
  font-size: 0.88rem;
  font-weight: 500;
  cursor: pointer;
  border-bottom: 2px solid transparent;
  margin-bottom: -2px;
  border-radius: 4px 4px 0 0;
  transition: color 0.15s, border-color 0.15s;
}
.tab-btn:hover { color: #ccc; }
.tab-btn.active { color: #e94560; border-bottom-color: #e94560; }

/* Sections */
.section { margin-bottom: 1.25rem; }
.section-hint { font-size: 0.8rem; color: #666; margin-bottom: 0.75rem; }

.row {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  margin-bottom: 0.45rem;
  flex-wrap: wrap;
}
.row span { font-size: 0.85rem; color: #666; }

input[type="number"],
input[type="text"] {
  padding: 0.3rem 0.5rem;
  border: 1px solid #333;
  border-radius: 6px;
  background: #1a1a1a;
  color: #e0e0e0;
  font-size: 0.88rem;
  text-align: center;
}
input[type="number"] { width: 68px; }
.input-days  { width: 60px; }
.input-label { width: 150px; text-align: left; font-size: 0.88rem; }

/* Emoji picker */
.emoji-wrap { position: relative; }
.emoji-btn {
  width: 3rem;
  height: 2.1rem;
  font-size: 1.25rem;
  line-height: 1;
  text-align: center;
  background: #1a1a1a;
  border: 1px solid #333;
  border-radius: 6px;
  cursor: pointer;
  padding: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}
.emoji-btn:hover { border-color: #e94560; }

.emoji-picker {
  position: absolute;
  top: calc(100% + 4px);
  left: 0;
  z-index: 100;
  background: #1e1e1e;
  border: 1px solid #333;
  border-radius: 8px;
  padding: 0.5rem;
  width: 320px;
  box-shadow: 0 8px 24px rgba(0,0,0,0.5);
}

.emoji-picker-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.4rem;
  padding-bottom: 0.35rem;
  border-bottom: 1px solid #2a2a2a;
}
.emoji-picker-title {
  font-size: 0.78rem;
  color: #666;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}
.emoji-picker-close {
  background: none;
  border: none;
  color: #888;
  font-size: 1.2rem;
  line-height: 1;
  cursor: pointer;
  padding: 0 0.2rem;
  border-radius: 4px;
}
.emoji-picker-close:hover { color: #e94560; background: #2a2a2a; }

.emoji-picker-grid {
  display: grid;
  grid-template-columns: repeat(8, 1fr);
  gap: 0.25rem;
}

.emoji-option {
  font-size: 1.3rem;
  width: 100%;
  aspect-ratio: 1;
  min-height: 2.4rem;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  background: none;
  border-radius: 6px;
  cursor: pointer;
  padding: 0;
  line-height: 1;
}
.emoji-option:hover { background: #333; }

.btn-remove {
  background: none; border: none; cursor: pointer;
  font-size: 1.1rem; color: #e94560;
  padding: 0 0.2rem; line-height: 1;
}
.btn-add {
  margin-top: 0.25rem;
  padding: 0.3rem 0.75rem;
  border: 1px dashed #444;
  border-radius: 6px;
  background: none;
  color: #888;
  font-size: 0.83rem;
  cursor: pointer;
}
.btn-add:hover { border-color: #e94560; color: #e94560; }

/* Actions */
.actions { display: flex; align-items: center; gap: 0.75rem; margin-top: 0.75rem; }
.btn-cancel {
  padding: 0.45rem 1rem;
  background: #222;
  color: #aaa;
  border: 1px solid #333;
  border-radius: 8px;
  font-size: 0.88rem;
  cursor: pointer;
}
.btn-cancel:hover { color: #fff; }
.btn-save {
  padding: 0.45rem 1.25rem;
  background: #e94560;
  color: #fff;
  border: none;
  border-radius: 8px;
  font-weight: 600;
  font-size: 0.9rem;
  cursor: pointer;
}
.btn-save:disabled { opacity: 0.55; cursor: not-allowed; }
.saved-msg { color: #28a745; font-weight: 600; font-size: 0.88rem; }

/* Bonuses */
.bonuses-section { margin-top: 1.5rem; border-top: 1px solid #2a2a2a; padding-top: 1rem; }
.bonuses-section h4 { font-size: 0.82rem; color: #888; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 0.6rem; }
.bonus-row {
  display: flex; align-items: center; gap: 0.6rem;
  padding: 0.4rem 0; border-bottom: 1px solid #222;
  font-size: 0.88rem; flex-wrap: wrap;
}
.bonus-info { flex: 1; }
.run-dates { color: #666; font-size: 0.8rem; }
.badge { padding: 0.15rem 0.55rem; border-radius: 9999px; font-size: 0.75rem; font-weight: 600; }
.badge-pending  { background: #3a2e00; color: #ffc107; }
.badge-approved { background: #0d2e17; color: #28a745; }
.btn-approve {
  padding: 0.2rem 0.6rem;
  background: #28a745; color: #fff;
  border: none; border-radius: 6px;
  font-size: 0.78rem; cursor: pointer;
}
</style>
