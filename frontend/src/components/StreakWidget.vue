<template>
  <div class="streak-card">
    <!-- Header -->
    <div class="streak-header">
      <span class="streak-title">HERNÍ STREAK</span>
      <button class="theme-toggle" @click="$emit('toggle-theme')" aria-label="Přepnout motiv">🌙</button>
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
        <span v-if="nextRankLabel" class="rank-hint">Další: {{ nextRankLabel }}</span>
      </div>
    </div>

    <!-- 7-day bar chart -->
    <div class="days-section">
      <div class="days-label">POSLEDNÍCH 7 DNÍ</div>
      <div class="days-grid">
        <div v-for="d in daysData" :key="d.date" class="day-col">
          <div class="day-bar-wrap">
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

    <!-- 2 stat boxes -->
    <div class="stats-grid">
      <div class="stat-box">
        <div class="stat-val teal">{{ todayDone }}</div>
        <div class="stat-lbl">Dnes hotovo</div>
      </div>
      <div class="stat-box">
        <div class="stat-val gold">{{ todayPending }}</div>
        <div class="stat-lbl">Čeká<br>schválení</div>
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

    <!-- Estimated bonus -->
    <div v-if="bonusPreview > 0" class="bonus-row">
      <span class="bonus-label">⚡ Odhadovaný bonus</span>
      <span class="bonus-val">{{ bonusPreview }} sats</span>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted } from 'vue'
import { useStreak } from '../composables/useStreak.js'

const props = defineProps({
  childId: { type: Number, required: true },
  demo:    { type: Boolean, default: false }
})

defineEmits(['toggle-theme'])

const {
  streak, rank, nextMilestone, bonusPreview, daysData,
  todayDone, todayPending, progressPct,
  streakLabel, nextRankLabel,
  barHeight, isToday, dayName,
  load, reload, startAutoRefresh, stopAutoRefresh,
} = useStreak(props.childId, { demo: props.demo })

defineExpose({ reload })

onMounted(() => { load(); startAutoRefresh() })
onUnmounted(stopAutoRefresh)
</script>

<style scoped>
.streak-card {
  background: linear-gradient(145deg, var(--streak-bg-from), var(--streak-bg-to));
  border: 1px solid var(--streak-border);
  border-radius: 16px;
  padding: 1.25rem 1.5rem;
  color: var(--streak-text);
  margin-bottom: 1.5rem;
  position: relative;
  overflow: hidden;
}
.streak-card::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 3px;
  background: linear-gradient(90deg, var(--streak-teal), var(--streak-gold));
}

/* Header */
.streak-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1rem;
}
.streak-title {
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: var(--streak-muted);
  text-transform: uppercase;
}
.theme-toggle {
  background: none;
  border: none;
  cursor: pointer;
  font-size: 1rem;
  color: var(--streak-muted);
  padding: 0;
  line-height: 1;
  opacity: 0.6;
  transition: opacity 0.2s;
}
.theme-toggle:hover { opacity: 1; }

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
  filter: drop-shadow(0 0 10px var(--streak-flame-glow));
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
  background: linear-gradient(135deg, var(--streak-gold), var(--streak-gold-light));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}
.streak-label {
  font-size: 0.8rem;
  color: var(--streak-muted);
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
  color: var(--streak-gold);
  background: var(--streak-gold-bg);
  border: 1px solid var(--streak-gold-border);
  border-radius: 999px;
  padding: 0.25rem 0.75rem;
}
.rank-hint {
  font-size: 0.72rem;
  color: var(--streak-muted);
}

/* Days grid */
.days-section { margin-bottom: 1.25rem; }
.days-label {
  font-size: 0.7rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: var(--streak-muted);
  text-transform: uppercase;
  margin-bottom: 0.5rem;
}
.days-grid {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 6px;
  align-items: end;
  margin-bottom: 0.4rem;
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
}
.day-bar {
  width: 100%;
  border-radius: 3px 3px 0 0;
  min-height: 4px;
  transition: height 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}
.day-bar.done    { background: var(--streak-teal); }
.day-bar.today   {
  background: linear-gradient(180deg, var(--streak-gold), var(--streak-teal));
  box-shadow: 0 0 8px var(--streak-teal-glow);
}
.day-bar.pending { background: var(--streak-pending-bar); }
.day-bar.empty   { background: var(--streak-empty-bar); border-radius: 3px; }
.day-dot {
  width: 5px; height: 5px;
  border-radius: 50%;
  background: var(--streak-teal);
  opacity: 0;
}
.day-dot.active { opacity: 1; }
.day-name {
  font-size: 0.65rem;
  color: var(--streak-faint);
  text-transform: uppercase;
}
.day-name.today { color: var(--streak-teal); font-weight: 700; }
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
  color: var(--streak-muted);
}
.legend-dot {
  width: 8px; height: 8px;
  border-radius: 2px;
}
.legend-dot.done    { background: var(--streak-teal); }
.legend-dot.pending { background: var(--streak-pending-bar); }

/* Stat boxes */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 0.6rem;
  margin-bottom: 1.25rem;
}
.stat-box {
  background: var(--streak-stat-bg);
  border: 1px solid var(--streak-stat-border);
  border-radius: 12px;
  padding: 0.75rem 0.6rem;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}
.stat-val {
  font-size: 1.8rem;
  font-weight: 800;
  line-height: 1;
}
.stat-val.teal { color: var(--streak-teal); }
.stat-val.gold { color: var(--streak-gold); }
.stat-lbl {
  font-size: 0.72rem;
  color: var(--streak-muted);
  line-height: 1.3;
}

/* Milestone */
.milestone-section { margin-bottom: 0.75rem; }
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
  color: var(--streak-muted);
  text-transform: uppercase;
}
.milestone-reward {
  font-size: 0.82rem;
  font-weight: 700;
  color: var(--streak-gold);
}
.progress-track {
  height: 6px;
  background: var(--streak-track-bg);
  border-radius: 999px;
  overflow: hidden;
  margin-bottom: 0.35rem;
}
.progress-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--streak-teal), var(--streak-gold));
  transition: width 0.8s cubic-bezier(0.16, 1, 0.3, 1);
}
.milestone-meta {
  display: flex;
  justify-content: space-between;
  font-size: 0.72rem;
  color: var(--streak-faint);
}
.milestone-max {
  font-size: 0.9rem;
  color: var(--streak-gold);
  margin-bottom: 0.75rem;
}

/* Bonus row */
.bonus-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: var(--streak-stat-bg);
  border-radius: 12px;
  padding: 0.65rem 1rem;
  margin-top: 0.25rem;
}
.bonus-label {
  font-size: 0.82rem;
  color: var(--streak-muted);
}
.bonus-val {
  font-size: 1.1rem;
  font-weight: 800;
  color: var(--streak-teal);
}
</style>
