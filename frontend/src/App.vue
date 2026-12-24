<template>
  <div v-if="!authReady" class="boot-screen"></div>
  <LockScreen v-else-if="isLocked" />
  <router-view v-else />
</template>

<script setup>
import { onMounted, watch } from 'vue'
import LockScreen from '@/components/LockScreen.vue'
import { registerLockedHandler } from '@/api'
import { useTheme } from '@/composables/useTheme'
import { usePrivacyLock, forceLockUI } from '@/composables/usePrivacyLock'

const { syncThemeFromServer, setTheme, setTeacherNameLocal } = useTheme()
const { authReady, isLocked, checkAuthStatus } = usePrivacyLock()

registerLockedHandler(() => {
  forceLockUI()
})

watch(isLocked, (locked) => {
  if (!locked) {
    syncThemeFromServer()
  }
})

onMounted(async () => {
  const status = await checkAuthStatus()
  if (status?.theme) {
    setTheme(status.theme, false)
  }
  if (status?.teacher_name) {
    setTeacherNameLocal(status.teacher_name)
  }
  if (!isLocked.value) {
    syncThemeFromServer()
  }
})
</script>

<style scoped>
.boot-screen {
  height: 100vh;
  background: var(--wb-bg-page);
}
</style>
