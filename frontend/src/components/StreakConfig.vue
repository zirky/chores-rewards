<template>
  <div class="streak-config">
    <h3>🔥 Nastavení streaku</h3>

    <div class="section">
      <h4>Milníky</h4>
      <div v-for="(m, i) in milestones" :key="i" class="row">
        <input type="number" v-model.number="m.days" min="1" placeholder="Dní" />
        <span>dní →</span>
        <input type="number" v-model.number="m.base_sats" min="1" placeholder="Sats" />
        <span>sats</span>
        <button class="btn-remove" @click="milestones.splice(i, 1)">🗑</button>
      </div>
      <button class="btn-add" @click="milestones.push({ days: 0, base_sats: 0 })">+ Přidat milník</button>
    </div>

    <div class="section">
      <h4>Multiplikátory (průměr úkolů/den)</h4>
      <div v-for="(m, i) in multipliers" :key="i" class="row">
        <span>≥</span>
        <input type="number" v-model.number="m.min_avg" step="0.1" min="0" placeholder="Průměr" />
        <span>úkolů/den →</span>
        <input type="number" v-model.number="m.factor" step="0.1" min="1" placeholder="Faktor" />
        <span>×</span>
        <button class="btn-remove" @click="multipliers.splice(i, 1)">🗑</button>
      </div>
      <button class="btn-add" @click="multipliers.push({ min_avg: 0, factor: 1 })">+ Přidat hranici</button>
    </div>

    <div class="actions">
      <button class="btn-save" :disabled="saving" @click="save">
        {{ saving ? 'Ukládám…' : '💾 Uložit nastavení' }}
      </button>
      <span v-if="saved" class="saved-msg">✓ Uloženo</span>
    </div>

    <!-- Přehled čekajících bonusů -->
    <div class="section" v-if="bonuses.length">
      <h4>Čekající streak bonusy</h4>
      <div v-for="b in bonuses" :key="b.id" class="bonus-row">
        <span>{{ b.streak_days }} dní · {{ b.avg_per_day }}×avg · <strong>{{ b.sats }} sats</strong></span>
        <span class="badge" :class="'badge-' + b.status">{{ statusLabel(b.status) }}</span>
        <button v-if="b.status === 'pending'" class="btn-approve" @click="approve(b.id)">✓ Schválit</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { getStreakConfig, saveStreakConfig, getStreakBonuses, approveStreakBonus } from '../api.js'

const props = defineProps({
  childId: { type: Number, required: true }
})

const milestones  = ref([])
const multipliers = ref([])
const bonuses     = ref([])
const saving      = ref(false)
const saved       = ref(false)

onMounted(async () => {
  try {
    const cfg = await getStreakConfig(props.childId)
    milestones.value  = cfg.milestones
    multipliers.value = cfg.multipliers
  } catch {}
  try {
    bonuses.value = await getStreakBonuses(props.childId)
  } catch {}
})

async function save() {
  saving.value = true
  try {
    await saveStreakConfig(props.childId, {
      milestones:  milestones.value,
      multipliers: multipliers.value
    })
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
.streak-config h3 { margin-bottom: 1.25rem; font-size: 1.1rem; }
.section { margin-bottom: 1.5rem; }
.section h4 { font-size: 0.9rem; color: #888; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 0.75rem; }
.row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 0.5rem;
  flex-wrap: wrap;
}
.row input {
  width: 72px;
  padding: 0.3rem 0.5rem;
  border: 1px solid #ddd;
  border-radius: 6px;
  font-size: 0.9rem;
  text-align: center;
}
.row span { font-size: 0.88rem; color: #555; }
.btn-remove { background: none; border: none; cursor: pointer; font-size: 1rem; color: #e94560; padding: 0 0.25rem; }
.btn-add {
  margin-top: 0.25rem;
  padding: 0.3rem 0.75rem;
  border: 1px dashed #aaa;
  border-radius: 6px;
  background: none;
  color: #555;
  font-size: 0.85rem;
  cursor: pointer;
}
.btn-add:hover { border-color: #e94560; color: #e94560; }
.actions { display: flex; align-items: center; gap: 1rem; margin-top: 0.5rem; }
.btn-save {
  padding: 0.5rem 1.25rem;
  background: #e94560;
  color: #fff;
  border: none;
  border-radius: 8px;
  font-weight: 600;
  cursor: pointer;
}
.btn-save:disabled { opacity: 0.6; cursor: not-allowed; }
.saved-msg { color: #28a745; font-weight: 600; font-size: 0.9rem; }
.bonus-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.5rem 0;
  border-bottom: 1px solid #f0f0f0;
  font-size: 0.9rem;
  flex-wrap: wrap;
}
.badge { padding: 0.2rem 0.6rem; border-radius: 9999px; font-size: 0.78rem; font-weight: 600; }
.badge-pending  { background: #fff3cd; color: #856404; }
.badge-approved { background: #d4edda; color: #155724; }
.btn-approve {
  padding: 0.2rem 0.6rem;
  background: #28a745;
  color: #fff;
  border: none;
  border-radius: 6px;
  font-size: 0.8rem;
  cursor: pointer;
}
</style>
