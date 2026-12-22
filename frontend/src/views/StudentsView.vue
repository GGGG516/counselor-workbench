<template>
  <div class="students-page">
    <!-- 顶部统计筛选卡片 -->
    <section class="summary-strip">
      <div
        class="sum-card wb-card"
        :class="{ active: filterRisk === '' }"
        @click="selectRiskFilter('')"
      >
        <div class="sum-label">全部学生</div>
        <div class="sum-num">{{ summary.total }}</div>
      </div>
      <div
        class="sum-card wb-card risk-high"
        :class="{ active: filterRisk === 'high' }"
        @click="selectRiskFilter('high')"
      >
        <div class="sum-label">高危关注</div>
        <div class="sum-num">{{ summary.high }}</div>
      </div>
      <div
        class="sum-card wb-card risk-key"
        :class="{ active: filterRisk === 'key' }"
        @click="selectRiskFilter('key')"
      >
        <div class="sum-label">重点关注</div>
        <div class="sum-num">{{ summary.key }}</div>
      </div>
      <div
        class="sum-card wb-card risk-watch"
        :class="{ active: filterRisk === 'watch' }"
        @click="selectRiskFilter('watch')"
      >
        <div class="sum-label">一般关注</div>
        <div class="sum-num">{{ summary.watch }}</div>
      </div>
      <div
        class="sum-card wb-card risk-normal"
        :class="{ active: filterRisk === 'normal' }"
        @click="selectRiskFilter('normal')"
      >
        <div class="sum-label">正常状态</div>
        <div class="sum-num">{{ summary.normal }}</div>
      </div>
    </section>

    <!-- 工具栏与表格 -->
    <section class="main-panel wb-card">
      <div class="toolbar">
        <div class="filters">
          <el-input
            v-model="searchQ"
            placeholder="输入姓名 / 学号 / 班级 / 宿舍 / 籍贯 / 特长检索"
            clearable
            class="search-input"
            @input="debouncedLoad"
            @clear="loadStudents"
          >
            <template #prefix><el-icon><Search /></el-icon></template>
          </el-input>

          <el-select
            v-model="filterClass"
            placeholder="全部班级"
            clearable
            style="width: 170px"
            @change="loadStudents"
          >
            <el-option v-for="c in classes" :key="c" :label="c" :value="c" />
          </el-select>
        </div>

        <div class="actions">
          <input
            ref="importInputRef"
            type="file"
            accept=".xlsx,.xlsm"
            style="display: none"
            @change="handleImportFile"
          />
          <el-button @click="downloadTemplate">
            <el-icon><Download /></el-icon>
            <span>下载模板</span>
          </el-button>
          <el-button @click="importInputRef?.click()">
            <el-icon><Upload /></el-icon>
            <span>导入 Excel</span>
          </el-button>
          <el-button @click="exportExcel">
            <el-icon><Document /></el-icon>
            <span>导出台账</span>
          </el-button>
          <el-button type="primary" @click="openStudentDialog(null)">
            <el-icon><Plus /></el-icon>
            <span>新增学生</span>
          </el-button>
        </div>
      </div>

      <el-table
        v-loading="loading"
        :data="students"
        style="width: 100%; margin-top: 14px"
        @row-click="openDetailDrawer"
        row-class-name="clickable-row"
      >
        <el-table-column prop="student_no" label="学号" width="125" />
        <el-table-column label="姓名" width="110">
          <template #default="{ row }">
            <span class="stu-name">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="gender" label="性别" width="65" />
        <el-table-column prop="class_name" label="班级" min-width="140" />
        <el-table-column prop="dorm" label="宿舍" width="120" />
        <el-table-column prop="hometown" label="籍贯" width="105" />
        <el-table-column prop="parent_phone" label="家长联系方式" width="130" />
        <el-table-column label="关注等级" width="100">
          <template #default="{ row }">
            <el-tag :type="riskTagType(row.risk_level)" size="small" effect="light">
              {{ riskLabel(row.risk_level) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="谈话次数" width="90" align="center">
          <template #default="{ row }">
            <span class="talk-count">{{ row.talk_count || 0 }} 次</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="175" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click.stop="openDetailDrawer(row)">
              档案卡
            </el-button>
            <el-button link type="primary" size="small" @click.stop="openStudentDialog(row)">
              编辑
            </el-button>
            <el-button link type="danger" size="small" @click.stop="deleteStudent(row)">
              删除
            </el-button>
          </template>
        </el-table-column>

        <template #empty>
          <div class="empty-tip">
            暂无学生数据。你可以点击右上角「下载模板」填写后「导入 Excel」，或点「新增学生」录入。
          </div>
        </template>
      </el-table>
    </section>

    <!-- 学生信息档案卡抽屉（联动谈心谈话记录） -->
    <el-drawer
      v-model="drawerVisible"
      :title="detailStudent ? `${detailStudent.name} · 学生档案卡` : '学生档案卡'"
      size="540px"
    >
      <div v-if="detailStudent" class="drawer-body">
        <div class="profile-header">
          <div class="avatar">{{ detailStudent.name.slice(-2) }}</div>
          <div class="profile-meta">
            <div class="profile-name">
              {{ detailStudent.name }}
              <el-tag :type="riskTagType(detailStudent.risk_level)" size="small">
                {{ riskLabel(detailStudent.risk_level) }}
              </el-tag>
            </div>
            <div class="profile-sub">
              {{ detailStudent.student_no }} · {{ detailStudent.class_name || '未填班级' }} · {{ detailStudent.gender || '-' }}
            </div>
            <div v-if="detailStudent.special_tags" class="profile-tags">
              <el-tag
                v-for="tag in detailStudent.special_tags.split(/[,，]/).filter(Boolean)"
                :key="tag"
                size="small"
                type="warning"
                effect="plain"
              >
                {{ tag }}
              </el-tag>
            </div>
          </div>
        </div>

        <el-descriptions :column="2" border size="small" class="info-desc">
          <el-descriptions-item label="专业">{{ detailStudent.major || '-' }}</el-descriptions-item>
          <el-descriptions-item label="年级">{{ detailStudent.grade || '-' }}</el-descriptions-item>
          <el-descriptions-item label="宿舍">{{ detailStudent.dorm || '-' }}</el-descriptions-item>
          <el-descriptions-item label="籍贯">{{ detailStudent.hometown || '-' }}</el-descriptions-item>
          <el-descriptions-item label="本人电话">{{ detailStudent.phone || '-' }}</el-descriptions-item>
          <el-descriptions-item label="政治面貌">{{ detailStudent.political_status || '-' }}</el-descriptions-item>
          <el-descriptions-item label="家长姓名">{{ detailStudent.parent_name || '-' }}</el-descriptions-item>
          <el-descriptions-item label="家长电话">{{ detailStudent.parent_phone || '-' }}</el-descriptions-item>
          <el-descriptions-item label="兴趣爱好" :span="2">{{ detailStudent.hobbies || '-' }}</el-descriptions-item>
          <el-descriptions-item label="个人特长" :span="2">{{ detailStudent.specialties || '-' }}</el-descriptions-item>
          <el-descriptions-item label="备注" :span="2">{{ detailStudent.notes || '-' }}</el-descriptions-item>
        </el-descriptions>

        <div class="drawer-section-header">
          <span>谈心谈话记录（{{ detailTalks.length }} 条）</span>
          <el-button type="primary" size="small" @click="openQuickTalkDialog">
            + 记一次谈话
          </el-button>
        </div>

        <div v-if="detailTalks.length === 0" class="no-talks">
          暂无与该生的谈心谈话记录
        </div>

        <el-timeline v-else class="talk-timeline">
          <el-timeline-item
            v-for="t in detailTalks"
            :key="t.id"
            :timestamp="`${t.talk_date} · ${t.method}`"
            placement="top"
            :type="t.risk_level === 'high' ? 'danger' : t.risk_level === 'key' ? 'warning' : 'primary'"
          >
            <div class="tl-card">
              <div class="tl-head">
                <strong>{{ t.topic }}</strong>
                <el-tag :type="riskTagType(t.risk_level)" size="small" effect="plain">
                  {{ riskLabel(t.risk_level) }}
                </el-tag>
              </div>
              <div class="tl-content">{{ t.content || '（无详细内容）' }}</div>
              <div v-if="t.follow_up" class="tl-follow">后续跟进：{{ t.follow_up }}</div>
              <div v-if="t.next_talk_date" class="tl-next">建议下次复谈：{{ t.next_talk_date }}</div>
            </div>
          </el-timeline-item>
        </el-timeline>
      </div>
    </el-drawer>

    <!-- 新增/编辑学生弹窗 -->
    <el-dialog
      v-model="studentDialogVisible"
      :title="editingId ? '编辑学生信息' : '新增学生'"
      width="680px"
    >
      <el-form :model="studentForm" label-width="96px">
        <el-row :gutter="14">
          <el-col :span="12">
            <el-form-item label="学号" required>
              <el-input v-model="studentForm.student_no" placeholder="如 2023010101" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="姓名" required>
              <el-input v-model="studentForm.name" placeholder="学生姓名" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="性别">
              <el-select v-model="studentForm.gender" clearable style="width: 100%">
                <el-option label="男" value="男" />
                <el-option label="女" value="女" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="关注等级">
              <el-select v-model="studentForm.risk_level" style="width: 100%">
                <el-option label="正常" value="normal" />
                <el-option label="关注（每月复谈）" value="watch" />
                <el-option label="重点（两周复谈）" value="key" />
                <el-option label="高危（每周复谈）" value="high" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="年级">
              <el-input v-model="studentForm.grade" placeholder="如 2023级" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="专业">
              <el-input v-model="studentForm.major" placeholder="如 汉语言文学" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="班级">
              <el-input v-model="studentForm.class_name" placeholder="如 23级汉语言1班" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="宿舍">
              <el-input v-model="studentForm.dorm" placeholder="如 东区3栋402" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="本人电话">
              <el-input v-model="studentForm.phone" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="籍贯">
              <el-input v-model="studentForm.hometown" placeholder="如 江苏南京" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="家长姓名">
              <el-input v-model="studentForm.parent_name" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="家长电话">
              <el-input v-model="studentForm.parent_phone" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="政治面貌">
              <el-input v-model="studentForm.political_status" placeholder="如 共青团员" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="特殊标记">
              <el-input v-model="studentForm.special_tags" placeholder="逗号分隔，如 心理关注,经济困难" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="兴趣爱好">
              <el-input v-model="studentForm.hobbies" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="特长">
              <el-input v-model="studentForm.specialties" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注">
              <el-input v-model="studentForm.notes" type="textarea" :rows="2" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="studentDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveStudent">保存</el-button>
      </template>
    </el-dialog>

    <!-- 在档案卡中快速记一次谈话 -->
    <el-dialog v-model="quickTalkVisible" title="记录谈心谈话" width="540px">
      <el-form :model="quickTalkForm" label-width="92px">
        <el-form-item label="谈话日期" required>
          <el-date-picker
            v-model="quickTalkForm.talk_date"
            type="date"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="方式">
          <el-select v-model="quickTalkForm.method" style="width: 100%">
            <el-option v-for="m in ['面谈', '电话', '微信', '宿舍走访', '家长沟通']" :key="m" :label="m" :value="m" />
          </el-select>
        </el-form-item>
        <el-form-item label="谈话主题" required>
          <el-input v-model="quickTalkForm.topic" placeholder="如 学业辅导 / 情绪疏导 / 宿舍沟通" />
        </el-form-item>
        <el-form-item label="风险评估">
          <el-select v-model="quickTalkForm.risk_level" style="width: 100%">
            <el-option label="正常（无需定期复谈）" value="normal" />
            <el-option label="关注（自动 30 天后提醒）" value="watch" />
            <el-option label="重点（自动 14 天后提醒）" value="key" />
            <el-option label="高危（自动 7 天后提醒）" value="high" />
          </el-select>
        </el-form-item>
        <el-form-item label="谈话内容">
          <el-input v-model="quickTalkForm.content" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="后续跟进">
          <el-input v-model="quickTalkForm.follow_up" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="quickTalkVisible = false">取消</el-button>
        <el-button type="primary" @click="saveQuickTalk">保存记录</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { studentsApi, talksApi } from '@/api'
import { getLocalDateStr } from '@/utils/date'

const loading = ref(false)
const students = ref([])
const classes = ref([])
const summary = ref({ total: 0, normal: 0, watch: 0, key: 0, high: 0 })

const searchQ = ref('')
const filterClass = ref('')
const filterRisk = ref('')
const importInputRef = ref(null)

// 抽屉详情
const drawerVisible = ref(false)
const detailStudent = ref(null)
const detailTalks = ref([])

// 学生弹窗
const studentDialogVisible = ref(false)
const editingId = ref(null)
const defaultStudentForm = () => ({
  student_no: '', name: '', gender: '', grade: '', major: '', class_name: '',
  dorm: '', phone: '', hometown: '', political_status: '', parent_name: '',
  parent_phone: '', hobbies: '', specialties: '', risk_level: 'normal',
  special_tags: '', notes: ''
})
const studentForm = ref(defaultStudentForm())

// 快捷谈话弹窗
const quickTalkVisible = ref(false)
const quickTalkForm = ref({
  student_id: null,
  talk_date: getLocalDateStr(),
  method: '面谈',
  topic: '',
  risk_level: 'normal',
  content: '',
  follow_up: ''
})

let searchTimer = null
function debouncedLoad() {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(loadStudents, 240)
}

function selectRiskFilter(level) {
  filterRisk.value = level
  loadStudents()
}

async function loadStudents() {
  loading.value = true
  try {
    const res = await studentsApi.list({
      q: searchQ.value,
      class_name: filterClass.value,
      risk_level: filterRisk.value
    })
    students.value = res.items || []
    summary.value = res.summary || summary.value
    classes.value = res.classes || []
  } catch (e) {
    ElMessage.error('加载学生列表失败')
  } finally {
    loading.value = false
  }
}

async function openDetailDrawer(row) {
  try {
    const res = await studentsApi.detail(row.id)
    detailStudent.value = res.student
    detailTalks.value = res.talks || []
    drawerVisible.value = true
  } catch (e) {
    ElMessage.error('读取学生详情失败')
  }
}

function openStudentDialog(row) {
  if (row) {
    editingId.value = row.id
    studentForm.value = { ...defaultStudentForm(), ...row }
  } else {
    editingId.value = null
    studentForm.value = defaultStudentForm()
  }
  studentDialogVisible.value = true
}

async function saveStudent() {
  if (!studentForm.value.student_no.trim() || !studentForm.value.name.trim()) {
    ElMessage.warning('请填写学号和姓名')
    return
  }
  try {
    if (editingId.value) {
      await studentsApi.update(editingId.value, studentForm.value)
      ElMessage.success('学生信息已更新')
    } else {
      await studentsApi.create(studentForm.value)
      ElMessage.success('新增学生成功')
    }
    studentDialogVisible.value = false
    loadStudents()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  }
}

async function deleteStudent(row) {
  try {
    await ElMessageBox.confirm(
      `确定删除学生「${row.name}（${row.student_no}）」吗？关联的谈心谈话记录也会一并删除。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
    await studentsApi.remove(row.id)
    ElMessage.success('已删除')
    loadStudents()
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') {
      ElMessage.error('删除失败')
    }
  }
}

function openQuickTalkDialog() {
  if (!detailStudent.value) return
  quickTalkForm.value = {
    student_id: detailStudent.value.id,
    talk_date: getLocalDateStr(),
    method: '面谈',
    topic: '',
    risk_level: detailStudent.value.risk_level || 'normal',
    content: '',
    follow_up: ''
  }
  quickTalkVisible.value = true
}

async function saveQuickTalk() {
  if (!quickTalkForm.value.topic.trim()) {
    ElMessage.warning('请填写谈话主题')
    return
  }
  try {
    await talksApi.create(quickTalkForm.value)
    ElMessage.success('谈心谈话已记录')
    quickTalkVisible.value = false
    await openDetailDrawer(detailStudent.value)
    loadStudents()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  }
}

function downloadTemplate() {
  window.open(studentsApi.templateUrl, '_blank')
}

function exportExcel() {
  window.open(studentsApi.exportUrl, '_blank')
}

async function handleImportFile(e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  if (!file) return
  loading.value = true
  try {
    const res = await studentsApi.importExcel(file)
    ElMessage.success(`导入完成：新增 ${res.inserted} 人，更新 ${res.updated} 人`)
    loadStudents()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '导入失败')
  } finally {
    loading.value = false
  }
}

function riskLabel(level) {
  return { high: '高危', key: '重点', watch: '关注', normal: '正常' }[level] || '正常'
}

function riskTagType(level) {
  return { high: 'danger', key: 'warning', watch: 'info', normal: 'success' }[level] || 'info'
}

onMounted(loadStudents)
</script>

<style scoped>
.students-page {
  max-width: 1320px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.summary-strip {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
}

.sum-card {
  padding: 14px 18px;
  cursor: pointer;
  border: 1.5px solid var(--wb-border);
}

.sum-card.active {
  border-color: var(--wb-primary);
  background: var(--wb-primary-soft);
}

.sum-label {
  font-size: 12.5px;
  color: var(--wb-text-secondary);
}

.sum-num {
  margin-top: 8px;
  font-size: 28px;
  font-weight: 600;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
  color: var(--wb-text-primary);
}

.sum-card.risk-high .sum-num { color: var(--wb-semantic-danger); }
.sum-card.risk-key .sum-num { color: var(--wb-semantic-warn); }
.sum-card.risk-watch .sum-num { color: var(--wb-primary); }
.sum-card.risk-normal .sum-num { color: var(--wb-semantic-ok); }

.main-panel {
  padding: 18px 20px;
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
  gap: 8px;
  flex-wrap: wrap;
}

.search-input {
  width: 310px;
}

.stu-name {
  font-weight: 600;
  color: var(--wb-primary);
}

.talk-count {
  font-size: 12.5px;
  color: var(--wb-text-secondary);
}

.empty-tip {
  padding: 28px 0;
  color: var(--wb-text-muted);
}

.profile-header {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 18px;
}

.avatar {
  width: 52px;
  height: 52px;
  border-radius: 14px;
  background: var(--wb-primary);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 17px;
  font-weight: 700;
  flex-shrink: 0;
}

.profile-name {
  font-size: 18px;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 8px;
}

.profile-sub {
  margin-top: 4px;
  font-size: 12.5px;
  color: var(--wb-text-muted);
}

.profile-tags {
  margin-top: 6px;
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.info-desc {
  margin-bottom: 20px;
}

.drawer-section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 14.5px;
  font-weight: 600;
  margin-bottom: 14px;
}

.no-talks {
  text-align: center;
  padding: 26px;
  color: var(--wb-text-muted);
  background: var(--wb-bg-soft);
  border-radius: 10px;
}

.talk-timeline {
  padding-left: 6px;
}

.tl-card {
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
}

.tl-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.tl-content {
  font-size: 13px;
  color: var(--wb-text-primary);
  line-height: 1.6;
  white-space: pre-wrap;
}

.tl-follow {
  margin-top: 6px;
  font-size: 12px;
  color: var(--wb-text-secondary);
}

.tl-next {
  margin-top: 4px;
  font-size: 11.5px;
  color: var(--wb-primary);
}
</style>
