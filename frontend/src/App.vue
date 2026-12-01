<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import ChildView  from './views/ChildView.vue'
import ParentView from './views/ParentView.vue'
import StatsView  from './views/StatsView.vue'
import { getChildrenPublic, childLogin, childLogout, hasChildToken } from './api.js'
import { useTheme } from './composables/useTheme.js'

const { theme, toggle } = useTheme()

const view            = ref('child')
const children        = ref([])
const selectedChild   = ref(null)
const loadingChildren = ref(true)

// PIN dítěte
const pinChild    = ref(null)
const pin         = ref('')
const pinError    = ref('')
const pinBusy     = ref(false)
const pinInput    = ref(null)
const infoMessage = ref('')

let lockTimer = null
let lastChildId = null

function clearLockTimer() {
  if (lockTimer) {
    clearTimeout(lockTimer)
    lockTimer = null
  }
}

function lockExpiredChild() {
  childLogout()
  clearLockTimer()
  selectedChild.value = null
  infoMessage.value = 'Přihlášení vypršelo. Zadej PIN znovu.'
  const expired = children.value.find(c => c.has_pin && c.id === lastChildId)
  if (expired) {
    openPin(expired)
  }
}

function startLockTimer(seconds) {
  clearLockTimer()
  lockTimer = setTimeout(lockExpiredChild, seconds * 1000)
}

function onChildAuthExpired(e) {
  const id = e.detail?.childId
  if (id != null) lastChildId = id
  lockExpiredChild()
}

function resetPinForm() {
  pin.value = ''
  pinError.value = ''
  pinBusy.value = false
}

async function openPin(child) {
  selectedChild.value = null
  pinChild.value = child
  resetPinForm()
  await nextTick()
  pinInput.value?.focus()
}

function selectChild(child) {
  infoMessage.value = ''

  if (child.has_pin && !hasChildToken(child.id)) {
    openPin(child)
    return
  }

  pinChild.value = null
  resetPinForm()
  lastChildId = child.id
  selectedChild.value = child
}

function cancelPin() {
  pinChild.value = null
  infoMessage.value = ''
  resetPinForm()
}

function onPinInput(e) {
  pin.value = e.target.value.replace(/\D/g, '').slice(0, 6)
  e.target.value = pin.value
}

function addDigit(d) {
  if (pin.value.length < 6) pin.value += d
}

function backspace() {
  pin.value = pin.value.slice(0, -1)
}

function clearPin() {
  pin.value = ''
}

async function submitPin() {
  if (!pinChild.value || pin.value.length < 4 || pinBusy.value) return

  pinBusy.value = true
  pinError.value = ''

  try {
    const data = await childLogin(pinChild.value.id, pin.value)
    const child = pinChild.value
    lastChildId = child.id
    pinChild.value = null
    infoMessage.value = ''
    resetPinForm()
    selectedChild.value = child
    startLockTimer(data.expires_in_seconds)
  } catch (e) {
    pinError.value = e.message || 'Nesprávný PIN.'
    pin.value = ''
    pinBusy.value = false
    await nextTick()
    pinInput.value?.focus()
  }
}

async function reloadChildren() {
  try {
    children.value = await getChildrenPublic()
  } catch (e) {}
}

onMounted(async () => {
  window.addEventListener('child-auth-expired', onChildAuthExpired)
  try {
    children.value = await getChildrenPublic()
    if (children.value.length === 1) {
      selectChild(children.value[0])
    }
  } catch (e) {}
  finally {
    loadingChildren.value = false
  }
})

onUnmounted(() => {
  clearLockTimer()
  window.removeEventListener('child-auth-expired', onChildAuthExpired)
})
</script>
