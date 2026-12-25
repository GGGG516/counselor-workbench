import { ref } from 'vue'

const syncDialogVisible = ref(false)

export function useSyncDialog() {
  function openSyncDialog() {
    syncDialogVisible.value = true
  }

  function closeSyncDialog() {
    syncDialogVisible.value = false
  }

  return {
    syncDialogVisible,
    openSyncDialog,
    closeSyncDialog
  }
}
