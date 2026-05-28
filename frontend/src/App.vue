<template>
  <div id="app">
    <nav class="navbar">
      <span class="brand">🏠 Chores & Rewards</span>
      <div class="nav-links">
        <button :class="{active: view==='child'}" @click="view='child'">👦 Dítě</button>
        <button :class="{active: view==='parent'}" @click="view='parent'">👨 Rodič</button>
      </div>
    </nav>
    <main>
      <ChildView v-if="view==='child'" />
      <ParentView v-else />
    </main>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import ChildView from './views/ChildView.vue'
import ParentView from './views/ParentView.vue'

const view = ref('child')
</script>

<style>
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: 'Segoe UI', sans-serif; background: #f0f2f5; color: #333; }
#app { min-height: 100vh; }
.navbar {
  background: #1a1a2e;
  color: white;
  padding: 1rem 2rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.brand { font-size: 1.4rem; font-weight: bold; }
.nav-links button {
  background: transparent;
  border: 2px solid #fff;
  color: white;
  padding: 0.4rem 1.2rem;
  border-radius: 20px;
  cursor: pointer;
  margin-left: 0.5rem;
  font-size: 1rem;
  transition: background 0.2s;
}
.nav-links button.active,
.nav-links button:hover {
  background: #e94560;
  border-color: #e94560;
}
main { max-width: 900px; margin: 2rem auto; padding: 0 1rem; }
.card {
  background: white;
  border-radius: 12px;
  padding: 1.5rem;
  margin-bottom: 1.5rem;
  box-shadow: 0 2px 8px rgba(0,0,0,0.08);
}
h2 { margin-bottom: 1rem; color: #1a1a2e; }
.btn {
  padding: 0.5rem 1.2rem;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  font-size: 0.95rem;
  font-weight: 600;
  transition: opacity 0.2s;
}
.btn:hover { opacity: 0.85; }
.btn-primary { background: #e94560; color: white; }
.btn-success { background: #28a745; color: white; }
.btn-danger { background: #dc3545; color: white; }
.btn-secondary { background: #6c757d; color: white; }
.badge {
  display: inline-block;
  padding: 0.2rem 0.6rem;
  border-radius: 12px;
  font-size: 0.8rem;
  font-weight: 600;
}
.badge-pending { background: #fff3cd; color: #856404; }
.badge-approved { background: #d1e7dd; color: #0f5132; }
.badge-rejected { background: #f8d7da; color: #842029; }
.badge-settled { background: #cfe2ff; color: #084298; }
</style>
