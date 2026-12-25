<template>
  <div class="dashboard" v-loading="loading">
    <!-- 开放式页眉：问候语 + 快捷高频动作（记谈话 / AI 传任意表 / 新建提醒） -->
    <header class="page-header">
      <div>
        <h1 class="page-title">{{ greetingText }}，{{ teacherName }}</h1>
        <p class="page-meta">{{ todayDisplay }} · 本地台账与归档实时同步</p>
      </div>
      <div class="header-actions">
        <el-button type="primary" @click="router.push('/talks?new=1')">记一次谈话</el-button>
        <el-button @click="openAiAssistant({ autoPickFile: true })">AI 传表导入</el-button>
        <el-button @click="router.push('/reminders')">新建提醒</el-button>
      </div>
    </header>

    <!-- 非对称三卡聚焦行：带班四级风险比例 + 毕业落实进度 + 待办与归档 -->
    <section class="hero-grid">
      <div class="hero-card hero-focus wb-card" @click="router.push('/students')">
        <div class="hero-top">
          <div>
            <div class="stat-label">在籍带班与关注分布</div>
            <div class="stat-figure tabular-nums">
              {{ data.stats.student_total }}<span class="stat-unit">人</span>
            </div>
          </div>
          <div class="due-summary" @click.stop="router.push('/talks')">
            <div class="due-summary-num tabular-nums" :class="{ alert: data.stats.overdue_talk_count > 0 }">
              {{ data.stats.due_talk_count }}
            </div>
            <div class="due-summary-label">
              {{ data.stats.overdue_talk_count > 0 ? `待复谈 · 逾期 ${data.stats.overdue_talk_count}` : '待复谈关注' }}
            </div>
          </div>
        </div>

        <div class="risk-bar" role="img" aria-label="学生风险等级比例分布">
          <span
            v-for="seg in riskSegments"
            :key="seg.key"
            class="risk-seg"
            :class="seg.key"
            :style="{ width: seg.pct + '%' }"
            :title="`${seg.label}：${seg.count} 人 (${seg.pct}%)`"
          ></span>
        </div>

        <div class="risk-legend tabular-nums">
          <span v-for="seg in riskSegments" :key="seg.key" class="legend-item">
            <span class="legend-dot" :class="seg.key"></span>
            <span class="legend-label">{{ seg.label }}</span>
            <strong class="legend-val">{{ seg.count }}</strong>
          </span>
        </div>
      </div>

      <div class="hero-card wb-card" @click="router.push('/employment')">
        <div class="stat-label">毕业去向落实率</div>
        <div class="stat-figure tabular-nums">
          {{ data.stats.emp_rate }}<span class="stat-unit">%</span>
        </div>
        <div class="emp-track">
          <div class="emp-fill" :style="{ width: empBarWidth + '%' }"></div>
        </div>
        <div class="stat-sub tabular-nums">
          已落实 {{ data.stats.emp_done }} / {{ data.stats.emp_total }} 人
        </div>
      </div>

      <div class="hero-card hero-dual wb-card">
        <div class="dual-item" @click="router.push('/reminders')">
          <div class="stat-label">待办提醒</div>
          <div class="stat-figure tabular-nums">
            {{ data.stats.pending_reminders }}<span class="stat-unit">条</span>
          </div>
        </div>
        <div class="dual-sep"></div>
        <div class="dual-item" @click="router.push('/archive/01-常规工作材料归档')">
          <div class="stat-label">归档文档</div>
          <div class="stat-figure tabular-nums">
            {{ data.stats.archive_files }}<span class="stat-unit">份</span>
          </div>
        </div>
        <div class="stat-sub dual-foot tabular-nums">累计谈心谈话 {{ data.stats.talk_total }} 次</div>
      </div>
    </section>

    <!-- 非对称双栏主内容区（左 62% 复谈队列 + 紧凑双标签情报卡，右 38% 题库 + 待办 + 快捷链接） -->
    <section class="main-grid">
      <div class="col-left">
        <!-- 重点复谈队列：支持一键带学生直达谈话弹窗 -->
        <div class="panel wb-card">
          <div class="panel-header">
            <h2 class="panel-title">需要复谈的重点学生</h2>
            <router-link to="/talks" class="text-link">查看全部</router-link>
          </div>

          <div v-if="data.talk_reminders.length === 0" class="empty-line">
            暂无待复谈重点学生。在「学生信息管理」或「谈心谈话记录」中标记关注等级后会自动出现在这里。
          </div>

          <div v-else class="divider-list">
            <div
              v-for="item in data.talk_reminders"
              :key="item.id"
              class="list-row clickable"
              @click="goLogTalk(item)"
            >
              <div class="row-main">
                <div class="row-primary">
                  <span class="risk-dot" :class="item.risk_level"></span>
                  <span class="row-name">{{ item.name }}</span>
                  <span class="row-meta">{{ item.class_name }}</span>
                </div>
                <div class="row-secondary">
                  上次谈话 {{ item.last_talk_date || '尚未记录' }}<span v-if="item.last_topic"> · {{ item.last_topic }}</span>
                </div>
              </div>
              <div class="row-right-wrap">
                <div class="row-right tabular-nums">
                  <span class="risk-text" :class="item.risk_level">{{ riskLabel(item.risk_level) }}</span>
                  <span class="due-label" :class="{ overdue: item.overdue }">
                    {{ item.overdue ? `已逾期 ${Math.abs(item.days_left)} 天` : item.days_left === 0 ? '今日复谈' : `${item.days_left} 天后` }}
                  </span>
                </div>
                <button
                  type="button"
                  class="row-talk-btn"
                  @click.stop="goLogTalk(item)"
                >
                  记录复谈
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- 合并紧凑双标签面板：今日时政与思政 / 最近归档文件 -->
        <div class="panel wb-card">
          <div class="panel-header tab-panel-header">
            <div class="inline-tabs" role="tablist">
              <button
                type="button"
                class="tab-pill"
                :class="{ active: feedTab === 'news' }"
                @click="feedTab = 'news'"
                role="tab"
                :aria-selected="feedTab === 'news'"
              >
                今日时政与思政
                <span v-if="data.news.length" class="tab-count tabular-nums">{{ data.news.length }}</span>
              </button>
              <button
                type="button"
                class="tab-pill"
                :class="{ active: feedTab === 'files' }"
                @click="feedTab = 'files'"
                role="tab"
                :aria-selected="feedTab === 'files'"
              >
                最近归档文件
                <span v-if="data.recent_files.length" class="tab-count tabular-nums">{{ data.recent_files.length }}</span>
              </button>
            </div>
            <router-link
              :to="feedTab === 'news' ? '/daily-news' : '/archive/01-常规工作材料归档'"
              class="text-link"
            >
              {{ feedTab === 'news' ? '阅读详情' : '打开归档库' }}
            </router-link>
          </div>

          <template v-if="feedTab === 'news'">
            <div v-if="data.news.length === 0" class="empty-line">
              今日内容尚未拉取，前往「每日时政与思政」点击更新即可获取。
            </div>
            <div v-else class="divider-list">
              <div
                v-for="n in data.news"
                :key="n.id"
                class="news-row"
                @click="router.push('/daily-news')"
              >
                <span class="news-kind" :class="n.news_type">
                  <span class="kind-dot"></span>
                  <span>{{ n.news_type === 'ideology' ? '思政' : '时政' }}</span>
                </span>
                <span class="news-title">{{ n.title }}</span>
                <span class="news-source">{{ n.source_name }}</span>
              </div>
            </div>
          </template>

          <template v-else>
            <div v-if="data.recent_files.length === 0" class="empty-line">
              本地「归档资料」文件夹暂无文档，进入左侧 01–07 目录拖入文件即可归档。
            </div>
            <div v-else class="divider-list">
              <div
                v-for="f in data.recent_files"
                :key="f.path"
                class="list-row clickable"
                @click="openArchiveFile(f.path)"
              >
                <span class="file-name">{{ f.name }}</span>
                <span class="file-time tabular-nums">{{ f.modified_at }}</span>
              </div>
            </div>
          </template>
        </div>
      </div>

      <div class="col-right">
        <!-- 高光时刻卡（Moment）：素能大赛每日一练 -->
        <div class="panel wb-card quiz-moment">
          <div class="panel-header">
            <h2 class="panel-title">素能大赛每日题库</h2>
            <span class="moment-status tabular-nums" :class="{ done: data.today_quiz && data.today_quiz.score >= 0 }">
              {{ data.today_quiz && data.today_quiz.score >= 0 ? `已测 ${data.today_quiz.score} 分` : '今日待练' }}
            </span>
          </div>

          <div class="quiz-breakdown">
            <div class="qb-cell">
              <div class="qb-num tabular-nums">10</div>
              <div class="qb-label">单选题</div>
            </div>
            <div class="qb-cell">
              <div class="qb-num tabular-nums">10</div>
              <div class="qb-label">填空题</div>
            </div>
            <div class="qb-cell">
              <div class="qb-num tabular-nums">1</div>
              <div class="qb-label">案例分析</div>
            </div>
            <div class="qb-cell">
              <div class="qb-num tabular-nums">1</div>
              <div class="qb-label">谈心谈话</div>
            </div>
          </div>

          <el-button type="primary" class="quiz-cta" @click="router.push('/quiz')">
            {{ data.today_quiz && data.today_quiz.score >= 0 ? '复盘解析与错题' : '开始今日练习' }}
          </el-button>
        </div>

        <!-- 待办提醒 -->
        <div class="panel wb-card">
          <div class="panel-header">
            <h2 class="panel-title">待办提醒</h2>
            <router-link to="/reminders" class="text-link">管理</router-link>
          </div>

          <div v-if="data.reminders.length === 0" class="empty-line">当前没有待办提醒。</div>

          <div v-else class="divider-list">
            <div v-for="rem in data.reminders" :key="rem.id" class="todo-row">
              <el-checkbox
                :model-value="rem.is_done === 1"
                @change="finishReminder(rem.id)"
              />
              <div class="todo-body">
                <div class="todo-title">{{ rem.title }}</div>
                <div class="todo-time tabular-nums">{{ rem.remind_at }}</div>
              </div>
            </div>
          </div>
        </div>

        <!-- 快捷链接入口（取 6 个保持双列对称平衡） -->
        <div class="panel wb-card">
          <div class="panel-header">
            <h2 class="panel-title">快捷链接</h2>
            <router-link to="/links" class="text-link">全部</router-link>
          </div>
          <div class="quick-grid">
            <a
              v-for="lk in data.quick_links.slice(0, 6)"
              :key="lk.id"
              :href="lk.url"
              target="_blank"
              rel="noopener noreferrer"
              class="quick-item"
            >
              <span class="quick-name">{{ lk.title }}</span>
              <span class="quick-arrow">↗</span>
            </a>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { dashboardApi, archiveApi, remindersApi } from '@/api'
import { useTheme } from '@/composables/useTheme'
import { useAiAssistant } from '@/composables/useAiAssistant'

const router = useRouter()
const { teacherName } = useTheme()
const { openAiAssistant } = useAiAssistant()
const loading = ref(false)
const feedTab = ref('news')

const data = ref({
  today: '',
  stats: {
    student_total: 0,
    risk_high: 0,
    risk_key: 0,
    risk_watch: 0,
    risk_normal: 0,
    talk_total: 0,
    due_talk_count: 0,
    overdue_talk_count: 0,
    emp_total: 0,
    emp_done: 0,
    emp_rate: 0,
    archive_files: 0,
    pending_reminders: 0
  },
  talk_reminders: [],
  reminders: [],
  news: [],
  today_quiz: null,
  recent_files: [],
  quick_links: []
})

const greetingText = computed(() => {
  const h = new Date().getHours()
  if (h < 12) return '早上好'
  if (h < 18) return '下午好'
  return '晚上好'
})

const todayDisplay = computed(() => {
  const d = new Date()
  const weeks = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
  return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日 ${weeks[d.getDay()]}`
})

const riskSegments = computed(() => {
  const s = data.value.stats || {}
  const high = Number(s.risk_high || 0)
  const key = Number(s.risk_key || 0)
  const watch = Number(s.risk_watch || 0)
  const normal = Number(s.risk_normal || 0)
  const total = Math.max(high + key + watch + normal, 1)
  return [
    { key: 'high', label: '高危', count: high, pct: Math.round((high / total) * 1000) / 10 },
    { key: 'key', label: '重点', count: key, pct: Math.round((key / total) * 1000) / 10 },
    { key: 'watch', label: '关注', count: watch, pct: Math.round((watch / total) * 1000) / 10 },
    { key: 'normal', label: '正常', count: normal, pct: Math.round((normal / total) * 1000) / 10 }
  ]
})

const empBarWidth = computed(() => {
  const r = Number(data.value.stats?.emp_rate || 0)
  return Math.max(0, Math.min(100, r))
})

async function loadDashboard() {
  loading.value = true
  try {
    data.value = await dashboardApi.get()
  } catch (e) {} finally {
    loading.value = false
  }
}

function goLogTalk(item) {
  router.push({
    path: '/talks',
    query: {
      student_id: String(item.id),
      risk_level: item.risk_level || 'normal'
    }
  })
}

async function openArchiveFile(path) {
  try {
    await archiveApi.open(path)
  } catch (e) {
    ElMessage.error('打开文件失败')
  }
}

async function finishReminder(id) {
  try {
    const res = await remindersApi.toggle(id)
    if (res.advanced_to) {
      ElMessage.success(`已完成本期，下次周期提醒已顺延至 ${res.advanced_to}`)
    } else {
      ElMessage.success('已完成该待办')
    }
    await loadDashboard()
  } catch (e) {
    ElMessage.error('更新待办状态失败')
  }
}

function riskLabel(level) {
  return { high: '高危', key: '重点', watch: '关注', normal: '正常' }[level] || '正常'
}

onMounted(loadDashboard)
</script>

<style scoped>
.dashboard {
  max-width: 1360px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.page-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding: 4px 0;
}

.page-title {
  margin: 0;
  font-size: 24px;
  font-weight: 600;
  line-height: 1.25;
  color: var(--wb-text-primary);
  letter-spacing: -0.01em;
}

.page-meta {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--wb-text-secondary);
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

/* 非对称三卡聚焦行 */
.hero-grid {
  display: grid;
  grid-template-columns: 1.38fr 0.95fr 1fr;
  gap: 14px;
}

@media (max-width: 900px) {
  .hero-grid {
    grid-template-columns: 1fr 1fr;
  }
  .hero-focus {
    grid-column: 1 / -1;
  }
}

@media (max-width: 640px) {
  .hero-grid {
    grid-template-columns: 1fr;
  }
}

.hero-card {
  padding: 20px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

.hero-card:hover {
  border-color: var(--wb-border-strong);
}

.hero-focus {
  border-left: 3px solid var(--wb-primary);
}

.hero-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.due-summary {
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
  text-align: right;
  flex-shrink: 0;
}

.due-summary:hover {
  border-color: var(--wb-primary);
}

.due-summary-num {
  font-size: 20px;
  font-weight: 600;
  line-height: 1.1;
  color: var(--wb-text-primary);
}

.due-summary-num.alert {
  color: var(--wb-semantic-danger);
}

.due-summary-label {
  margin-top: 2px;
  font-size: 11.5px;
  color: var(--wb-text-secondary);
}

.stat-label {
  font-size: 13px;
  font-weight: 500;
  color: var(--wb-text-secondary);
  white-space: nowrap;
}

.stat-figure {
  margin-top: 8px;
  font-size: 30px;
  font-weight: 600;
  line-height: 1.1;
  color: var(--wb-text-primary);
}

.stat-unit {
  font-size: 13px;
  font-weight: 400;
  color: var(--wb-text-secondary);
  margin-left: 4px;
}

.stat-sub {
  margin-top: 8px;
  font-size: 12px;
  color: var(--wb-text-muted);
}

.risk-bar {
  margin-top: 14px;
  height: 8px;
  border-radius: 99px;
  background: var(--wb-bg-soft);
  overflow: hidden;
  display: flex;
}

.risk-seg {
  height: 100%;
  transition: width 0.25s var(--wb-ease);
}

.risk-seg.high { background: var(--wb-risk-high); }
.risk-seg.key { background: var(--wb-risk-key); }
.risk-seg.watch { background: var(--wb-risk-watch); }
.risk-seg.normal { background: var(--wb-risk-normal); }

.risk-legend {
  margin-top: 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px 10px;
  font-size: 11.5px;
  color: var(--wb-text-secondary);
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}

.legend-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

.legend-dot.high { background: var(--wb-risk-high); }
.legend-dot.key { background: var(--wb-risk-key); }
.legend-dot.watch { background: var(--wb-risk-watch); }
.legend-dot.normal { background: var(--wb-risk-normal); }

.legend-val {
  color: var(--wb-text-primary);
  font-weight: 600;
}

.emp-track {
  margin-top: 16px;
  height: 8px;
  border-radius: 99px;
  background: var(--wb-bg-soft);
  overflow: hidden;
}

.emp-fill {
  height: 100%;
  border-radius: 99px;
  background: var(--wb-primary);
  transition: width 0.25s var(--wb-ease);
}

.hero-dual {
  cursor: default;
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  grid-template-rows: 1fr auto;
  align-items: center;
  gap: 8px 16px;
}

.dual-item {
  cursor: pointer;
  padding: 4px 2px;
  border-radius: 8px;
}

.dual-item:hover .stat-label {
  color: var(--wb-primary);
}

.dual-sep {
  width: 1px;
  height: 44px;
  background: var(--wb-border);
}

.dual-foot {
  grid-column: 1 / -1;
  margin-top: 2px;
  padding-top: 10px;
  border-top: 1px solid var(--wb-border);
}

/* 主双栏 */
.main-grid {
  display: grid;
  grid-template-columns: 1.6fr 1fr;
  gap: 20px;
  align-items: start;
}

@media (max-width: 960px) {
  .main-grid {
    grid-template-columns: 1fr;
  }
}

.col-left,
.col-right {
  display: flex;
  flex-direction: column;
  gap: 20px;
  min-width: 0;
}

.panel {
  padding: 20px 24px;
  min-width: 0;
  overflow: hidden;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.tab-panel-header {
  gap: 12px;
  flex-wrap: wrap;
}

.inline-tabs {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px;
  border-radius: 8px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
}

.tab-pill {
  height: 28px;
  padding: 0 12px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--wb-text-secondary);
  font-size: 13px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  transition: background-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease);
}

.tab-pill.active {
  background: var(--wb-bg-card);
  color: var(--wb-text-primary);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.12);
}

.tab-count {
  font-size: 11px;
  color: var(--wb-text-muted);
}

.panel-title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--wb-text-primary);
}

.text-link {
  font-size: 13px;
  color: var(--wb-primary);
  text-decoration: none;
  font-weight: 500;
}

.text-link:hover {
  text-decoration: underline;
}

.empty-line {
  padding: 16px 0 4px;
  font-size: 13px;
  color: var(--wb-text-secondary);
  line-height: 1.65;
}

.divider-list {
  display: flex;
  flex-direction: column;
}

.list-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 4px;
  border-top: 1px solid var(--wb-border);
  transition: background-color var(--wb-dur-fast) var(--wb-ease);
}

.list-row:first-child {
  border-top: none;
  padding-top: 4px;
}

.list-row.clickable {
  cursor: pointer;
  border-radius: 6px;
  padding-left: 8px;
  padding-right: 8px;
  margin: 0 -8px;
}

.list-row.clickable:hover {
  background: var(--wb-bg-soft);
}

.row-main {
  min-width: 0;
  flex: 1;
}

.row-primary {
  display: flex;
  align-items: center;
  gap: 8px;
}

.risk-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
  background: var(--wb-text-muted);
}

.risk-dot.high { background: var(--wb-risk-high); }
.risk-dot.key { background: var(--wb-risk-key); }
.risk-dot.watch { background: var(--wb-risk-watch); }

.row-name {
  font-size: 14px;
  font-weight: 500;
  color: var(--wb-text-primary);
}

.row-meta {
  font-size: 12px;
  color: var(--wb-text-muted);
}

.row-secondary {
  margin-top: 4px;
  padding-left: 14px;
  font-size: 12.5px;
  color: var(--wb-text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.row-right-wrap {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.row-right {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}

.row-talk-btn {
  height: 28px;
  padding: 0 10px;
  border-radius: 6px;
  border: 1px solid var(--wb-border-strong);
  background: var(--wb-bg-card);
  color: var(--wb-primary);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: background-color var(--wb-dur-fast) var(--wb-ease),
              border-color var(--wb-dur-fast) var(--wb-ease);
}

.row-talk-btn:hover {
  border-color: var(--wb-primary);
  background: var(--wb-primary-soft);
}

.risk-text {
  font-size: 12px;
  font-weight: 500;
}

.risk-text.high { color: var(--wb-risk-high); font-weight: 600; }
.risk-text.key { color: var(--wb-risk-key); }
.risk-text.watch { color: var(--wb-risk-watch); }

.due-label {
  font-size: 12px;
  color: var(--wb-text-muted);
}

.due-label.overdue {
  color: var(--wb-primary);
  font-weight: 600;
}

.news-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 8px;
  margin: 0 -8px;
  border-top: 1px solid var(--wb-border);
  border-radius: 6px;
  cursor: pointer;
  transition: background-color var(--wb-dur-fast) var(--wb-ease);
}

.news-row:first-child {
  border-top: none;
}

.news-row:hover {
  background: var(--wb-bg-soft);
}

.news-kind {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  width: 48px;
  flex-shrink: 0;
  font-size: 12px;
  font-weight: 500;
  color: var(--wb-text-secondary);
}

.kind-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--wb-text-muted);
}

.news-kind.ideology {
  color: var(--wb-primary);
}

.news-kind.ideology .kind-dot {
  background: var(--wb-primary);
}

.news-title {
  flex: 1;
  font-size: 13.5px;
  color: var(--wb-text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.news-source {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--wb-text-muted);
}

.file-name {
  font-size: 13.5px;
  color: var(--wb-text-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.file-time {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--wb-text-muted);
}

.quiz-moment {
  border-top: 2px solid var(--wb-primary);
}

.moment-status {
  font-size: 12px;
  font-weight: 500;
  color: var(--wb-text-secondary);
}

.moment-status.done {
  color: var(--wb-semantic-ok);
}

.quiz-breakdown {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 6px;
  margin: 12px 0 16px;
}

@media (max-width: 1120px) {
  .quiz-breakdown {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.qb-cell {
  padding: 10px 4px;
  border-radius: 8px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
  text-align: center;
}

.qb-num {
  font-size: 20px;
  font-weight: 600;
  line-height: 1.2;
  color: var(--wb-primary);
}

.qb-label {
  margin-top: 4px;
  font-size: 11.5px;
  white-space: nowrap;
  color: var(--wb-text-secondary);
}

.quiz-cta {
  width: 100%;
  height: 36px;
}

.todo-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 0;
  border-top: 1px solid var(--wb-border);
}

.todo-row:first-child {
  border-top: none;
  padding-top: 4px;
}

.todo-body {
  flex: 1;
  min-width: 0;
}

.todo-title {
  font-size: 13.5px;
  color: var(--wb-text-primary);
  line-height: 1.45;
}

.todo-time {
  margin-top: 2px;
  font-size: 12px;
  color: var(--wb-text-muted);
}

.quick-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.quick-item {
  height: 36px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid var(--wb-border);
  background: var(--wb-bg-card);
  color: var(--wb-text-primary);
  text-decoration: none;
  font-size: 13px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  transition: border-color var(--wb-dur-fast) var(--wb-ease),
              background-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease);
}

.quick-item:hover {
  border-color: var(--wb-primary);
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
}

.quick-name {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.quick-arrow {
  font-size: 12px;
  color: var(--wb-text-muted);
  flex-shrink: 0;
}

.quick-item:hover .quick-arrow {
  color: var(--wb-primary);
}

@media (max-width: 768px) {
  .dashboard {
    gap: 14px;
  }

  .page-title {
    font-size: 20px;
  }

  .hero-card {
    padding: 16px;
  }

  .stat-figure {
    font-size: 26px;
  }

  .panel {
    padding: 16px;
  }

  .news-source,
  .row-talk-btn {
    display: none;
  }

  .quiz-breakdown {
    gap: 6px;
  }

  .qb-cell {
    padding: 10px 4px;
  }
}
</style>
