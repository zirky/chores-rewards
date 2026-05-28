<template>
  <ul class="chore-list">
    <li v-for="task in tasks" :key="task.id" class="chore-item">
      <div class="chore-info">
        <span class="chore-name">{{ task.name }}</span>
        <span class="chore-reward">{{ task.reward_czk }} CZK</span>
      </div>
      <button
        class="btn btn-primary"
        :disabled="pending.has(task.id) || loading"
        @click="submit(task.id)"
      >
        {{ pending.has(task.id) ? 'Odesláno ✓' : 'Hotovo!' }}
      </button>
    </li>
  </ul>
</template>

<script setup>
import { ref } from 'vue'
import { submitCompletion } from '../api.js'

const props = defineProps({
  tasks: { type: Array, default: () => [] }
})
const emit = defineEmits(['submitted'])

const pending = ref(new Set())
const loading = ref(false)

async function submit(taskId) {
  loading.value = true
  try {
    await submitCompletion(taskId)
    pending.value = new Set([...pending.value, taskId])
    emit('submitted')
  } catch (e) {
    alert('Chyba: ' + e.message)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.chore-list { list-style: none; }
.chore-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.8rem 0;
  border-bottom: 1px solid #eee;
}
.chore-item:last-child { border-bottom: none; }
.chore-info { display: flex; flex-direction: column; }
.chore-name { font-weight: 600; font-size: 1rem; }
.chore-reward { color: #e94560; font-size: 0.85rem; margin-top: 0.2rem; }
</style>
