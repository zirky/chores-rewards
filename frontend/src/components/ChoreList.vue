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

    // Helper: přehrá jeden tón
    function note(freq, startTime, duration, type = 'triangle') {
      const osc  = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.connect(gain)
      gain.connect(master)
      osc.type = type
      osc.frequency.setValueAtTime(freq, startTime)
      // Attack
      gain.gain.setValueAtTime(0.001, startTime)
      gain.gain.linearRampToValueAtTime(1.0, startTime + 0.03)
      // Sustain + release
      gain.gain.setValueAtTime(1.0, startTime + duration - 0.05)
      gain.gain.exponentialRampToValueAtTime(0.001, startTime + duration)
      osc.start(startTime)
      osc.stop(startTime + duration + 0.05)
    }

    const t = ctx.currentTime

    // Ta  -  Da  -  DAAAA!
    // G4     B4     D5 (chord G major)
    note(392,  t + 0.00, 0.15)   // G4  – krátce
    note(493,  t + 0.13, 0.15)   // B4  – krátce
    note(587,  t + 0.26, 0.55)   // D5  – dlouze, vyvrcholení

    // Přidej alikvóty pro bohatší zvuk na finálním tónu
    note(587 * 2, t + 0.26, 0.55, 'sine')  // D6 oktáva, tišší

    setTimeout(() => ctx.close(), 1200)
  } catch {
    // Web Audio API nepodporóváno
  }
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
