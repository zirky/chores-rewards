<template>
  <div class="streak-widget" v-if="!loading">
    <!-- header -->
    <div class="sw-header">
      <span class="sw-label">HERNÍ STREAK</span>
    </div>

    <!-- flame + count -->
    <div class="sw-main">
      <div class="sw-flame" :class="{ 'sw-flame--active': streak > 0 }">
        <span class="flame-emoji">🔥</span>
      </div>
      <div class="sw-count">
        <span class="sw-number" :class="{ 'sw-number--at-risk': streakAtRisk }">{{ displayStreak }}</span>
        <span class="sw-unit" v-if="streakAtRisk" class="sw-unit--warning">pozor, hrozí přerušení!</span>
        <span class="sw-unit" v-else>{{ streakLabel }}</span>
      </div>
      <div class="sw-rank" v-if="streak > 0">
        <span class="sw-rank-badge">{{ rank.icon }} {{ rank.label }}</span>
        <span class="sw-rank-next" v-if="nextRankLabel">Další: {{ nextRankLabel }}</span>
      </div>
    </div>

    <!-- 7-day bars -->
    <div class="sw-bars-section">
      <div class="sw-bars-label">POSLEDNÍCH 7 DNÍ</div>
      <div class="sw-bars">
        <div
          v-for="d in daysData"
          :key="d.date"
          class="sw-bar-col"
          :class="{ 'sw-bar-col--today': isToday(d.date) }"
        >
          <div class="sw-bar-wrap">
            <div
              class="sw-bar sw-bar--approved"
              :style="{ height: barHeight(d.count) + 'px' }"
            ></div>
            <div
              class="sw-bar sw-bar--pending"
              :style="{ height: barHeight(d.pending) + 'px' }"
              v-if="d.pending > 0"
            ></div>
          </div>
          <span class="sw-bar-day">{{ dayName(d.date) }}</span>
        </div>
      </div>
      <div class="sw-legend">
        <span class="sw-legend-dot sw-legend-dot--approved"></span> Schráleno
        <span class="sw-legend-dot sw-legend-dot--pending"></span> Čeká na schrálení
      </div>
    </div>

    <!-- stats -->
    <div class="sw-stats">
      <div class="sw-stat">
        <span class="sw-stat-val">{{ todayDone }}</span>
        <span class="sw-stat-lbl">Dnes hotovo</span>
      </div>
      <div class="sw-stat">
        <span class="sw-stat-val">{{ todayPending }}</span>
        <span class="sw-stat-lbl">Čeká<br>schrálení</span>
      </div>
    </div>

    <!-- milestone progress -->
    <div class="sw-milestone" v-if="nextMilestone">
      <div class="sw-milestone-header">
        <span class="sw-milestone-title">DALŠÍ MILESTONE</span>
        <span class="sw-milestone-reward">⚡ {{ nextMilestone.base_sats }} sats za {{ nextMilestone.days }} dny</span>
      </div>
      <div class="sw-progress-bar">
        <div class="sw-progress-fill" :style="{ width: progressPct + '%' }"></div>
      </div>
      <div class="sw-milestone-meta">
        <span>{{ streak }} / {{ nextMilestone.days }} dní</span>
        <span>{{ Math.max(0, nextMilestone.days - streak) }} dny zbývají</span>
      </div>
    </div>

    <!-- bonus preview -->
    <div class="sw-bonus" v-if="bonusPreview > 0">
      <span class="sw-bonus-label">⚡ Odhadovaný bonus</span>
      <span class="sw-bonus-val">{{ bonusPreview }} sats</span>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onUnmounted } from 'vue'
import { useStreak } from '../composables/useStreak.js'

const props = defineProps({
  childId: { type: Number, required: true }
})

const {
  streak, rank, nextMilestone, bonusPreview,
  daysData, loading,
  todayDone, todayPending, progressPct,
  streakLabel, nextRankLabel,
  streakAtRisk, displayStreak,
  barHeight, isToday, dayName,
  load, reload, startAutoRefresh, stopAutoRefresh,
} = useStreak(props.childId)

onMounted(() => { load(); startAutoRefresh() })
onUnmounted(() => stopAutoRefresh())

defineExpose({ reload })
</script>

<style scoped>
.streak-widget {
  background: var(--streak-bg, var(--surface));
  border: 1px solid var(--streak-border, var(--border));
  border-radius: 16px;
  padding: 1.25rem 1.5rem;
  margin-bottom: 1.5rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  position: relative;
  overflow: hidden;
}
.streak-widget::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 3px;
  background: linear-gradient(90deg, var(--streak-accent1, #4ecdc4), var(--streak-accent2, #f9a825));
}
.sw-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.sw-label {
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.1em;
  color: var(--streak-muted, var(--text-muted));
  text-transform: uppercase;
}
.sw-main {
  display: flex;
  align-items: center;
  gap: 1rem;
}
.sw-flame { font-size: 2.5rem; line-height: 1; filter: grayscale(1) opacity(.3); transition: filter .3s; }
.sw-flame--active { filter: none; }
.sw-count { display: flex; flex-direction: column; }
.sw-number { font-size: 2.4rem; font-weight: 800; color: var(--streak-text, var(--text)); line-height: 1; }
.sw-number--at-risk { color: var(--streak-pending, #f9a825); }
.sw-unit   { font-size: 0.8rem; color: var(--streak-muted, var(--text-muted)); }
.sw-unit--warning { font-size: 0.8rem; color: var(--streak-pending, #f9a825); font-weight: 600; }
.sw-rank   { margin-left: auto; text-align: right; }
.sw-rank-badge {
  display: inline-block;
  background: var(--streak-rank-bg, rgba(249,168,37,.15));
  color: var(--streak-rank-text, #f9a825);
  border: 1px solid var(--streak-rank-border, rgba(249,168,37,.3));
  border-radius: 9999px;
  padding: 0.25rem 0.75rem;
  font-size: 0.85rem;
  font-weight: 700;
}
.sw-rank-next { display: block; font-size: 0.72rem; color: var(--streak-muted, var(--text-muted)); margin-top: 0.25rem; }

.sw-bars-section { display: flex; flex-direction: column; gap: 0.5rem; }
.sw-bars-label { font-size: 0.7rem; font-weight: 700; letter-spacing: 0.08em; color: var(--streak-muted, var(--text-muted)); text-transform: uppercase; }
.sw-bars {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 4px;
  align-items: flex-end;
  height: 68px;
}
.sw-bar-col {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
  height: 100%;
}
.sw-bar-wrap { display: flex; flex-direction: column; justify-content: flex-end; gap: 2px; width: 100%; }
.sw-bar {
  width: 100%;
  border-radius: 3px 3px 0 0;
  min-height: 4px;
  transition: height .3s ease;
}
.sw-bar--approved { background: var(--streak-bar, #4ecdc4); }
.sw-bar--pending  { background: var(--streak-pending, #f9a825); }
.sw-bar-col--today .sw-bar--approved { background: var(--streak-bar-today, #26a69a); }
.sw-bar-day {
  font-size: 0.65rem;
  color: var(--streak-muted, var(--text-muted));
  white-space: nowrap;
}
.sw-bar-col--today .sw-bar-day { color: var(--streak-bar, #4ecdc4); font-weight: 700; }

.sw-legend { display: flex; align-items: center; gap: 0.75rem; font-size: 0.72rem; color: var(--streak-muted, var(--text-muted)); }
.sw-legend-dot { display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 2px; }
.sw-legend-dot--approved { background: var(--streak-bar, #4ecdc4); }
.sw-legend-dot--pending  { background: var(--streak-pending, #f9a825); }

.sw-stats {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.75rem;
}
.sw-stat {
  background: var(--streak-stat-bg, rgba(255,255,255,.04));
  border-radius: 10px;
  padding: 0.75rem 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}
.sw-stat-val { font-size: 1.8rem; font-weight: 800; color: var(--streak-text, var(--text)); line-height: 1; }
.sw-stat-lbl { font-size: 0.72rem; color: var(--streak-muted, var(--text-muted)); text-transform: uppercase; letter-spacing: 0.04em; }

.sw-milestone { display: flex; flex-direction: column; gap: 0.4rem; }
.sw-milestone-header { display: flex; justify-content: space-between; align-items: center; }
.sw-milestone-title  { font-size: 0.7rem; font-weight: 700; letter-spacing: 0.08em; color: var(--streak-muted, var(--text-muted)); text-transform: uppercase; }
.sw-milestone-reward { font-size: 0.85rem; font-weight: 700; color: var(--streak-pending, #f9a825); }
.sw-progress-bar {
  height: 6px;
  background: var(--streak-stat-bg, rgba(255,255,255,.08));
  border-radius: 9999px;
  overflow: hidden;
}
.sw-progress-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--streak-accent1, #4ecdc4), var(--streak-accent2, #f9a825));
  border-radius: 9999px;
  transition: width .4s ease;
}
.sw-milestone-meta {
  display: flex;
  justify-content: space-between;
  font-size: 0.75rem;
  color: var(--streak-muted, var(--text-muted));
}

.sw-bonus {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: var(--streak-stat-bg, rgba(255,255,255,.04));
  border-radius: 10px;
  padding: 0.6rem 1rem;
  font-size: 0.9rem;
}
.sw-bonus-label { color: var(--streak-muted, var(--text-muted)); }
.sw-bonus-val   { font-weight: 800; color: var(--streak-accent1, #4ecdc4); font-size: 1rem; }
</style>
