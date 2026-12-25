import { ref } from 'vue'

const aiDrawerVisible = ref(false)
const pendingAiIntent = ref(null)

/**
 * 全局 AI 助手唤起与跨页意图传递：
 * - openAiAssistant()：常规打开
 * - openAiAssistant({ autoPickFile: true })：打开后自动弹出任意 Excel/Word 文件选择器
 * - openAiAssistant({ prompt: '...' })：打开并预填提示词
 */
export function useAiAssistant() {
  function openAiAssistant(intent = null) {
    pendingAiIntent.value = intent
    aiDrawerVisible.value = true
  }

  function closeAiAssistant() {
    aiDrawerVisible.value = false
  }

  function consumeAiIntent() {
    const val = pendingAiIntent.value
    pendingAiIntent.value = null
    return val
  }

  return {
    aiDrawerVisible,
    pendingAiIntent,
    openAiAssistant,
    closeAiAssistant,
    consumeAiIntent
  }
}
