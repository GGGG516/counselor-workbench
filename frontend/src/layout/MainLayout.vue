<template>
  <div class="layout-shell">
    <!-- 左侧导航栏（256px，4px 栅格，32px 紧凑行高，细线条同重图标） -->
    <aside class="sidebar" :class="{ collapsed: isCollapsed }">
      <div class="brand" @click="router.push('/')">
        <div class="brand-mark">{{ teacherName.slice(0, 1) || '韩' }}</div>
        <div v-if="!isCollapsed" class="brand-text">
          <div class="brand-title">{{ teacherName }}的工作台</div>
          <div class="brand-sub">高校辅导员本地工作台</div>
        </div>
      </div>

      <nav class="nav-scroll" aria-label="工作台导航">
        <div class="nav-group first-group">
          <router-link to="/" class="nav-item" :class="{ active: route.path === '/' }">
            <span class="nav-icon"><el-icon :size="16"><Odometer /></el-icon></span>
            <span v-if="!isCollapsed" class="nav-label">工作台首页</span>
          </router-link>
        </div>

        <!-- 第一类：档案编号签名（01–07 等宽索引） -->
        <div class="nav-group">
          <div v-if="!isCollapsed" class="nav-group-label">工作资料归档</div>
          <router-link
            v-for="item in archiveNav"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ active: route.path === item.path }"
          >
            <span class="nav-index tabular-nums">{{ item.code }}</span>
            <span v-if="!isCollapsed" class="nav-label">{{ item.label }}</span>
            <span
              v-if="!isCollapsed && item.localOnly"
              class="local-dot"
              title="含仅本地存储敏感目录"
            ></span>
          </router-link>
        </div>

        <!-- 第二类：日常带班学生数据统计 -->
        <div class="nav-group">
          <div v-if="!isCollapsed" class="nav-group-label">带班学生数据</div>
          <router-link
            v-for="item in studentNav"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ active: route.path === item.path, muted: item.reserved }"
          >
            <span class="nav-icon"><el-icon :size="16"><component :is="item.icon" /></el-icon></span>
            <span v-if="!isCollapsed" class="nav-label">{{ item.label }}</span>
            <span v-if="!isCollapsed && item.reserved" class="nav-meta">预留</span>
          </router-link>
        </div>

        <!-- 第三类：快捷工具与成长 -->
        <div class="nav-group">
          <div v-if="!isCollapsed" class="nav-group-label">工具与成长</div>
          <router-link
            v-for="item in toolNav"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ active: route.path === item.path }"
          >
            <span class="nav-icon"><el-icon :size="16"><component :is="item.icon" /></el-icon></span>
            <span v-if="!isCollapsed" class="nav-label">{{ item.label }}</span>
          </router-link>
        </div>
      </nav>

      <div class="sidebar-footer">
        <router-link to="/settings" class="nav-item" :class="{ active: route.path === '/settings' }">
          <span class="nav-icon"><el-icon :size="16"><Setting /></el-icon></span>
          <span v-if="!isCollapsed" class="nav-label">系统设置与备份</span>
        </router-link>
      </div>
    </aside>

    <!-- 右侧主工作区 -->
    <div class="main-area">
      <header class="topbar">
        <div class="topbar-left">
          <button
            class="icon-btn"
            @click="isCollapsed = !isCollapsed"
            :aria-label="isCollapsed ? '展开导航栏' : '折叠导航栏'"
          >
            <el-icon :size="16"><Fold v-if="!isCollapsed" /><Expand v-else /></el-icon>
          </button>
          <div class="page-heading">
            <span class="page-group">{{ route.meta.group || '工作台' }}</span>
            <span class="page-sep">/</span>
            <span class="page-title">{{ dynamicPageTitle }}</span>
          </div>
        </div>

        <div class="topbar-right">
          <!-- 静态隐私状态：克制纯文本 + 状态点，与交互按钮明确区分 -->
          <div class="privacy-status" title="所有学生档案、谈心谈话与敏感归档仅保存在本地硬盘，不上传云端">
            <span class="status-dot"></span>
            <span>本地隐私存储</span>
          </div>

          <!-- 交互式风格切换按钮 -->
          <el-popover placement="bottom-end" :width="296" trigger="click">
            <template #reference>
              <button class="theme-trigger">
                <span class="theme-dot" :style="{ background: activeThemeObj.swatches[2] }"></span>
                <span>{{ activeThemeObj.name }}</span>
                <el-icon :size="13"><ArrowDown /></el-icon>
              </button>
            </template>
            <div class="theme-picker">
              <div class="theme-picker-title">界面风格</div>
              <div
                v-for="t in themes"
                :key="t.id"
                class="theme-option"
                :class="{ selected: currentTheme === t.id }"
                @click="setTheme(t.id)"
              >
                <div class="theme-swatches">
                  <span
                    v-for="(c, idx) in t.swatches"
                    :key="idx"
                    class="swatch"
                    :style="{ background: c }"
                  ></span>
                </div>
                <div class="theme-info">
                  <div class="theme-name">
                    <span>{{ t.name }}</span>
                    <span v-if="currentTheme === t.id" class="current-mark">使用中</span>
                  </div>
                  <div class="theme-desc">{{ t.desc }}</div>
                </div>
              </div>
            </div>
          </el-popover>
        </div>
      </header>

      <main class="content-body">
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElNotification } from 'element-plus'
import { useTheme } from '@/composables/useTheme'
import { remindersApi } from '@/api'

const route = useRoute()
const router = useRouter()
const isCollapsed = ref(false)
const { currentTheme, teacherName, themes, setTheme } = useTheme()

let notifyTimer = null

async function checkDueReminders() {
  try {
    const dueList = await remindersApi.due()
    for (const item of dueList || []) {
      ElNotification({
        title: `工作台提醒：${item.title}`,
        message: item.content || `预定时间：${item.remind_at}`,
        type: item.priority === 'high' ? 'warning' : 'info',
        duration: 8000
      })
      if (typeof Notification !== 'undefined' && Notification.permission === 'granted') {
        new Notification(`${teacherName.value}的工作台 · ${item.title}`, {
          body: item.content || item.remind_at
        })
      }
    }
  } catch (e) {}
}

onMounted(() => {
  checkDueReminders()
  notifyTimer = setInterval(checkDueReminders, 60000)
})

onBeforeUnmount(() => {
  if (notifyTimer) clearInterval(notifyTimer)
})

const activeThemeObj = computed(() => {
  return themes.find((t) => t.id === currentTheme.value) || themes[0]
})

const dynamicPageTitle = computed(() => {
  if (route.name === 'Archive' && route.params.category) {
    return decodeURIComponent(String(route.params.category))
  }
  return route.meta.title || '首页'
})

const archiveNav = [
  { code: '01', path: '/archive/01-常规工作材料归档', label: '常规工作材料', localOnly: true },
  { code: '02', path: '/archive/02-素质能力与学习晋升', label: '素质能力与晋升' },
  { code: '03', path: '/archive/03-数据分析', label: '数据分析台账', localOnly: true },
  { code: '04', path: '/archive/04-小红书运营', label: '小红书运营素材' },
  { code: '05', path: '/archive/05-内容创作', label: '公众号内容创作' },
  { code: '06', path: '/archive/06-教学辅助', label: '教学辅助资源' },
  { code: '07', path: '/archive/07-模板库', label: '文档与脚本模板' }
]

/* 全部选用统一细线条图标，消除原实心图标重量不一致问题 */
const studentNav = [
  { path: '/students', label: '学生信息管理', icon: 'User' },
  { path: '/talks', label: '谈心谈话记录', icon: 'ChatDotRound' },
  { path: '/employment', label: '毕业就业统计', icon: 'DataLine' },
  { path: '/dorm-check', label: '学生定位查寝', icon: 'Location', reserved: true }
]

const toolNav = [
  { path: '/reminders', label: '提醒与日程', icon: 'Bell' },
  { path: '/links', label: '常用链接入口', icon: 'Link' },
  { path: '/daily-news', label: '每日时政与思政', icon: 'Reading' },
  { path: '/quiz', label: '素能大赛每日题库', icon: 'Notebook' },
  { path: '/media', label: '小红书与公众号', icon: 'EditPen' }
]
</script>

<style scoped>
.layout-shell {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: var(--wb-bg-page);
}

.sidebar {
  width: 256px;
  flex-shrink: 0;
  background: var(--wb-bg-sidebar);
  border-right: 1px solid var(--wb-border);
  display: flex;
  flex-direction: column;
}

.sidebar.collapsed {
  width: 68px;
}

.brand {
  height: 60px;
  padding: 0 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
  border-bottom: 1px solid var(--wb-border);
}

.brand-mark {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background: var(--wb-primary);
  color: #FFFFFF;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  font-weight: 600;
  flex-shrink: 0;
}

.brand-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--wb-text-primary);
  line-height: 1.3;
}

.brand-sub {
  font-size: 12px;
  color: var(--wb-text-muted);
  line-height: 1.3;
}

.nav-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
}

.nav-group {
  margin-top: 20px;
}

.nav-group.first-group {
  margin-top: 0;
}

.nav-group-label {
  font-size: 12px;
  font-weight: 500;
  color: var(--wb-text-muted);
  padding: 0 12px 8px;
  line-height: 16px;
}

.nav-item {
  height: 32px;
  padding: 0 12px;
  margin-bottom: 2px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  gap: 10px;
  color: var(--wb-text-secondary);
  text-decoration: none;
  font-size: 13.5px;
  font-weight: 400;
  transition: background-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease);
}

.nav-item:hover {
  background: var(--wb-bg-sidebar-hover);
  color: var(--wb-text-primary);
}

.nav-item.active {
  background: var(--wb-bg-sidebar-active);
  color: var(--wb-primary);
  font-weight: 500;
}

.nav-item.muted {
  color: var(--wb-text-muted);
}

.nav-icon {
  width: 18px;
  height: 18px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--wb-text-muted);
  flex-shrink: 0;
}

.nav-item.active .nav-icon,
.nav-item:hover .nav-icon {
  color: inherit;
}

.nav-index {
  width: 18px;
  font-family: var(--wb-font-mono);
  font-size: 11px;
  font-weight: 500;
  color: var(--wb-text-muted);
  text-align: center;
  flex-shrink: 0;
}

.nav-item.active .nav-index {
  color: var(--wb-primary);
}

.nav-label {
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.local-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--wb-semantic-warn);
  opacity: 0.72;
  flex-shrink: 0;
}

.nav-meta {
  font-size: 11px;
  color: var(--wb-text-muted);
  flex-shrink: 0;
}

.sidebar-footer {
  padding: 12px;
  border-top: 1px solid var(--wb-border);
}

.main-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.topbar {
  height: 60px;
  padding: 0 28px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--wb-bg-header);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--wb-border);
  flex-shrink: 0;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.icon-btn {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  border: 1px solid var(--wb-border-strong);
  background: var(--wb-bg-card);
  color: var(--wb-text-secondary);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: border-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease);
}

.icon-btn:hover {
  border-color: var(--wb-primary);
  color: var(--wb-primary);
}

.page-heading {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
}

.page-group {
  color: var(--wb-text-muted);
}

.page-sep {
  color: var(--wb-border-strong);
}

.page-title {
  color: var(--wb-text-primary);
  font-weight: 500;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.privacy-status {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--wb-text-secondary);
  user-select: none;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--wb-semantic-ok);
}

.theme-trigger {
  height: 32px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid var(--wb-border-strong);
  background: var(--wb-bg-card);
  color: var(--wb-text-primary);
  font-size: 13px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  transition: border-color var(--wb-dur-fast) var(--wb-ease),
              background-color var(--wb-dur-fast) var(--wb-ease);
}

.theme-trigger:hover {
  border-color: var(--wb-primary);
}

.theme-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.theme-picker-title {
  font-size: 12px;
  font-weight: 500;
  color: var(--wb-text-muted);
  margin-bottom: 8px;
}

.theme-option {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid transparent;
  cursor: pointer;
  transition: background-color var(--wb-dur-fast) var(--wb-ease),
              border-color var(--wb-dur-fast) var(--wb-ease);
}

.theme-option:hover {
  background: var(--wb-bg-soft);
}

.theme-option.selected {
  border-color: var(--wb-primary);
  background: var(--wb-primary-soft);
}

.theme-swatches {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 2px;
  width: 32px;
  height: 32px;
  flex-shrink: 0;
}

.swatch {
  border-radius: 4px;
  border: 1px solid rgba(0, 0, 0, 0.08);
}

.theme-info {
  flex: 1;
}

.theme-name {
  font-size: 13px;
  font-weight: 500;
  color: var(--wb-text-primary);
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.current-mark {
  font-size: 11px;
  color: var(--wb-primary);
}

.theme-desc {
  font-size: 12px;
  color: var(--wb-text-muted);
  margin-top: 2px;
  line-height: 1.4;
}

.content-body {
  flex: 1;
  overflow-y: auto;
  padding: 24px 28px 32px;
}
</style>
