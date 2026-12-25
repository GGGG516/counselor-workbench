import { ref } from 'vue'
import { settingsApi } from '@/api'

export const THEME_LIST = [
  {
    id: 'apple-light',
    name: '极简白',
    short: '白',
    desc: '雾白画布与纯黑对比，通透克制',
    swatches: ['#F5F5F7', '#FFFFFF', '#1D1D1F', '#86868B']
  },
  {
    id: 'apple-dark',
    name: '曜石黑',
    short: '黑',
    desc: '深邃纯黑与柔白高光，沉静护眼',
    swatches: ['#000000', '#1C1C1E', '#F5F5F7', '#8E8E93']
  }
]

function normalizeThemeId(raw) {
  if (raw === 'apple-dark' || raw === 'dark') return 'apple-dark'
  return 'apple-light'
}

const currentTheme = ref(normalizeThemeId(localStorage.getItem('wb_theme')))
const teacherName = ref(localStorage.getItem('wb_teacher_name') || '韩老师')

function applyThemeToDom(themeId) {
  const id = normalizeThemeId(themeId)
  document.documentElement.setAttribute('data-theme', id)
  document.documentElement.classList.toggle('dark', id === 'apple-dark')
  localStorage.setItem('wb_theme', id)
  const meta = document.querySelector('meta[name="theme-color"]')
  if (meta) {
    meta.setAttribute('content', id === 'apple-dark' ? '#000000' : '#F5F5F7')
  }
}

function applyTeacherName(name) {
  const val = (name || '').trim() || '韩老师'
  teacherName.value = val
  localStorage.setItem('wb_teacher_name', val)
  document.title = `${val}的辅导员工作台`
}

// 初始立即应用，避免闪烁
applyThemeToDom(currentTheme.value)
applyTeacherName(teacherName.value)

export function useTheme() {
  async function setTheme(themeId, persist = true) {
    const id = normalizeThemeId(themeId)
    currentTheme.value = id
    applyThemeToDom(id)
    if (persist) {
      try {
        await settingsApi.update({ theme: id })
      } catch (e) {
        // 本地已生效，忽略网络临时异常
      }
    }
  }

  function toggleTheme() {
    setTheme(currentTheme.value === 'apple-dark' ? 'apple-light' : 'apple-dark')
  }

  function setTeacherNameLocal(name) {
    applyTeacherName(name)
  }

  async function syncThemeFromServer() {
    try {
      const settings = await settingsApi.get()
      if (settings?.theme) {
        const id = normalizeThemeId(settings.theme)
        currentTheme.value = id
        applyThemeToDom(id)
      }
      if (settings?.teacher_name) {
        applyTeacherName(settings.teacher_name)
      }
    } catch (e) {
      // 保持本地缓存主题
    }
  }

  return {
    currentTheme,
    teacherName,
    themes: THEME_LIST,
    setTheme,
    toggleTheme,
    setTeacherNameLocal,
    syncThemeFromServer
  }
}
