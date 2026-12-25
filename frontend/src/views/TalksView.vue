<template>
  <div class="talks-page">
    <RosterSwitch />

    <!-- 顶部复谈提醒看板 -->
    <section class="reminder-panel wb-card">
      <div class="section-head">
        <div class="section-title">
          <span>重点关注学生 · 复谈提醒队列</span>
          <span class="count-meta tabular-nums">{{ reminders.length }} 人</span>
        </div>
        <span class="cycle-hint">
          当前提醒周期：高危 {{ riskDays.high }} 天 / 重点 {{ riskDays.key }} 天 / 关注 {{ riskDays.watch }} 天
        </span>
      </div>

      <div v-if="reminders.length === 0" class="empty-reminder">
        暂无需要定期复谈的重点关注学生。
      </div>

      <div v-else class="reminder-grid">
        <div
          v-for="r in reminders"
          :key="r.id"
          class="rem-card"
          :class="{ overdue: r.overdue, soon: r.due_soon }"
        >
          <div class="rem-top">
            <div>
              <span class="rem-name">{{ r.name }}</span>
              <span class="rem-cls">{{ r.class_name }}</span>
            </div>
            <el-tag :type="riskTagType(r.risk_level)" size="small">{{ riskLabel(r.risk_level) }}</el-tag>
          </div>
          <div class="rem-mid">
            上次谈话：{{ r.last_talk_date || '尚未记录' }}
            <span v-if="r.last_topic">（{{ r.last_topic }}）</span>
          </div>
          <div class="rem-bottom">
            <span class="due-text" :class="{ danger: r.overdue }">
              <template v-if="r.overdue">已逾期 {{ Math.abs(r.days_left) }} 天</template>
              <template v-else-if="r.days_left === 0">今日建议复谈</template>
              <template v-else>{{ r.days_left }} 天后复谈（{{ r.next_talk_date }}）</template>
            </span>
            <el-button type="primary" size="small" plain @click="openNewTalkForStudent(r)">
              记录复谈
            </el-button>
          </div>
        </div>
      </div>
    </section>

    <!-- 谈心谈话记录台账 -->
    <section class="table-panel wb-card">
      <div class="toolbar">
        <div class="filters">
          <el-input
            v-model="searchQ"
            placeholder="搜索姓名 / 学号 / 谈话主题 / 内容"
            clearable
            style="width: 300px"
            @input="debouncedLoad"
            @clear="loadAll"
          >
            <template #prefix><el-icon><Search /></el-icon></template>
          </el-input>

          <el-select
            v-model="filterRisk"
            placeholder="全部风险等级"
            clearable
            style="width: 150px"
            @change="loadTalks"
          >
            <el-option label="高危" value="high" />
            <el-option label="重点" value="key" />
            <el-option label="关注" value="watch" />
            <el-option label="正常" value="normal" />
          </el-select>

          <span class="count-pill">累计 {{ summary.total }} 条 · 本月 {{ summary.this_month }} 条</span>
        </div>

        <div class="actions">
          <el-button @click="openAiAssistant({ prompt: '帮我记录一次谈心谈话：' })">
            <el-icon><MagicStick /></el-icon>
            <span>AI 记谈话 / 传表</span>
          </el-button>
          <el-button @click="exportTalks">
            <el-icon><Download /></el-icon>
            <span>导出台账</span>
          </el-button>
          <el-button type="primary" @click="openTalkDialog(null)">
            <el-icon><Plus /></el-icon>
            <span>新增谈话记录</span>
          </el-button>
        </div>
      </div>

      <el-table v-loading="loading" :data="talks" style="width: 100%; margin-top: 14px">
        <el-table-column prop="talk_date" label="谈话日期" width="115" />
        <el-table-column label="学生" width="150">
          <template #default="{ row }">
            <div class="stu-cell">
              <strong>{{ row.student_name }}</strong>
              <span class="sub">{{ row.class_name }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="method" label="方式" width="85" />
        <el-table-column prop="topic" label="主题" width="150" show-overflow-tooltip />
        <el-table-column prop="content" label="谈话内容" min-width="220" show-overflow-tooltip />
        <el-table-column label="评估等级" width="90">
          <template #default="{ row }">
            <el-tag :type="riskTagType(row.risk_level)" size="small" effect="light">
              {{ riskLabel(row.risk_level) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="next_talk_date" label="建议复谈" width="115" />
        <el-table-column label="操作" width="130" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openTalkDialog(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="deleteTalk(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </section>

    <!-- 新增/编辑谈心谈话弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑谈心谈话' : '新增谈心谈话'"
      width="580px"
    >
      <el-form :model="form" label-width="96px">
        <el-form-item label="选择学生" required>
          <el-select
            v-model="form.student_id"
            filterable
            placeholder="输入姓名或学号搜索学生"
            style="width: 100%"
          >
            <el-option
              v-for="s in studentOptions"
              :key="s.id"
              :label="`${s.name}（${s.student_no} · ${s.class_name || '未分班'}）`"
              :value="s.id"
            />
          </el-select>
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="谈话日期" required>
              <el-date-picker
                v-model="form.talk_date"
                type="date"
                value-format="YYYY-MM-DD"
                style="width: 100%"
                @change="onAutoNextDateTrigger"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="谈话方式">
              <el-select v-model="form.method" style="width: 100%">
                <el-option v-for="m in ['面谈', '电话', '微信', '宿舍走访', '家长沟通']" :key="m" :label="m" :value="m" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="谈话主题" required>
          <el-input v-model="form.topic" placeholder="如 学业预警跟进 / 心理情绪疏导 / 就业指导" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="风险等级">
              <el-select v-model="form.risk_level" style="width: 100%" @change="onAutoNextDateTrigger">
                <el-option label="正常（无需定期复谈）" value="normal" />
                <el-option :label="`关注（${riskDays.watch} 天复谈）`" value="watch" />
                <el-option :label="`重点（${riskDays.key} 天复谈）`" value="key" />
                <el-option :label="`高危（${riskDays.high} 天复谈）`" value="high" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="下次复谈">
              <el-date-picker
                v-model="form.next_talk_date"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="留空则按风险自动算"
                clearable
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="谈话内容">
          <el-input v-model="form.content" type="textarea" :rows="4" placeholder="记录学生近况、核心问题与谈话要点（仅存本地）" />
        </el-form-item>
        <el-form-item label="后续跟进">
          <el-input v-model="form.follow_up" type="textarea" :rows="2" placeholder="如 联系家长 / 安排班委陪伴 / 预约心理中心" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveTalk">保存记录</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { studentsApi, talksApi } from '@/api'
import { getLocalDateStr } from '@/utils/date'
import { useAiAssistant } from '@/composables/useAiAssistant'
import RosterSwitch from '@/components/RosterSwitch.vue'

const route = useRoute()
const router = useRouter()
const { openAiAssistant } = useAiAssistant()

const loading = ref(false)
const talks = ref([])
const reminders = ref([])
const riskDays = ref({ high: 7, key: 14, watch: 30 })
const summary = ref({ total: 0, this_month: 0 })
const studentOptions = ref([])

const searchQ = ref('')
const filterRisk = ref('')

const dialogVisible = ref(false)
const editingId = ref(null)
const defaultForm = () => ({
  student_id: null,
  talk_date: getLocalDateStr(),
  method: '面谈',
  topic: '',
  risk_level: 'normal',
  next_talk_date: '',
  content: '',
  follow_up: ''
})
const form = ref(defaultForm())

let timer = null
function debouncedLoad() {
  clearTimeout(timer)
  timer = setTimeout(loadTalks, 240)
}

async function loadTalks() {
  loading.value = true
  try {
    const res = await talksApi.list({ q: searchQ.value, risk_level: filterRisk.value })
    talks.value = res.items || []
    summary.value = res.summary || summary.value
  } catch (e) {
    ElMessage.error('加载谈话记录失败')
  } finally {
    loading.value = false
  }
}

async function loadReminders() {
  try {
    const res = await talksApi.reminders()
    reminders.value = res.items || []
    if (res.risk_days) riskDays.value = res.risk_days
  } catch (e) {}
}

async function loadStudentOptions() {
  try {
    const res = await studentsApi.list()
    studentOptions.value = res.items || []
  } catch (e) {}
}

async function loadAll() {
  await Promise.all([loadTalks(), loadReminders(), loadStudentOptions()])
}

function openTalkDialog(row) {
  if (row) {
    editingId.value = row.id
    form.value = {
      student_id: row.student_id,
      talk_date: row.talk_date,
      method: row.method,
      topic: row.topic,
      risk_level: row.risk_level,
      next_talk_date: row.next_talk_date || '',
      content: row.content || '',
      follow_up: row.follow_up || ''
    }
  } else {
    editingId.value = null
    form.value = defaultForm()
  }
  dialogVisible.value = true
}

function openNewTalkForStudent(r) {
  editingId.value = null
  form.value = {
    ...defaultForm(),
    student_id: r.id,
    risk_level: r.risk_level
  }
  dialogVisible.value = true
}

function onAutoNextDateTrigger() {
  // 切换风险等级或谈话日期时清空旧的下次复谈日期，交由后端按最新周期重算（正常等级则清空）
  form.value.next_talk_date = ''
}

async function saveTalk() {
  if (!form.value.student_id) {
    ElMessage.warning('请先选择学生（若暂无学生，请先到「学生信息管理」录入或导入）')
    return
  }
  if (!form.value.topic.trim()) {
    ElMessage.warning('请填写谈话主题')
    return
  }
  try {
    if (editingId.value) {
      await talksApi.update(editingId.value, form.value)
      ElMessage.success('已更新')
    } else {
      await talksApi.create(form.value)
      ElMessage.success('已保存谈话记录')
    }
    dialogVisible.value = false
    loadAll()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  }
}

async function deleteTalk(row) {
  try {
    await ElMessageBox.confirm(`确定删除这条与「${row.student_name}」的谈话记录吗？`, '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消'
    })
    await talksApi.remove(row.id)
    ElMessage.success('已删除')
    loadAll()
  } catch (e) {}
}

function exportTalks() {
  window.open(talksApi.exportUrl, '_blank')
}

function riskLabel(level) {
  return { high: '高危', key: '重点', watch: '关注', normal: '正常' }[level] || '正常'
}

function riskTagType(level) {
  return { high: 'danger', key: 'warning', watch: 'info', normal: 'success' }[level] || 'info'
}

onMounted(async () => {
  await loadAll()
  if (route.query.student_id) {
    const sid = Number(route.query.student_id)
    if (Number.isFinite(sid) && sid > 0) {
      editingId.value = null
      form.value = {
        ...defaultForm(),
        student_id: sid,
        risk_level: String(route.query.risk_level || 'normal')
      }
      dialogVisible.value = true
      router.replace('/talks')
    }
  } else if (route.query.new === '1') {
    openTalkDialog(null)
    router.replace('/talks')
  }
})
</script>

<style scoped>
.talks-page {
  max-width: 1320px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.reminder-panel, .table-panel {
  padding: 18px 20px;
}

.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 14px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 600;
}

.cycle-hint {
  font-size: 12px;
  color: var(--wb-text-muted);
}

.empty-reminder {
  padding: 18px;
  text-align: center;
  color: var(--wb-text-muted);
  background: var(--wb-bg-soft);
  border-radius: 10px;
  font-size: 13px;
}

.reminder-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

@media (max-width: 1024px) {
  .reminder-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .reminder-grid {
    grid-template-columns: 1fr;
  }
}

.rem-card {
  padding: 13px 15px;
  border-radius: 10px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.rem-card.overdue {
  border-color: var(--wb-primary);
  background: var(--wb-semantic-danger-bg);
}

.rem-card.soon {
  border-color: var(--wb-border-strong);
  background: var(--wb-bg-card);
}

.rem-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.rem-name {
  font-weight: 600;
  font-size: 14px;
}

.rem-cls {
  font-size: 12px;
  color: var(--wb-text-muted);
  margin-left: 6px;
}

.rem-mid {
  font-size: 12.5px;
  color: var(--wb-text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rem-bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 2px;
}

.due-text {
  font-size: 12px;
  color: var(--wb-primary);
  font-weight: 500;
}

.due-text.danger {
  color: var(--wb-primary);
  font-weight: 600;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.filters, .actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.count-pill {
  font-size: 12.5px;
  color: var(--wb-text-muted);
}

.stu-cell {
  display: flex;
  flex-direction: column;
}

.stu-cell .sub {
  font-size: 11.5px;
  color: var(--wb-text-muted);
}
</style>
