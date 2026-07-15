import { ref, computed } from 'vue'
import { getStreakStatus } from '../api.js'

export function useStreak(childId, { demo = false, autoRefreshMs = 60_000 } = {}) {
  const streak        = ref(0)
  const rank          = ref({ icon: '💤', label: 'Žádný streak' })
  const nextMilestone = ref(null)
  const bonusPreview  = ref(0)
  const daysData      = ref([])
  const monthRuns     = ref(0)
  const levelCounts   = ref([])   // [{ label, icon, count }, ...] — všechny úrovně, seřazené Začátečník→nejvyšší
  const loading       = ref(false)
  const error         = ref(null)

  const todayStr = new Date().toISOString().slice(0, 10)

  const todayData = computed(() =>
    daysData.value.find(d => d.date === todayStr) || { count: 0, pending: 0 }
  )
  const todayDone    = computed(() => todayData.value.count    || 0)
  const todayPending = computed(() => todayData.value.pending  || 0)

  // Hrozí přerušení: streak je aktivní, ale dnes ještě nic není hotovo/čeká
  const streakAtRisk = computed(() =>
    streak.value > 0 && todayDone.value === 0 && todayPending.value === 0
  )

  // Co zobrazit v počítadle: při hrozícím přerušení ukáž aktuální počet + vykřičník
  const displayStreak = computed(() =>
    streakAtRisk.value ? `${streak.value}!` : streak.value
  )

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

  // nextRankLabel se odvozuje ze serverových dat (levelCounts), nikoliv z hardcoded pole.
  // levelCounts je seřazeno od nejnižší po nejvyšší úroveň (Začátečník → nejvyšší).
  // Hledáme aktuální rank a vrátíme label té o jednu vyšší.
  const nextRankLabel = computed(() => {
    const levels = levelCounts.value
    if (!levels.length) return null
    const currentLabel = rank.value.label
    const idx = levels.findIndex(l => l.label === currentLabel)
    if (idx >= 0 && idx < levels.length - 1) return levels[idx + 1].label
    return null
  })

  const maxCount = computed(() => {
    const all = daysData.value.map(d => (d.count || 0) + (d.pending || 0))
    return Math.max(...all, 1)
  })

  function barHeight(count) {
    return Math.max(8, Math.round((count / maxCount.value) * 52))
  }

  function isToday(dateStr) { return dateStr === todayStr }

  const DAY_NAMES = ['Ne', 'Po', 'Út', 'St', 'Čt', 'Pá', 'So']
  function dayName(dateStr) {
    return DAY_NAMES[new Date(dateStr + 'T12:00:00').getDay()]
  }

  async function load() {
    loading.value = true
    error.value   = null
    try {
      const data = await getStreakStatus(childId, demo)
      streak.value        = data.current_streak        ?? 0
      rank.value          = data.rank                  ?? { icon: '💤', label: 'Žádný streak' }
      nextMilestone.value = data.next_milestone        ?? null
      bonusPreview.value  = data.bonus_preview         ?? 0
      daysData.value      = data.days_data             ?? []
      monthRuns.value     = data.month_runs            ?? 0
      levelCounts.value   = data.level_counts          ?? []
    } catch (e) {
      error.value = e.message
    } finally {
      loading.value = false
    }
  }

  // alias pro zpětnou kompatibilitu s ChildView ref.reload()
  const reload = load

  let _timer = null
  function startAutoRefresh() {
    if (autoRefreshMs > 0) {
      _timer = setInterval(load, autoRefreshMs)
    }
  }
  function stopAutoRefresh() {
    if (_timer) { clearInterval(_timer); _timer = null }
  }

  return {
    // state
    streak, rank, nextMilestone, bonusPreview,
    daysData, monthRuns, levelCounts,
    loading, error,
    // computed
    todayDone, todayPending, progressPct,
    streakLabel, nextRankLabel, maxCount,
    streakAtRisk, displayStreak,
    // helpers
    barHeight, isToday, dayName,
    // actions
    load, reload, startAutoRefresh, stopAutoRefresh,
  }
}
