<template>
  <div class="lock-screen">
    <div class="lock-card wb-card">
      <div class="lock-brand">
        <div class="lock-mark">{{ teacherName.slice(0, 1) || '韩' }}</div>
        <div>
          <h1 class="lock-title">{{ teacherName }}的工作台</h1>
          <p class="lock-sub">工作台已开启隐私保护，请输入密码解锁</p>
        </div>
      </div>

      <form class="lock-form" @submit.prevent="handleUnlock">
        <el-input
          ref="inputRef"
          v-model="password"
          type="password"
          size="large"
          show-password
          placeholder="请输入隐私密码"
          autocomplete="current-password"
          :disabled="submitting"
          @keyup.enter="handleUnlock"
        />

        <div v-if="errorMsg" class="lock-error">{{ errorMsg }}</div>

        <el-button
          type="primary"
          size="large"
          class="unlock-btn"
          :loading="submitting"
          native-type="submit"
        >
          解锁进入工作台
        </el-button>
      </form>

      <div v-if="passwordHint" class="lock-hint">
        密码提示：{{ passwordHint }}
      </div>

      <div class="lock-foot">
        <span class="foot-dot"></span>
        <span>本地隐私存储 · 忘记密码可运行文件夹内的「重置隐私密码.bat」</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { useTheme } from '@/composables/useTheme'
import { usePrivacyLock } from '@/composables/usePrivacyLock'

const { teacherName } = useTheme()
const { passwordHint, unlockWithPassword } = usePrivacyLock()

const inputRef = ref(null)
const password = ref('')
const errorMsg = ref('')
const submitting = ref(false)

async function handleUnlock() {
  if (!password.value) {
    errorMsg.value = '请输入隐私密码'
    return
  }
  submitting.value = true
  errorMsg.value = ''
  try {
    await unlockWithPassword(password.value)
    password.value = ''
  } catch (e) {
    errorMsg.value = e?.response?.data?.detail || '密码错误，请重试'
    password.value = ''
    await nextTick()
    inputRef.value?.focus()
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  nextTick(() => {
    inputRef.value?.focus()
  })
})
</script>

<style scoped>
.lock-screen {
  min-height: 100vh;
  width: 100%;
  background: var(--wb-bg-page);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.lock-card {
  width: 100%;
  max-width: 400px;
  padding: 28px 28px 24px;
  box-shadow: var(--wb-shadow-md);
}

.lock-brand {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 24px;
}

.lock-mark {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  background: var(--wb-primary);
  color: var(--wb-on-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  font-weight: 600;
  flex-shrink: 0;
}

.lock-title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: var(--wb-text-primary);
  line-height: 1.3;
}

.lock-sub {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--wb-text-secondary);
}

.lock-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.lock-error {
  font-size: 12.5px;
  color: var(--wb-semantic-danger);
  line-height: 1.4;
}

.unlock-btn {
  width: 100%;
  margin-top: 4px;
}

.lock-hint {
  margin-top: 16px;
  padding: 10px 12px;
  border-radius: 8px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
  font-size: 12.5px;
  color: var(--wb-text-secondary);
}

.lock-foot {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--wb-border);
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--wb-text-muted);
  line-height: 1.45;
}

.foot-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--wb-semantic-ok);
  flex-shrink: 0;
}
</style>
