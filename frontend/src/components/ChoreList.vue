<template>
  <ul class="chore-list">
    <li v-for="task in tasks" :key="task.id" class="chore-item">
      <div class="chore-info">
        <span class="chore-name">{{ task.title || task.name }}</span>
        <span class="chore-reward">⚡ {{ task.reward_czk }} CZK</span>
      </div>
      <button
        class="btn btn-primary"
        :class="{ 'btn-success': submitted.has(task.id) }"
        :disabled="submitted.has(task.id) || loading === task.id"
        @click="submit(task.id)"
      >
        <span v-if="loading === task.id">Odesílám…</span>
        <span v-else-if="submitted.has(task.id)">Odesáno ✓</span>
        <span v-else>Hotovo!</span>
      </button>
    </li>
  </ul>
</template>

<script setup>
import { ref } from 'vue'
import { submitCompletion } from '../api.js'

const props = defineProps({
  tasks:   { type: Array,  default: () => [] },
  childId: { type: Number, required: true }
})
const emit = defineEmits(['submitted'])

const submitted = ref(new Set())
const loading   = ref(null)

function playFanfare() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)()
    const master = ctx.createGain()
    master.gain.setValueAtTime(0.28, ctx.currentTime)
    master.connect(ctx.destination)

    function note(freq, startTime, duration, type = 'triangle') {
      const osc  = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.connect(gain)
      gain.connect(master)
      osc.type = type
      osc.frequency.setValueAtTime(freq, startTime)
      gain.gain.setValueAtTime(0.001, startTime)
      gain.gain.linearRampToValueAtTime(1.0, startTime + 0.03)
      gain.gain.setValueAtTime(1.0, startTime + duration - 0.05)
      gain.gain.exponentialRampToValueAtTime(0.001, startTime + duration)
      osc.start(startTime)
      osc.stop(startTime + duration + 0.05)
    }

    const t = ctx.currentTime
    // 1. tón – krátký
    note(440, t + 0.00, 0.18)
    // 2. tón – delší + harmonie oktávy výše
    note(660, t + 0.22, 0.65)
    note(660 * 2, t + 0.22, 0.65, 'sine')
    setTimeout(() => ctx.close(), 1200)
  } catch {}
}

async function submit(taskId) {
  if (loading.value || submitted.value.has(taskId)) return
  loading.value = taskId
  try {
    await submitCompletion(props.childId, taskId)
    submitted.value = new Set([...submitted.value, taskId])
    playFanfare()
    emit('submitted')
  } catch (e) {
    alert('Chyba při odesílání: ' + e.message)
  } finally {
    loading.value = null
  }
}
</script>

<style scoped>
.chore-list {
  list-style: none;
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 0.5rem;
}
@media (max-width: 540px) {
  .chore-list { grid-template-columns: 1fr; }
}
.chore-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.75rem 1rem;
  border-radius: 10px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  gap: 0.5rem;
}
.chore-info { display: flex; flex-direction: column; gap: 0.2rem; min-width: 0; }
.chore-name   { font-weight: 600; font-size: 0.95rem; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.chore-reward { color: var(--accent); font-size: 0.82rem; }
.btn {
  padding: 0.4rem 0.9rem;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  font-size: 0.85rem;
  font-weight: 600;
  transition: opacity 0.2s, background 0.3s;
  min-width: 88px;
  flex-shrink: 0;
}
.btn:hover:not(:disabled) { opacity: 0.85; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary { background: var(--accent); color: white; }
.btn-success { background: #28a745 !important; }
</style>
