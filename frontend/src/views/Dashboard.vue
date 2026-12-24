<template>
  <div class="dashboard" v-loading="loading">
    <!-- 开放式页眉：告别渐变横幅卡片，保留韩老师专属问候 + 一主一次操作 -->
    <header class="page-header">
      <div>
        <h1 class="page-title">{{ greetingText }}，{{ teacherName }}</h1>
        <p class="page-meta">{{ todayDisplay }} · 本地台账与归档实时同步</p>
      </div>
      <div class="header-actions">
        <el-button type="primary" @click="router.push('/talks')">记一次谈话</el-button>
        <el-button @click="router.push('/reminders')">新建提醒</el-button>
      </div>
    </header>

    <!-- 四栏关键指标：纯数字层次（tabular-nums），无杂色图标块 -->
    <section class="stats-grid">
      <div class="stat-card wb-card" @click="router.push('/students')">
        <div class="stat-label">在籍带班学生</div>
        <div class="stat-figure tabular-nums">
          {{ data.stats.student_total }}<span class="stat-unit">人</span>
        </div>
        <div class="stat-sub">累计谈心谈话 {{ data.stats.talk_total }} 次</div>
      </div>

      <div class="stat-card wb-card" @click="router.push('/talks')">
        <div class="stat-label">重点复谈关注</div>
        <div class="stat-figure tabular-nums" :class="{ alert: data.stats.due_talk_count > 0 }">
          {{ data.stats.due_talk_count }}<span class="stat-unit">人</span>
        </div>
        <div class="stat-sub">按风险等级自动提醒复谈</div>
      </div>

      <div class="stat-card wb-card" @click="router.push('/employment')">
        <div class="stat-label">毕业去向落实率</div>
        <div class="stat-figure tabular-nums">
          {{ data.stats.emp_rate }}<span class="stat-unit">%</span>
        </div>
        <div class="stat-sub">已录入毕业生 {{ data.stats.emp_total }} 人</div>
      </div>

      <div class="stat-card wb-card" @click="router.push('/archive/01-常规工作材料归档')">
        <div class="stat-label">本地归档文档</div>
        <div class="stat-figure tabular-nums">
          {{ data.stats.archive_files }}<span class="stat-unit">份</span>
        </div>
        <div class="stat-sub">当前待办提醒 {{ data.stats.pending_reminders }} 条</div>
      </div>
    </section>

    <!-- 非对称双栏主内容区（左 62% 事务与情报流，右 38% 练习高光卡与待办工具） -->
    <section class="main-grid">
      <div class="col-left">
        <!-- 重点复谈队列 -->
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
              @click="router.push('/talks')"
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
              <div class="row-right tabular-nums">
                <span class="risk-text" :class="item.risk_level">{{ riskLabel(item.risk_level) }}</span>
                <span class="due-label" :class="{ overdue: item.overdue }">
                  {{ item.overdue ? `已逾期 ${Math.abs(item.days_left)} 天` : item.days_left === 0 ? '今日复谈' : `${item.days_left} 天后` }}
                </span>
              </div>
            </div>
          </div>
        </div>

        <!-- 今日时政与思政推送（4 时政 + 2 思政，克制点状分类） -->
        <div class="panel wb-card">
          <div class="panel-header">
            <h2 class="panel-title">今日时政与思政要点</h2>
            <router-link to="/daily-news" class="text-link">阅读详情</router-link>
          </div>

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
        </div>

        <!-- 最近归档文件 -->
        <div class="panel wb-card">
          <div class="panel-header">
            <h2 class="panel-title">最近归档的文件</h2>
            <router-link to="/archive/01-常规工作材料归档" class="text-link">打开归档库</router-link>
          </div>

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

const router = useRouter()
const { teacherName } = useTheme()
const loading = ref(false)
const data = ref({
  today: '',
  stats: {
    student_total: 0, talk_total: 0, due_talk_count: 0,
    emp_total: 0, emp_rate: 0, archive_files: 0, pending_reminders: 0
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

async function loadDashboard() {
  loading.value = true
  try {
    data.value = await dashboardApi.get()
  } catch (e) {} finally {
    loading.value = false
  }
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

/* 开放式页眉 */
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

/* 四栏数字统计卡（纯数字层次） */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

@media (max-width: 1024px) {
  .stats-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.stat-card {
  padding: 20px;
  cursor: pointer;
}

.stat-card:hover {
  border-color: var(--wb-border-strong);
}

.stat-label {
  font-size: 13px;
  font-weight: 500;
  color: var(--wb-text-secondary);
}

.stat-figure {
  margin-top: 8px;
  font-size: 30px;
  font-weight: 600;
  line-height: 1.1;
  color: var(--wb-text-primary);
}

.stat-figure.alert {
  color: var(--wb-semantic-danger);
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

/* 清爽分割线列表 */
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

.risk-dot.high { background: var(--wb-semantic-danger); }
.risk-dot.key { background: var(--wb-semantic-warn); }
.risk-dot.watch { background: var(--wb-primary); }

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
}

.row-right {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  flex-shrink: 0;
}

.risk-text {
  font-size: 12px;
  font-weight: 500;
}

.risk-text.high { color: var(--wb-semantic-danger); }
.risk-text.key { color: var(--wb-semantic-warn); }
.risk-text.watch { color: var(--wb-primary); }

.due-label {
  font-size: 12px;
  color: var(--wb-text-muted);
}

.due-label.overdue {
  color: var(--wb-semantic-danger);
  font-weight: 500;
}

/* 新闻条目：极简圆点区分时政与思政 */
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

/* 高光时刻卡：素能大赛每日一练 */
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
  gap: 8px;
  margin: 12px 0 16px;
}

.qb-cell {
  padding: 12px 8px;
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
  font-size: 12px;
  color: var(--wb-text-secondary);
}

.quiz-cta {
  width: 100%;
  height: 36px;
}

/* 待办列表 */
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

/* 快捷链接：双列 6 项对称整齐 */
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

  .stats-grid {
    gap: 10px;
  }

  .stat-card {
    padding: 14px;
  }

  .stat-figure {
    font-size: 26px;
  }

  .panel {
    padding: 16px;
  }

  .news-source {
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
