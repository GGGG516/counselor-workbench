import { ref } from 'vue'
import { authApi } from '@/api'

const authReady = ref(false)
const lockEnabled = ref(false)
const isLocked = ref(false)
const passwordHint = ref('')
const autoLockMinutes = ref(15)

let idleTimer = null
let activityBound = false
let lastActivityStamp = 0

function clearIdleTimer() {
  if (idleTimer) {
    clearTimeout(idleTimer)
    idleTimer = null
  }
}

function resetIdleTimer() {
  clearIdleTimer()
  if (!lockEnabled.value || isLocked.value || autoLockMinutes.value <= 0) {
    return
  }
  idleTimer = setTimeout(() => {
    lockNow()
  }, autoLockMinutes.value * 60 * 1000)
}

function onUserActivity() {
  const now = Date.now()
  if (now - lastActivityStamp < 3000) return
  lastActivityStamp = now
  resetIdleTimer()
}

function onGlobalKeydown(e) {
  if (lockEnabled.value && !isLocked.value && e.ctrlKey && e.shiftKey && (e.key === 'L' || e.key === 'l')) {
    e.preventDefault()
    lockNow()
  }
}

function bindActivityListeners() {
  if (activityBound) return
  activityBound = true
  const events = ['mousemove', 'mousedown', 'keydown', 'scroll', 'touchstart']
  events.forEach((evt) => window.addEventListener(evt, onUserActivity, { passive: true }))
  window.addEventListener('keydown', onGlobalKeydown)
}

export function forceLockUI() {
  if (lockEnabled.value) {
    isLocked.value = true
    clearIdleTimer()
  }
}

export async function checkAuthStatus() {
  try {
    const res = await authApi.status()
    lockEnabled.value = !!res.enabled
    isLocked.value = !!res.enabled && !res.unlocked
    passwordHint.value = res.hint || ''
    autoLockMinutes.value = Number(res.auto_lock_minutes ?? 15)
    bindActivityListeners()
    resetIdleTimer()
    return res
  } catch (e) {
    return null
  } finally {
    authReady.value = true
  }
}

export async function lockNow() {
  if (!lockEnabled.value) return
  clearIdleTimer()
  try {
    await authApi.lock()
  } catch (e) {}
  isLocked.value = true
}

export async function unlockWithPassword(password) {
  await authApi.unlock(password)
  isLocked.value = false
  resetIdleTimer()
}

export function usePrivacyLock() {
  return {
    authReady,
    lockEnabled,
    isLocked,
    passwordHint,
    autoLockMinutes,
    checkAuthStatus,
    lockNow,
    unlockWithPassword,
    resetIdleTimer
  }
}
