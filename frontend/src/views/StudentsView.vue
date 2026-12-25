<template>
  <div class="students-page">
    <RosterSwitch />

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
            placeholder="搜索姓名 / 学号 / 班级 / 宿舍 / 籍贯 / 特长"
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
          <el-button
            v-if="selectedIds.length > 0"
            type="danger"
            plain
            @click="batchDeleteStudents"
          >
            <el-icon><Delete /></el-icon>
            <span>批量删除（{{ selectedIds.length }}）</span>
          </el-button>
          <el-button @click="openAiAssistant({ autoPickFile: true })">
            <el-icon><MagicStick /></el-icon>
            <span>AI 传任意表</span>
          </el-button>
          <el-dropdown trigger="click" @command="onExcelCommand">
            <el-button>
              <el-icon><Document /></el-icon>
              <span>Excel 工具</span>
              <el-icon class="el-icon--right"><ArrowDown /></el-icon>
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="template">
                  <el-icon><Download /></el-icon>下载标准模板
                </el-dropdown-item>
                <el-dropdown-item command="import">
                  <el-icon><Upload /></el-icon>标准模板导入
                </el-dropdown-item>
                <el-dropdown-item command="export" divided>
                  <el-icon><Document /></el-icon>导出当前台账
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <el-button type="primary" @click="openStudentDialog(null)">
            <el-icon><Plus /></el-icon>
            <span>新增学生</span>
          </el-button>
        </div>
      </div>

      <!-- 电脑端表格视图 -->
      <el-table
        v-loading="loading"
        :data="students"
        class="desktop-table"
        style="width: 100%; margin-top: 14px"
        @row-click="openDetailDrawer"
        @selection-change="onSelectionChange"
        row-class-name="clickable-row"
      >
        <el-table-column type="selection" width="40" />
        <el-table-column prop="student_no" label="学号" width="112" show-overflow-tooltip />
        <el-table-column label="姓名" width="88">
          <template #default="{ row }">
            <span class="stu-name">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="gender" label="性别" width="56" />
        <el-table-column prop="class_name" label="班级" min-width="115" show-overflow-tooltip />
        <el-table-column prop="dorm" label="宿舍" width="98" show-overflow-tooltip />
        <el-table-column prop="hometown" label="籍贯" width="88" show-overflow-tooltip />
        <el-table-column prop="parent_phone" label="家长联系方式" width="118" />
        <el-table-column label="关注等级" width="84">
          <template #default="{ row }">
            <el-tag :type="riskTagType(row.risk_level)" size="small" effect="light">
              {{ riskLabel(row.risk_level) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="谈话次数" width="78" align="center">
          <template #default="{ row }">
            <span class="talk-count">{{ row.talk_count || 0 }} 次</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="156" fixed="right">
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
            暂无学生数据。可点击右上角「AI 传任意表」或「Excel 工具」批量导入，也可点「新增学生」单条录入。
          </div>
        </template>
      </el-table>

      <!-- 手机竖屏专属学生卡片列表（带一键拨号） -->
      <div class="mobile-stu-list" v-loading="loading">
        <div v-if="students.length === 0" class="empty-tip">
          暂无学生数据。可在电脑端导入 Excel 或点击上方「新增学生」。
        </div>
        <div
          v-for="row in students"
          :key="row.id"
          class="m-stu-card"
          @click="openDetailDrawer(row)"
        >
          <div class="m-stu-top">
            <div>
              <span class="m-stu-name">{{ row.name }}</span>
              <span class="m-stu-no">{{ row.student_no }}</span>
            </div>
            <el-tag :type="riskTagType(row.risk_level)" size="small" effect="light">
              {{ riskLabel(row.risk_level) }}
            </el-tag>
          </div>
          <div class="m-stu-meta">
            {{ row.class_name || '未分班' }} · {{ row.dorm || '未填宿舍' }} · 谈话 {{ row.talk_count || 0 }} 次
          </div>
          <div class="m-stu-actions" @click.stop>
            <a v-if="row.phone" :href="`tel:${row.phone}`" class="tel-chip">
              <el-icon><Phone /></el-icon>
              <span>拨打学生</span>
            </a>
            <a v-if="row.parent_phone" :href="`tel:${row.parent_phone}`" class="tel-chip">
              <el-icon><Phone /></el-icon>
              <span>拨打家长</span>
            </a>
            <el-button link type="primary" size="small" @click="openDetailDrawer(row)">档案与谈话</el-button>
            <el-button link type="danger" size="small" @click="deleteStudent(row)">删除</el-button>
          </div>
        </div>
      </div>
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
          <div class="profile-meta" style="flex: 1; min-width: 0">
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
          <div class="profile-ops">
            <el-button size="small" @click="openStudentDialog(detailStudent)">编辑</el-button>
            <el-button size="small" type="danger" plain @click="deleteStudent(detailStudent)">删除</el-button>
          </div>
        </div>

        <!-- 一键拨号快捷栏（手机端直接调起系统拨号盘） -->
        <div v-if="detailStudent.phone || detailStudent.parent_phone" class="quick-call-bar">
          <a v-if="detailStudent.phone" :href="`tel:${detailStudent.phone}`" class="call-btn primary">
            <el-icon><Phone /></el-icon>
            <span>拨打学生：{{ detailStudent.phone }}</span>
          </a>
          <a v-if="detailStudent.parent_phone" :href="`tel:${detailStudent.parent_phone}`" class="call-btn">
            <el-icon><Phone /></el-icon>
            <span>拨打家长：{{ detailStudent.parent_phone }}</span>
          </a>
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
                <el-option :label="`关注（每 ${riskDays.watch} 天复谈）`" value="watch" />
                <el-option :label="`重点（每 ${riskDays.key} 天复谈）`" value="key" />
                <el-option :label="`高危（每 ${riskDays.high} 天复谈）`" value="high" />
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
              <el-input v-model="studentForm.special_tags" placeholder="如 心理关注,经济困难" />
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
            <el-option :label="`关注（自动 ${riskDays.watch} 天后提醒）`" value="watch" />
            <el-option :label="`重点（自动 ${riskDays.key} 天后提醒）`" value="key" />
            <el-option :label="`高危（自动 ${riskDays.high} 天后提醒）`" value="high" />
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

    <!-- 一键导入学生信息弹窗（含标准 Excel 模板下载与拖拽导入） -->
    <el-dialog v-model="importDialogVisible" title="一键导入学生信息" width="560px">
      <div class="import-modal">
        <div class="import-step">
          <div class="step-head">
            <span class="step-idx tabular-nums">01</span>
            <span class="step-title">下载标准 Excel 模板</span>
          </div>
          <p class="step-desc">
            模板内置「学号、姓名、性别、班级、宿舍、本人电话、家长联系方式、关注等级」等 17 列及填写说明页；学号与手机号已预设文本格式，不会变成科学计数法。
          </p>
          <el-button @click="downloadTemplate">
            <el-icon><Download /></el-icon>
            <span>下载「学生信息导入模板.xlsx」</span>
          </el-button>
        </div>

        <div class="import-step">
          <div class="step-head">
            <span class="step-idx tabular-nums">02</span>
            <span class="step-title">上传填好的表格一键导入</span>
          </div>
          <p class="step-desc">
            支持 <code>.xlsx</code>、<code>.xlsm</code> 与 <code>.csv</code> 格式。仅「学号」和「姓名」为必填，重复学号将自动更新现有档案。
          </p>
          <input
            ref="importInputRef"
            type="file"
            accept=".xlsx,.xlsm,.csv"
            style="display: none"
            @change="handleImportFile"
          />
          <div
            class="drop-zone"
            :class="{ active: importDragging }"
            @click="importInputRef?.click()"
            @dragover.prevent="importDragging = true"
            @dragleave.prevent="importDragging = false"
            @drop.prevent="handleImportDrop"
          >
            <el-icon :size="26" class="drop-icon"><UploadFilled /></el-icon>
            <div class="drop-main">{{ importing ? '正在解析并导入学生数据...' : '点击选择 Excel / CSV 文件，或直接拖拽到此处' }}</div>
            <div class="drop-sub">支持电脑端 Excel、WPS 表格与学校学工系统导出的标准名单</div>
          </div>

          <div v-if="lastImportResult" class="import-result tabular-nums">
            导入完成：新增 <strong>{{ lastImportResult.inserted }}</strong> 人，更新 <strong>{{ lastImportResult.updated }}</strong> 人<template v-if="lastImportResult.skipped > 0">，跳过空行 {{ lastImportResult.skipped }} 行</template>
          </div>
        </div>
      </div>
      <template #footer>
        <el-button @click="importDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { studentsApi, talksApi, settingsApi } from '@/api'
import { getLocalDateStr } from '@/utils/date'
import { useAiAssistant } from '@/composables/useAiAssistant'
import RosterSwitch from '@/components/RosterSwitch.vue'

const { openAiAssistant } = useAiAssistant()

function onExcelCommand(cmd) {
  if (cmd === 'template') downloadTemplate()
  else if (cmd === 'import') openImportDialog()
  else if (cmd === 'export') exportExcel()
}

const loading = ref(false)
const students = ref([])
const classes = ref([])
const summary = ref({ total: 0, normal: 0, watch: 0, key: 0, high: 0 })
const riskDays = ref({ high: 7, key: 14, watch: 30 })

const searchQ = ref('')
const filterClass = ref('')
const filterRisk = ref('')
const importInputRef = ref(null)
const selectedIds = ref([])
const importDialogVisible = ref(false)
const importDragging = ref(false)
const importing = ref(false)
const lastImportResult = ref(null)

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
    if (drawerVisible.value && editingId.value && detailStudent.value?.id === editingId.value) {
      openDetailDrawer(detailStudent.value)
    }
    loadStudents()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  }
}

function onSelectionChange(rows) {
  selectedIds.value = (rows || []).map((r) => r.id)
}

function openImportDialog() {
  lastImportResult.value = null
  importDialogVisible.value = true
}

async function batchDeleteStudents() {
  if (!selectedIds.value.length) return
  try {
    await ElMessageBox.confirm(
      `确定删除已勾选的 ${selectedIds.value.length} 名学生吗？关联的谈心谈话记录也会一并删除，并在下次手机同步时保持同步删除。`,
      '批量删除确认',
      { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
    )
    const res = await studentsApi.batchRemove(selectedIds.value)
    selectedIds.value = []
    drawerVisible.value = false
    ElMessage.success(`已删除 ${res.deleted} 名学生`)
    loadStudents()
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') {
      ElMessage.error(e?.response?.data?.detail || '批量删除失败')
    }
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
    if (detailStudent.value?.id === row.id) {
      drawerVisible.value = false
      detailStudent.value = null
    }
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

async function runImportFile(file) {
  if (!file) return
  importing.value = true
  loading.value = true
  try {
    const res = await studentsApi.importExcel(file)
    lastImportResult.value = res
    ElMessage.success(`导入完成：新增 ${res.inserted} 人，更新 ${res.updated} 人`)
    await loadStudents()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '导入失败')
  } finally {
    importing.value = false
    loading.value = false
  }
}

function handleImportFile(e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  runImportFile(file)
}

function handleImportDrop(e) {
  importDragging.value = false
  const file = e.dataTransfer?.files?.[0]
  runImportFile(file)
}

function riskLabel(level) {
  return { high: '高危', key: '重点', watch: '关注', normal: '正常' }[level] || '正常'
}

function riskTagType(level) {
  return { high: 'danger', key: 'warning', watch: 'info', normal: 'success' }[level] || 'info'
}

async function loadRiskDays() {
  try {
    const cfg = await settingsApi.get()
    if (cfg) {
      riskDays.value = {
        high: Number(cfg.risk_days_high || 7),
        key: Number(cfg.risk_days_key || 14),
        watch: Number(cfg.risk_days_watch || 30)
      }
    }
  } catch (e) {}
}

onMounted(() => {
  loadStudents()
  loadRiskDays()
})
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

.sum-card.risk-high .sum-num { color: var(--wb-risk-high); }
.sum-card.risk-key .sum-num { color: var(--wb-risk-key); }
.sum-card.risk-watch .sum-num { color: var(--wb-risk-watch); }
.sum-card.risk-normal .sum-num { color: var(--wb-text-muted); }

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
  width: 330px;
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
  padding: 20px 12px;
  line-height: 1.7;
  color: var(--wb-text-muted);
}

.profile-header {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 18px;
}

.profile-ops {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.import-modal {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.import-step {
  padding: 16px;
  border-radius: 10px;
  border: 1px solid var(--wb-border);
  background: var(--wb-bg-card);
}

.step-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.step-idx {
  font-family: var(--wb-font-mono);
  font-size: 11px;
  font-weight: 500;
  padding: 2px 6px;
  border-radius: 5px;
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
}

.step-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--wb-text-primary);
}

.step-desc {
  margin: 0 0 12px;
  font-size: 13px;
  line-height: 1.6;
  color: var(--wb-text-secondary);
}

.drop-zone {
  padding: 24px 16px;
  border-radius: 10px;
  border: 1.5px dashed var(--wb-border-strong);
  background: var(--wb-bg-soft);
  text-align: center;
  cursor: pointer;
  transition: border-color var(--wb-dur-fast) var(--wb-ease),
              background-color var(--wb-dur-fast) var(--wb-ease);
}

.drop-zone:hover,
.drop-zone.active {
  border-color: var(--wb-primary);
  background: var(--wb-primary-soft);
}

.drop-icon {
  color: var(--wb-primary);
}

.drop-main {
  margin-top: 8px;
  font-size: 13.5px;
  font-weight: 500;
  color: var(--wb-text-primary);
}

.drop-sub {
  margin-top: 4px;
  font-size: 12px;
  color: var(--wb-text-muted);
}

.import-result {
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: 8px;
  background: var(--wb-semantic-ok-bg);
  color: var(--wb-semantic-ok);
  font-size: 13px;
}

.avatar {
  width: 52px;
  height: 52px;
  border-radius: 14px;
  background: var(--wb-primary);
  color: var(--wb-on-primary);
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

.quick-call-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}

.call-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 8px;
  border: 1px solid var(--wb-border-strong);
  background: var(--wb-bg-soft);
  color: var(--wb-text-primary);
  text-decoration: none;
  font-size: 13px;
  font-weight: 500;
}

.call-btn.primary {
  background: var(--wb-primary);
  border-color: var(--wb-primary);
  color: var(--wb-on-primary);
}

.mobile-stu-list {
  display: none;
}

@media (max-width: 768px) {
  .summary-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .search-input {
    width: 100%;
  }

  .desktop-table {
    display: none;
  }

  .mobile-stu-list {
    display: flex;
    flex-direction: column;
    gap: 10px;
    margin-top: 12px;
  }

  .m-stu-card {
    padding: 14px;
    border-radius: 10px;
    border: 1px solid var(--wb-border);
    background: var(--wb-bg-soft);
  }

  .m-stu-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .m-stu-name {
    font-size: 15px;
    font-weight: 600;
    color: var(--wb-text-primary);
  }

  .m-stu-no {
    margin-left: 8px;
    font-size: 12px;
    color: var(--wb-text-muted);
  }

  .m-stu-meta {
    margin-top: 6px;
    font-size: 12.5px;
    color: var(--wb-text-secondary);
  }

  .m-stu-actions {
    margin-top: 10px;
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }

  .tel-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px 10px;
    border-radius: 6px;
    background: var(--wb-primary-soft);
    color: var(--wb-primary);
    font-size: 12px;
    font-weight: 500;
    text-decoration: none;
  }
}
</style>
