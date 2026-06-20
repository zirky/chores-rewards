<template>
  <div class="streak-card">
    <!-- Header -->
    <div class="streak-header">
      <span class="streak-title">HERNÍ STREAK</span>
    </div>

    <!-- Hero row: flame + count + rank -->
    <div class="streak-hero">
      <div class="streak-flame">🔥</div>
      <div class="streak-numbers">
        <div class="streak-count">{{ streak }}</div>
        <div class="streak-label">{{ streakLabel }}</div>
      </div>
      <div class="streak-rank">
        <span class="rank-badge">{{ rank.icon }} {{ rank.label }}</span>
        <span v-if="nextMilestone" class="rank-hint">Další bonus za<br><strong>{{ nextMilestone.days - streak }} dní</strong><br><span class="sats-hint">~{{ bonusPreview }} sats</span></span>
      </div>
    </div>

    <!-- 7-day bar chart -->
    <div class="days-section">
      <div class="days-label">POSLEDNÍCH 7 DNÍ</div>
      <div class="days-grid">
        <div v-for="d in daysData" :key="d.date" class="day-col">
          <div class="day-bar-wrap">
            <!-- stacked: approved bottom, pending top -->
            <div class="day-bar-stack">
              <div
                v-if="d.pending > 0"
                class="day-bar pending"
                :style="{ height: barHeight(d.pending) + 'px' }"
              ></div>
              <div
                class="day-bar"
                :class="d.count > 0 ? (isToday(d.date) ? 'today' : 'done') : 'empty'"
                :style="{ height: d.count > 0 ? barHeight(d.count) + 'px' : '6px' }"
              ></div>
            </div>
          </div>
          <div class="day-dot" :class="{ active: isToday(d.date) }"></div>
          <div class="day-name" :class="{ today: isToday(d.date) }">{{ dayName(d.date) }}</div>
        </div>
      </div>
      <!-- Legend -->
      <div class="legend">
        <span class="legend-item"><span class="legend-dot done"></span> Schváleno</span>
        <span class="legend-item"><span class="legend-dot pending"></span> Čeká na schválení</span>
      </div>
    </div>

    <!-- Milestone progress -->
    <div v-if="nextMilestone" class="milestone-section">
      <div class="milestone-header">
        <span class="milestone-title">DALŠÍ MILESTONE</span>
        <span class="milestone-reward">⚡ {{ nextMilestone.base_sats }} sats za {{ nextMilestone.days }} dny</span>
      </div>
      <div class="progress-track">
        <div class="progress-fill" :style="{ width: progressPct + '%' }"></div>
      </div>
      <div class="milestone-meta">
        <span>{{ streak }} / {{ nextMilestone.days }} dní</span>
        <span>{{ nextMilestone.days - streak }} dny zbývají</span>
      </div>
    </div>
    <div v-else class="milestone-max">🏆 Maximální milestone dosažen!</div>

    <!-- Pending bonuses -->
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

const streak         = ref(0)
const rank           = ref({ icon: '💤', label: 'Žádný streak' })
const nextMilestone  = ref(null)
const bonusPreview   = ref(0)
const daysData       = ref([])
const pendingBonuses = ref([])

const todayStr = new Date().toISOString().slice(0, 10)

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

const streakLabel = computed(() => {
  const s = streak.value
  if (s === 1) return 'den v řadě'
  if (s >= 2 && s <= 4) return 'dny v řadě'
  return 'dní v řadě'
})

const maxCount = computed(() => {
  const all = daysData.value.map(d => (d.count || 0) + (d.pending || 0))
  return Math.max(...all, 1)
})

function barHeight(count) {
  return Math.max(8, Math.round((count / maxCount.value) * 52))
}

function isToday(dateStr) {
  return dateStr === todayStr
}

const DAY_NAMES = ['Ne', 'Po', 'Út', 'St', 'Čt', 'Pá', 'So']
function dayName(dateStr) {
  return DAY_NAMES[new Date(dateStr + 'T12:00:00').getDay()]
}
</script>

<style scoped>
.streak-card {
  background: linear-gradient(145deg, #1c1b19, #201f1d);
  border: 1px solid #393836;
  border-radius: 16px;
  padding: 1.25rem 1.5rem;
  color: #cdccca;
  margin-bottom: 1.5rem;
  position: relative;
  overflow: hidden;
}
.streak-card::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 3px;
  background: linear-gradient(90deg, #4f98a3, #e8af34);
}

/* Header */
.streak-header {
  margin-bottom: 1rem;
}
.streak-title {
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: #797876;
  text-transform: uppercase;
}

/* Hero */
.streak-hero {
  display: flex;
  align-items: center;
  gap: 1rem;
  margin-bottom: 1.25rem;
}
.streak-flame {
  font-size: 2.8rem;
  line-height: 1;
  animation: flicker 2.4s ease-in-out infinite;
  filter: drop-shadow(0 0 10px rgba(232,175,52,0.4));
}
@keyframes flicker {
  0%,100% { transform: scale(1) rotate(-1deg); }
  50%      { transform: scale(1.06) rotate(1deg); }
}
.streak-numbers {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.streak-count {
  font-size: 2.5rem;
  font-weight: 800;
  line-height: 1;
  background: linear-gradient(135deg, #e8af34, #fdab43);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}
.streak-label {
  font-size: 0.8rem;
  color: #797876;
}
.streak-rank {
  margin-left: auto;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  text-align: right;
}
.rank-badge {
  font-size: 0.82rem;
  font-weight: 700;
  color: #e8af34;
  background: rgba(232,175,52,0.12);
  border-radius: 999px;
  padding: 0.2rem 0.65rem;
}
.rank-hint {
  font-size: 0.72rem;
  color: #797876;
  line-height: 1.4;
}
.sats-hint {
  color: #e8af34;
  font-weight: 600;
}

/* Days grid */
.days-section {
  margin-bottom: 1.25rem;
}
.days-label {
  font-size: 0.7rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: #797876;
  text-transform: uppercase;
  margin-bottom: 0.5rem;
}
.days-grid {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 6px;
  align-items: end;
  margin-bottom: 0.5rem;
}
.day-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
}
.day-bar-wrap {
  height: 60px;
  display: flex;
  align-items: flex-end;
  width: 100%;
}
.day-bar-stack {
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 0;
}
.day-bar {
  width: 100%;
  border-radius: 3px 3px 0 0;
  min-height: 4px;
  transition: height 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}
.day-bar.done    { background: #4f98a3; }
.day-bar.today   {
  background: linear-gradient(180deg, #e8af34, #4f98a3);
  box-shadow: 0 0 8px rgba(79,152,163,0.35);
}
.day-bar.pending { background: rgba(232,175,52,0.55); }
.day-bar.empty   { background: rgba(255,255,255,0.07); border-radius: 3px; }
.day-dot {
  width: 5px; height: 5px;
  border-radius: 50%;
  background: #4f98a3;
  opacity: 0;
}
.day-dot.active { opacity: 1; }
.day-name {
  font-size: 0.65rem;
  color: #5a5957;
  text-transform: uppercase;
}
.day-name.today { color: #4f98a3; font-weight: 700; }
.legend {
  display: flex;
  gap: 1rem;
  margin-top: 0.4rem;
}
.legend-item {
  display: flex;
  align-items: center;
  gap: 0.3rem;
  font-size: 0.7rem;
  color: #797876;
}
.legend-dot {
  width: 8px; height: 8px;
  border-radius: 2px;
}
.legend-dot.done    { background: #4f98a3; }
.legend-dot.pending { background: rgba(232,175,52,0.55); }

/* Milestone */
.milestone-section { margin-bottom: 1rem; }
.milestone-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.4rem;
}
.milestone-title {
  font-size: 0.7rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: #797876;
  text-transform: uppercase;
}
.milestone-reward {
  font-size: 0.82rem;
  font-weight: 700;
  color: #e8af34;
}
.progress-track {
  height: 6px;
  background: rgba(255,255,255,0.08);
  border-radius: 999px;
  overflow: hidden;
  margin-bottom: 0.35rem;
}
.progress-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #4f98a3, #e8af34);
  transition: width 0.8s cubic-bezier(0.16, 1, 0.3, 1);
}
.milestone-meta {
  display: flex;
  justify-content: space-between;
  font-size: 0.72rem;
  color: #5a5957;
}
.milestone-max {
  font-size: 0.9rem;
  color: #e8af34;
  margin-bottom: 1rem;
}

/* Pending bonuses */
.pending-bonuses { display: flex; flex-direction: column; gap: 0.4rem; margin-top: 0.5rem; }
.bonus-badge {
  background: rgba(232,175,52,0.1);
  border: 1px solid rgba(232,175,52,0.3);
  border-radius: 8px;
  padding: 0.4rem 0.75rem;
  font-size: 0.78rem;
  color: #e8af34;
}
</style>
