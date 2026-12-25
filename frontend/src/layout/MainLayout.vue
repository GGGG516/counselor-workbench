<template>
  <div class="layout-shell">
    <!-- 电脑端左侧导航栏（手机竖屏自动隐藏） -->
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

        <div class="nav-group">
          <div v-if="!isCollapsed" class="nav-group-label">带班学生台账</div>
          <router-link
            v-for="item in studentNav"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ active: route.path === item.path }"
          >
            <span class="nav-icon"><el-icon :size="16"><component :is="item.icon" /></el-icon></span>
            <span v-if="!isCollapsed" class="nav-label">{{ item.label }}</span>
            <span
              v-if="!isCollapsed && item.badgeKey === 'due_talk' && badges.due_talk_count > 0"
              class="nav-badge tabular-nums"
              :class="{ danger: badges.overdue_talk_count > 0 }"
              :title="badges.overdue_talk_count > 0 ? `含 ${badges.overdue_talk_count} 人逾期复谈` : '待复谈重点学生'"
            >
              {{ badges.due_talk_count > 99 ? '99+' : badges.due_talk_count }}
            </span>
          </router-link>
        </div>

        <div class="nav-group">
          <div v-if="!isCollapsed" class="nav-group-label">日常工具与成长</div>
          <router-link
            v-for="item in toolNav"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ active: route.path === item.path }"
          >
            <span class="nav-icon"><el-icon :size="16"><component :is="item.icon" /></el-icon></span>
            <span v-if="!isCollapsed" class="nav-label">{{ item.label }}</span>
            <span
              v-if="!isCollapsed && item.badgeKey === 'reminders' && badges.pending_reminders > 0"
              class="nav-badge tabular-nums"
              title="待办提醒条数"
            >
              {{ badges.pending_reminders > 99 ? '99+' : badges.pending_reminders }}
            </span>
          </router-link>
        </div>

        <div class="nav-group">
          <template v-if="isCollapsed">
            <router-link
              to="/archive/01-常规工作材料归档"
              class="nav-item"
              :class="{ active: isArchiveRoute }"
              title="01–07 工作资料归档"
            >
              <span class="nav-icon"><el-icon :size="16"><FolderOpened /></el-icon></span>
            </router-link>
          </template>
          <template v-else>
            <button
              type="button"
              class="nav-group-toggle"
              :class="{ active: isArchiveRoute }"
              @click="toggleArchiveExpanded"
              :aria-expanded="archiveExpanded"
            >
              <span class="nav-group-toggle-left">
                <el-icon :size="14"><FolderOpened /></el-icon>
                <span>工作资料归档 (01–07)</span>
              </span>
              <el-icon :size="12" class="chevron-icon" :class="{ open: archiveExpanded }"><ArrowRight /></el-icon>
            </button>
            <div v-show="archiveExpanded" class="arc-collapse-body">
              <router-link
                v-for="item in archiveNav"
                :key="item.path"
                :to="item.path"
                class="nav-item sub-arc-item"
                :class="{ active: route.path === item.path }"
              >
                <span class="nav-index tabular-nums">{{ item.code }}</span>
                <span class="nav-label">{{ item.label }}</span>
                <span
                  v-if="item.localOnly"
                  class="local-dot"
                  title="含仅本地存储敏感目录"
                ></span>
              </router-link>
            </div>
          </template>
        </div>
      </nav>

      <div class="sidebar-footer">
        <router-link
          to="/dorm-check"
          class="nav-item muted footer-reserved"
          :class="{ active: route.path === '/dorm-check' }"
          title="预留功能模块"
        >
          <span class="nav-icon"><el-icon :size="16"><Location /></el-icon></span>
          <span v-if="!isCollapsed" class="nav-label">定位查寝（预留）</span>
        </router-link>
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
            class="icon-btn desktop-only"
            @click="isCollapsed = !isCollapsed"
            :aria-label="isCollapsed ? '展开导航栏' : '折叠导航栏'"
          >
            <el-icon :size="16"><Fold v-if="!isCollapsed" /><Expand v-else /></el-icon>
          </button>
          <div class="mobile-brand-mark mobile-only" @click="router.push('/')">
            {{ teacherName.slice(0, 1) || '韩' }}
          </div>
          <div class="page-heading">
            <span class="page-group desktop-only">{{ route.meta.group || '工作台' }}</span>
            <span class="page-sep desktop-only">/</span>
            <span class="page-title">{{ dynamicPageTitle }}</span>
          </div>
        </div>

        <div class="topbar-right">
          <div
            class="privacy-status"
            title="所有学生档案、谈心谈话与敏感归档仅保存在本地硬盘，不上传云端"
          >
            <span class="status-dot"></span>
            <span class="desktop-only">本地隐私存储</span>
            <span class="mobile-only">本地</span>
          </div>

          <!-- 检测到在线新版本时悄悄提示 -->
          <button
            v-if="availableVersion"
            class="action-pill"
            @click="router.push('/settings?tab=updates')"
            :title="`发现新版本 v${availableVersion}，点击前往一键更新`"
          >
            <span class="mini-on-dot"></span>
            <span class="desktop-only">新版本 v{{ availableVersion }}</span>
          </button>

          <!-- 手机离线加密同步快捷按钮 -->
          <button
            class="action-pill"
            @click="syncDialogVisible = true"
            title="下载安卓 App、导出或合并 .wbpkg 加密同步包"
          >
            <el-icon :size="14"><Iphone /></el-icon>
            <span class="desktop-only">手机同步</span>
          </button>

          <!-- 隐私锁屏快捷按钮 -->
          <button
            v-if="lockEnabled"
            class="action-pill"
            @click="lockNow"
            title="立即锁定工作台 (Ctrl + Shift + L)"
          >
            <el-icon :size="14"><Lock /></el-icon>
            <span class="desktop-only">锁屏</span>
          </button>

          <!-- Apple 风格黑白双段胶囊切换器（一键秒切） -->
          <div class="theme-segmented" role="group" aria-label="黑白主题切换">
            <button
              type="button"
              class="seg-opt"
              :class="{ active: currentTheme === 'apple-light' }"
              @click="setTheme('apple-light')"
              title="切换极简白"
            >
              <el-icon :size="13"><Sunny /></el-icon>
              <span class="desktop-only">白</span>
            </button>
            <button
              type="button"
              class="seg-opt"
              :class="{ active: currentTheme === 'apple-dark' }"
              @click="setTheme('apple-dark')"
              title="切换曜石黑"
            >
              <el-icon :size="13"><Moon /></el-icon>
              <span class="desktop-only">黑</span>
            </button>
          </div>
        </div>
      </header>

      <main class="content-body">
        <router-view :key="viewRefreshKey" />
      </main>

      <!-- 电脑端常驻底部极简状态栏（含 AI 助手快捷唤起） -->
      <footer class="desktop-statusbar desktop-only" aria-label="底部状态栏">
        <div class="sb-left">
          <span class="sb-dot"></span>
          <span>数据仅存本地</span>
          <span class="sb-sep">·</span>
          <span>{{ teacherName }}的辅导员工作台</span>
        </div>
        <button
          class="sb-ai-btn"
          @click="aiDrawerVisible = true"
          title="打开 AI 信息处理助手 (Ctrl + K)"
        >
          <span class="sb-ai-mark">AI</span>
          <span>AI 助手 · 传表格 / 照片 / 记谈话</span>
          <kbd class="sb-kbd">Ctrl K</kbd>
        </button>
      </footer>
    </div>

    <!-- 仿 DeepSeek 极简 AI 助手抽屉 -->
    <AiAssistantDrawer v-model="aiDrawerVisible" @mutated="onSyncMerged" />

    <!-- 手机离线加密同步弹窗 -->
    <SyncDialog v-model="syncDialogVisible" @merged="onSyncMerged" />

    <!-- 手机端底部 5 栏导航（AI 助手居中主位，仅在 <= 768px 显示） -->
    <nav class="mobile-tabbar mobile-only" aria-label="手机底部导航">
      <router-link to="/" class="tab-item" :class="{ active: route.path === '/' }">
        <el-icon :size="20"><Odometer /></el-icon>
        <span>首页</span>
      </router-link>
      <router-link to="/students" class="tab-item" :class="{ active: route.path === '/students' }">
        <el-icon :size="20"><User /></el-icon>
        <span>学生</span>
      </router-link>
      <button class="tab-item tab-btn tab-ai-center" :class="{ active: aiDrawerVisible }" @click="aiDrawerVisible = true">
        <span class="tab-ai-pill">AI</span>
        <span>AI 助手</span>
      </button>
      <router-link to="/talks" class="tab-item" :class="{ active: route.path === '/talks' }">
        <el-icon :size="20"><ChatDotRound /></el-icon>
        <span>谈话</span>
      </router-link>
      <button class="tab-item tab-btn" :class="{ active: moreDrawerVisible }" @click="moreDrawerVisible = true">
        <el-icon :size="20"><Menu /></el-icon>
        <span>更多</span>
      </button>
    </nav>

    <!-- 手机端「更多功能」底部弹出菜单 -->
    <el-drawer
      v-model="moreDrawerVisible"
      direction="btt"
      size="78%"
      title="全部工作台模块"
    >
      <div class="mobile-more-body">
        <div class="more-section-label">工具与数据</div>
        <div class="more-grid">
          <button
            v-for="m in mobileMoreTools"
            :key="m.path"
            class="more-tile"
            @click="goMobileRoute(m.path)"
          >
            <el-icon :size="20"><component :is="m.icon" /></el-icon>
            <span>{{ m.label }}</span>
          </button>
        </div>

        <div class="more-section-label" style="margin-top: 20px">01–07 工作资料归档目录</div>
        <div class="more-archive-list">
          <button
            v-for="item in archiveNav"
            :key="item.path"
            class="more-arc-row"
            @click="goMobileRoute(item.path)"
          >
            <span class="nav-index tabular-nums">{{ item.code }}</span>
            <span class="arc-name">{{ item.label }}</span>
            <span v-if="item.localOnly" class="local-dot"></span>
          </button>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElNotification } from 'element-plus'
import { useTheme } from '@/composables/useTheme'
import { usePrivacyLock } from '@/composables/usePrivacyLock'
import { useAiAssistant } from '@/composables/useAiAssistant'
import { useSyncDialog } from '@/composables/useSyncDialog'
import { remindersApi, updatesApi, dashboardApi } from '@/api'
import SyncDialog from '@/components/SyncDialog.vue'
import AiAssistantDrawer from '@/components/AiAssistantDrawer.vue'

const route = useRoute()
const router = useRouter()
const { aiDrawerVisible } = useAiAssistant()
const { syncDialogVisible } = useSyncDialog()
const isCollapsed = ref(false)
const moreDrawerVisible = ref(false)
const viewRefreshKey = ref(0)
const availableVersion = ref('')
const badges = ref({ due_talk_count: 0, overdue_talk_count: 0, pending_reminders: 0 })

const isArchiveRoute = computed(() => route.path.startsWith('/archive'))

function readSavedArcExpanded() {
  try {
    const v = localStorage.getItem('wb_arc_expanded')
    if (v === '1') return true
    if (v === '0') return false
  } catch (e) {}
  return false
}

const archiveExpanded = ref(readSavedArcExpanded() || isArchiveRoute.value)

function toggleArchiveExpanded() {
  archiveExpanded.value = !archiveExpanded.value
  try {
    localStorage.setItem('wb_arc_expanded', archiveExpanded.value ? '1' : '0')
  } catch (e) {}
}

async function refreshBadges() {
  try {
    const res = await dashboardApi.get()
    if (res?.stats) {
      badges.value = {
        due_talk_count: Number(res.stats.due_talk_count || 0),
        overdue_talk_count: Number(res.stats.overdue_talk_count || 0),
        pending_reminders: Number(res.stats.pending_reminders || 0)
      }
    }
  } catch (e) {}
}

function onSyncMerged() {
  viewRefreshKey.value += 1
  refreshBadges()
}

watch(
  () => route.path,
  (p) => {
    if (p.startsWith('/archive')) {
      archiveExpanded.value = true
    }
    refreshBadges()
  }
)

let updateCheckTimer = null
async function silentCheckUpdate() {
  try {
    const res = await updatesApi.check()
    if (res?.ok && res?.has_update && res?.latest_version) {
      availableVersion.value = res.latest_version
    }
  } catch (e) {}
}

function onWindowKeydown(e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    aiDrawerVisible.value = !aiDrawerVisible.value
    return
  }
  if (e.key === 'Escape') {
    if (aiDrawerVisible.value) aiDrawerVisible.value = false
  }
}

const { currentTheme, teacherName, setTheme } = useTheme()
const { lockEnabled, lockNow } = usePrivacyLock()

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
  refreshBadges()
  notifyTimer = setInterval(checkDueReminders, 60000)
  window.addEventListener('keydown', onWindowKeydown)
  updateCheckTimer = setTimeout(silentCheckUpdate, 3500)
})

onBeforeUnmount(() => {
  if (notifyTimer) clearInterval(notifyTimer)
  if (updateCheckTimer) clearTimeout(updateCheckTimer)
  window.removeEventListener('keydown', onWindowKeydown)
})

const dynamicPageTitle = computed(() => {
  if (route.name === 'Archive' && route.params.category) {
    return decodeURIComponent(String(route.params.category))
  }
  return route.meta.title || '首页'
})

function goMobileRoute(path) {
  moreDrawerVisible.value = false
  router.push(path)
}

const archiveNav = [
  { code: '01', path: '/archive/01-常规工作材料归档', label: '常规工作材料', localOnly: true },
  { code: '02', path: '/archive/02-素质能力与学习晋升', label: '素质能力与晋升' },
  { code: '03', path: '/archive/03-数据分析', label: '数据分析台账', localOnly: true },
  { code: '04', path: '/archive/04-小红书运营', label: '小红书运营素材' },
  { code: '05', path: '/archive/05-内容创作', label: '公众号内容创作' },
  { code: '06', path: '/archive/06-教学辅助', label: '教学辅助资源' },
  { code: '07', path: '/archive/07-模板库', label: '文档与脚本模板' }
]

const studentNav = [
  { path: '/students', label: '学生信息管理', icon: 'User' },
  { path: '/talks', label: '谈心谈话记录', icon: 'ChatDotRound', badgeKey: 'due_talk' },
  { path: '/employment', label: '毕业就业统计', icon: 'DataLine' }
]

const toolNav = [
  { path: '/reminders', label: '提醒与日程', icon: 'Bell', badgeKey: 'reminders' },
  { path: '/daily-news', label: '每日时政与思政', icon: 'Reading' },
  { path: '/quiz', label: '素能大赛题库', icon: 'Notebook' },
  { path: '/media', label: '小红书与公众号', icon: 'EditPen' },
  { path: '/links', label: '常用链接入口', icon: 'Link' }
]

const mobileMoreTools = [
  { path: '/employment', label: '毕业就业统计', icon: 'DataLine' },
  { path: '/reminders', label: '提醒与日程', icon: 'Bell' },
  { path: '/daily-news', label: '每日时政思政', icon: 'Reading' },
  { path: '/quiz', label: '素能每日题库', icon: 'Notebook' },
  { path: '/links', label: '常用链接入口', icon: 'Link' },
  { path: '/media', label: '小红书公众号', icon: 'EditPen' },
  { path: '/settings', label: '系统设置备份', icon: 'Setting' }
]
</script>

<style scoped>
.layout-shell {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: var(--wb-bg-page);
}

.mobile-only {
  display: none !important;
}

.sidebar {
  width: 256px;
  flex-shrink: 0;
  background: var(--wb-bg-sidebar);
  backdrop-filter: saturate(180%) blur(20px);
  -webkit-backdrop-filter: saturate(180%) blur(20px);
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
  border-radius: 9px;
  background: var(--wb-primary);
  color: var(--wb-on-primary);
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

.nav-badge {
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 99px;
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
  font-size: 11px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.nav-badge.danger {
  background: var(--wb-primary);
  color: var(--wb-on-primary);
}

.nav-group-toggle {
  width: 100%;
  height: 30px;
  padding: 0 10px 0 12px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--wb-text-muted);
  font-size: 12px;
  font-weight: 500;
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  transition: background-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease);
}

.nav-group-toggle:hover,
.nav-group-toggle.active {
  background: var(--wb-bg-sidebar-hover);
  color: var(--wb-text-primary);
}

.nav-group-toggle-left {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.chevron-icon {
  transition: transform 0.16s var(--wb-ease);
}

.chevron-icon.open {
  transform: rotate(90deg);
}

.arc-collapse-body {
  margin-top: 4px;
}

.sub-arc-item {
  height: 30px;
  padding-left: 16px;
  font-size: 13px;
}

.sidebar-footer {
  padding: 10px 12px 12px;
  border-top: 1px solid var(--wb-border);
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.footer-reserved {
  font-size: 12.5px;
  height: 30px;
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
  backdrop-filter: saturate(180%) blur(20px);
  -webkit-backdrop-filter: saturate(180%) blur(20px);
  border-bottom: 1px solid var(--wb-border);
  flex-shrink: 0;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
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
  min-width: 0;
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
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.privacy-status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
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

.action-pill {
  height: 32px;
  padding: 0 13px;
  border-radius: 999px;
  border: 1px solid var(--wb-border);
  background: var(--wb-bg-card);
  color: var(--wb-text-primary);
  font-size: 13px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  transition: border-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease),
              background-color var(--wb-dur-fast) var(--wb-ease);
}

.action-pill:hover {
  border-color: var(--wb-border-strong);
  background: var(--wb-bg-soft);
}

.mini-on-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--wb-primary);
}

.theme-segmented {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 3px;
  border-radius: 999px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
}

.seg-opt {
  height: 26px;
  padding: 0 10px;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--wb-text-muted);
  font-size: 12px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  cursor: pointer;
  transition: background-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease),
              box-shadow var(--wb-dur-fast) var(--wb-ease);
}

.seg-opt:hover {
  color: var(--wb-text-primary);
}

.seg-opt.active {
  background: var(--wb-bg-card);
  color: var(--wb-text-primary);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.12);
}

.content-body {
  flex: 1;
  overflow-y: auto;
  padding: 24px 28px 32px;
}

.desktop-statusbar {
  height: 44px;
  padding: 0 24px;
  border-top: 1px solid var(--wb-border);
  background: var(--wb-bg-sidebar);
  backdrop-filter: saturate(180%) blur(20px);
  -webkit-backdrop-filter: saturate(180%) blur(20px);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-shrink: 0;
}

.sb-left {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--wb-text-muted);
}

.sb-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--wb-semantic-ok);
}

.sb-sep {
  color: var(--wb-border-strong);
}

.sb-ai-btn {
  height: 30px;
  padding: 0 10px 0 6px;
  border-radius: 99px;
  border: 1px solid var(--wb-border-strong);
  background: var(--wb-bg-soft);
  color: var(--wb-text-primary);
  font-size: 12.5px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  transition: border-color var(--wb-dur-fast) var(--wb-ease),
              background-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease);
}

.sb-ai-btn:hover {
  border-color: var(--wb-primary);
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
}

.sb-ai-mark {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--wb-primary);
  color: var(--wb-on-primary);
  font-size: 10px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.sb-kbd {
  font-family: var(--wb-font-mono);
  font-size: 10.5px;
  padding: 1px 5px;
  border-radius: 5px;
  border: 1px solid var(--wb-border-strong);
  background: var(--wb-bg-card);
  color: var(--wb-text-muted);
}

.tab-ai-pill {
  width: 28px;
  height: 20px;
  border-radius: 99px;
  background: var(--wb-primary);
  color: var(--wb-on-primary);
  font-size: 10.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

/* ==================== 手机竖屏专属适配 (<= 768px) ==================== */
@media (max-width: 768px) {
  .sidebar {
    display: none;
  }

  .desktop-only {
    display: none !important;
  }

  .mobile-only {
    display: flex !important;
  }

  .topbar {
    height: 52px;
    padding: 0 14px;
  }

  .mobile-brand-mark {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    background: var(--wb-primary);
    color: var(--wb-on-primary);
    align-items: center;
    justify-content: center;
    font-size: 14px;
    font-weight: 600;
    flex-shrink: 0;
  }

  .topbar-right {
    gap: 8px;
  }

  .action-pill {
    height: 30px;
    padding: 0 9px;
  }

  .seg-opt {
    height: 24px;
    padding: 0 7px;
  }

  .content-body {
    padding: 14px 12px calc(76px + env(safe-area-inset-bottom));
  }

  .mobile-tabbar {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 100;
    height: calc(58px + env(safe-area-inset-bottom));
    padding-bottom: env(safe-area-inset-bottom);
    background: var(--wb-bg-card);
    border-top: 1px solid var(--wb-border-strong);
    display: grid !important;
    grid-template-columns: repeat(5, 1fr);
    align-items: center;
  }

  .tab-item {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 3px;
    height: 100%;
    color: var(--wb-text-muted);
    text-decoration: none;
    font-size: 11px;
    background: transparent;
    border: none;
    padding: 0;
    cursor: pointer;
  }

  .tab-item.active {
    color: var(--wb-primary);
    font-weight: 600;
  }
}

.mobile-more-body {
  padding: 0 4px 16px;
}

.more-section-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--wb-text-muted);
  margin-bottom: 10px;
}

.more-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.more-tile {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 14px 8px;
  border-radius: 10px;
  border: 1px solid var(--wb-border);
  background: var(--wb-bg-soft);
  color: var(--wb-text-primary);
  font-size: 12.5px;
  cursor: pointer;
}

.more-archive-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.more-arc-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--wb-border);
  background: var(--wb-bg-card);
  color: var(--wb-text-primary);
  font-size: 13.5px;
  text-align: left;
  cursor: pointer;
}

.arc-name {
  flex: 1;
}
</style>
