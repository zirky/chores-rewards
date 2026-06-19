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

function playDing() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)()

    // První tón — vysoký "ding"
    const osc1 = ctx.createOscillator()
    const gain1 = ctx.createGain()
    osc1.connect(gain1)
    gain1.connect(ctx.destination)
    osc1.type = 'sine'
    osc1.frequency.setValueAtTime(1046, ctx.currentTime)        // C6
    osc1.frequency.exponentialRampToValueAtTime(1318, ctx.currentTime + 0.08) // E6
    gain1.gain.setValueAtTime(0.35, ctx.currentTime)
    gain1.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.5)
    osc1.start(ctx.currentTime)
    osc1.stop(ctx.currentTime + 0.5)

    // Druhý tón — očko navíč (+80ms)
    const osc2 = ctx.createOscillator()
    const gain2 = ctx.createGain()
    osc2.connect(gain2)
    gain2.connect(ctx.destination)
    osc2.type = 'sine'
    osc2.frequency.setValueAtTime(1568, ctx.currentTime + 0.08) // G6
    gain2.gain.setValueAtTime(0.0, ctx.currentTime)
    gain2.gain.setValueAtTime(0.25, ctx.currentTime + 0.08)
    gain2.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.6)
    osc2.start(ctx.currentTime)
    osc2.stop(ctx.currentTime + 0.6)

    // Uvolnění kontextu po dohrání
    setTimeout(() => ctx.close(), 800)
  } catch {
    // Web Audio API není podporováno — tiše ignoruj
  }
}

async function submit(taskId) {
  if (loading.value || submitted.value.has(taskId)) return
  loading.value = taskId
  try {
    await submitCompletion(props.childId, taskId)
    submitted.value = new Set([...submitted.value, taskId])
    playDing()
    emit('submitted')
  } catch (e) {
    alert('Chyba při odesílání: ' + e.message)
  } finally {
    loading.value = null
  }
}
</script>

<style scoped>
.chore-list { list-style: none; }
.chore-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.85rem 0;
  border-bottom: 1px solid #eee;
}
.chore-item:last-child { border-bottom: none; }
.chore-info { display: flex; flex-direction: column; gap: 0.2rem; }
.chore-name   { font-weight: 600; font-size: 1rem; }
.chore-reward { color: #e94560; font-size: 0.85rem; }
.btn {
  padding: 0.45rem 1.1rem;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  font-size: 0.9rem;
  font-weight: 600;
  transition: opacity 0.2s, background 0.3s;
  min-width: 96px;
}
.btn:hover:not(:disabled) { opacity: 0.85; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary { background: #e94560; color: white; }
.btn-success { background: #28a745 !important; }
</style>
