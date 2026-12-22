import { ref } from 'vue'
import { settingsApi } from '@/api'

export const THEME_LIST = [
  {
    id: 'academic-blue',
    name: '清雅书院',
    desc: '素白中性画布与书院深靛蓝，清晰克制',
    swatches: ['#F6F7F9', '#FFFFFF', '#1E4E79', '#2E6DA4']
  },
  {
    id: 'warm-brown',
    name: '暖棕手账',
    desc: '微暖宣纸中性底面与焦糖棕，温润耐看',
    swatches: ['#F7F5F2', '#FCFBF9', '#7C4A2D', '#A56942']
  },
  {
    id: 'celadon-green',
    name: '青瓷静谧',
    desc: '极淡青灰中性底面与青瓷黛绿，沉静护眼',
    swatches: ['#F5F7F6', '#FBFCFB', '#2D5F50', '#427D6B']
  }
]

const currentTheme = ref(localStorage.getItem('wb_theme') || 'academic-blue')
const teacherName = ref(localStorage.getItem('wb_teacher_name') || '韩老师')

function applyThemeToDom(themeId) {
  document.documentElement.setAttribute('data-theme', themeId)
  localStorage.setItem('wb_theme', themeId)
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
    currentTheme.value = themeId
    applyThemeToDom(themeId)
    if (persist) {
      try {
        await settingsApi.update({ theme: themeId })
      } catch (e) {
        // 本地已生效，忽略网络临时异常
      }
    }
  }

  function setTeacherNameLocal(name) {
    applyTeacherName(name)
  }

  async function syncThemeFromServer() {
    try {
      const settings = await settingsApi.get()
      if (settings?.theme && THEME_LIST.some((t) => t.id === settings.theme)) {
        currentTheme.value = settings.theme
        applyThemeToDom(settings.theme)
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
    setTeacherNameLocal,
    syncThemeFromServer
  }
}
