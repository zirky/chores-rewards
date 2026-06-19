<template>
  <div class="streak-card">
    <div class="streak-top">
      <div class="streak-flame">
        <span class="rank-icon">{{ rank.icon }}</span>
        <span class="streak-count">{{ streak }}</span>
      </div>
      <div class="streak-info">
        <div class="rank-label">{{ rank.label }}</div>
        <div class="streak-sub">{{ streak === 1 ? 'den v řadě' : streak >= 2 && streak <= 4 ? 'dny v řadě' : 'dní v řadě' }}</div>
      </div>
    </div>

    <!-- Progress bar do dalšího milníku -->
    <div v-if="nextMilestone" class="milestone-bar">
      <div class="milestone-label">
        <span>{{ streak }} / {{ nextMilestone.days }} dní</span>
        <span class="milestone-reward">→ {{ bonusPreview }} sats</span>
      </div>
      <div class="bar-bg">
        <div class="bar-fill" :style="{ width: progressPct + '%' }"></div>
      </div>
    </div>
    <div v-else class="milestone-max">
      🏆 Maximální milestone dosažen!
    </div>

    <!-- Mini graf posledních 7 dní -->
    <div class="days-grid">
      <div v-for="d in daysData" :key="d.date" class="day-col">
        <div class="day-bar-wrap">
          <div
            class="day-bar"
            :class="d.count === 0 ? 'empty' : d.count >= 2 ? 'full' : 'partial'"
            :style="{ height: d.count === 0 ? '6px' : Math.min(d.count * 18, 54) + 'px' }"
          ></div>
        </div>
        <span class="day-label">{{ dayName(d.date) }}</span>
        <span class="day-count">{{ d.count > 0 ? d.count : '–' }}</span>
      </div>
    </div>

    <!-- Pending bonusy -->
    <div v-if="pendingBonuses.length" class="pending-bonuses">
      <div v-for="b in pendingBonuses" :key="b.id" class="bonus-badge">
        ⏳ Streak bonus {{ b.sats }} sats čeká na výplatu
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { getStreakStatus, getStreakBonuses } from '../api.js'

const props = defineProps({
  childId: { type: Number, required: true },
  demo:    { type: Boolean, default: false }
})

const streak        = ref(0)
const rank          = ref({ icon: '💤', label: 'Žádný streak' })
const nextMilestone = ref(null)
const bonusPreview  = ref(0)
const daysData      = ref([])
const pendingBonuses = ref([])

onMounted(async () => {
  try {
    const data = await getStreakStatus(props.childId, props.demo)
    streak.value        = data.current_streak
    rank.value          = data.rank
    nextMilestone.value = data.next_milestone
    bonusPreview.value  = data.bonus_preview || 0
    daysData.value      = data.days_data || []
  } catch {}

  try {
    const bonuses = await getStreakBonuses(props.childId)
    pendingBonuses.value = bonuses.filter(b => b.status === 'pending')
  } catch {}
})

const progressPct = computed(() => {
  if (!nextMilestone.value) return 100
  return Math.min(Math.round((streak.value / nextMilestone.value.days) * 100), 100)
})

const DAY_NAMES = ['Ne', 'Po', 'Út', 'St', 'Čt', 'Pá', 'So']
function dayName(dateStr) {
  return DAY_NAMES[new Date(dateStr + 'T12:00:00').getDay()]
}
</script>

<style scoped>
.streak-card {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
  border-radius: 16px;
  padding: 1.25rem 1.5rem;
  color: #fff;
  margin-bottom: 1.5rem;
}
.streak-top {
  display: flex;
  align-items: center;
  gap: 1rem;
  margin-bottom: 1rem;
}
.streak-flame {
  display: flex;
  align-items: baseline;
  gap: 0.25rem;
  line-height: 1;
}
.rank-icon   { font-size: 2.2rem; }
.streak-count { font-size: 3rem; font-weight: 800; color: #ffd700; line-height: 1; }
.rank-label  { font-size: 1rem; font-weight: 700; color: #ffd700; }
.streak-sub  { font-size: 0.8rem; color: #aaa; margin-top: 0.1rem; }

.milestone-bar { margin-bottom: 1rem; }
.milestone-label {
  display: flex;
  justify-content: space-between;
  font-size: 0.8rem;
  color: #ccc;
  margin-bottom: 0.3rem;
}
.milestone-reward { color: #ffd700; font-weight: 600; }
.bar-bg   { background: rgba(255,255,255,0.15); border-radius: 99px; height: 8px; overflow: hidden; }
.bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #e94560, #ffd700);
  border-radius: 99px;
  transition: width 0.6s ease;
}
.milestone-max { font-size: 0.9rem; color: #ffd700; margin-bottom: 1rem; }

.days-grid {
  display: flex;
  justify-content: space-between;
  gap: 0.25rem;
  margin-top: 0.5rem;
}
.day-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.2rem;
  flex: 1;
}
.day-bar-wrap {
  height: 54px;
  display: flex;
  align-items: flex-end;
}
.day-bar {
  width: 100%;
  min-width: 16px;
  border-radius: 4px 4px 0 0;
  transition: height 0.4s ease;
}
.day-bar.empty   { background: rgba(255,255,255,0.1); }
.day-bar.partial { background: #e94560; }
.day-bar.full    { background: #ffd700; }
.day-label { font-size: 0.7rem; color: #888; }
.day-count { font-size: 0.75rem; color: #ccc; font-weight: 600; }

.pending-bonuses { margin-top: 1rem; display: flex; flex-direction: column; gap: 0.4rem; }
.bonus-badge {
  background: rgba(255, 215, 0, 0.15);
  border: 1px solid rgba(255, 215, 0, 0.4);
  border-radius: 8px;
  padding: 0.4rem 0.75rem;
  font-size: 0.82rem;
  color: #ffd700;
}
</style>
