<template>
  <div class="emp-page">
    <RosterSwitch />

    <!-- 顶部关键指标 -->
    <section class="kpi-grid">
      <div class="kpi-card wb-card">
        <div class="kpi-label">毕业班总人数</div>
        <div class="kpi-value">{{ stats.total }} <span>人</span></div>
      </div>
      <div class="kpi-card wb-card">
        <div class="kpi-label">已落实去向</div>
        <div class="kpi-value primary">{{ stats.employed }} <span>人</span></div>
      </div>
      <div class="kpi-card wb-card">
        <div class="kpi-label">总体去向落实率</div>
        <div class="kpi-value success">{{ stats.rate }} <span>%</span></div>
      </div>
      <div class="kpi-card wb-card">
        <div class="kpi-label">待就业跟进</div>
        <div class="kpi-value warn">{{ stats.unemployed }} <span>人</span></div>
        <div v-if="stats.avg_salary > 0" class="kpi-sub">已填平均月薪 ¥{{ stats.avg_salary }}</div>
      </div>
    </section>

    <!-- ECharts 可视化看板（主次分明：主对比图 + 去向结构 + 地区/行业排行） -->
    <section class="charts-grid">
      <div class="chart-card wb-card chart-main">
        <div class="chart-title">各班级落实率对比（%）</div>
        <div ref="classChartRef" class="chart-box"></div>
      </div>
      <div class="chart-card wb-card">
        <div class="chart-title">毕业去向分布</div>
        <div ref="statusChartRef" class="chart-box"></div>
      </div>
      <div class="chart-card wb-card chart-full">
        <div class="chart-title-row">
          <span class="chart-title" style="margin-bottom: 0">
            {{ thirdChartMode === 'city' ? '就业地区分布 Top 10' : '就业行业分布 Top 10' }}
          </span>
          <el-radio-group v-model="thirdChartMode" size="small" @change="renderCharts">
            <el-radio-button value="city">地区</el-radio-button>
            <el-radio-button value="industry">行业</el-radio-button>
          </el-radio-group>
        </div>
        <div ref="cityChartRef" class="chart-box chart-short"></div>
      </div>
    </section>

    <!-- 就业明细表 -->
    <section class="table-panel wb-card">
      <div class="toolbar">
        <div class="filters">
          <el-input
            v-model="searchQ"
            placeholder="搜索姓名 / 学号 / 单位 / 行业 / 地区"
            clearable
            style="width: 300px"
            @input="debouncedLoad"
            @clear="loadList"
          >
            <template #prefix><el-icon><Search /></el-icon></template>
          </el-input>

          <el-select v-model="filterStatus" placeholder="全部去向" clearable style="width: 140px" @change="loadList">
            <el-option v-for="s in statusOptions" :key="s" :label="s" :value="s" />
          </el-select>

          <el-select v-model="filterClass" placeholder="全部班级" clearable style="width: 160px" @change="loadList">
            <el-option v-for="c in classes" :key="c" :label="c" :value="c" />
          </el-select>
        </div>

        <div class="actions">
          <input ref="importInputRef" type="file" accept=".xlsx,.xlsm" style="display: none" @change="handleImport" />
          <el-button @click="openAiAssistant({ autoPickFile: true })">
            <el-icon><MagicStick /></el-icon>
            <span>AI 传就业表</span>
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
                  <el-icon><Document /></el-icon>导出就业报表
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <el-button type="primary" @click="openDialog(null)">
            <el-icon><Plus /></el-icon>
            <span>新增记录</span>
          </el-button>
        </div>
      </div>

      <el-table v-loading="loading" :data="items" style="width: 100%; margin-top: 14px">
        <el-table-column prop="student_no" label="学号" width="108" show-overflow-tooltip />
        <el-table-column prop="name" label="姓名" width="82" />
        <el-table-column prop="class_name" label="班级" width="120" show-overflow-tooltip />
        <el-table-column label="就业去向" width="96">
          <template #default="{ row }">
            <el-tag :type="row.status === '待就业' ? 'warning' : 'success'" size="small" effect="light">
              {{ row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="employer" label="就业单位/院校" min-width="145" show-overflow-tooltip />
        <el-table-column prop="industry" label="行业" width="92" show-overflow-tooltip />
        <el-table-column prop="city" label="地区" width="76" show-overflow-tooltip />
        <el-table-column label="月薪" width="82">
          <template #default="{ row }">
            {{ row.salary > 0 ? `¥${row.salary}` : '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="notes" label="备注" min-width="120" show-overflow-tooltip />
        <el-table-column label="操作" width="112" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openDialog(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="removeItem(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </section>

    <!-- 新增/编辑就业弹窗 -->
    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑就业记录' : '新增就业记录'" width="600px">
      <el-form :model="form" label-width="96px">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="姓名" required>
              <el-input v-model="form.name" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="学号">
              <el-input v-model="form.student_no" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="班级">
              <el-input v-model="form.class_name" placeholder="如 22级汉语言1班" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="专业">
              <el-input v-model="form.major" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="就业去向">
              <el-select v-model="form.status" style="width: 100%">
                <el-option v-for="s in statusOptions" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="行业类别">
              <el-input v-model="form.industry" placeholder="如 教育/互联网/文化传媒" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="单位/院校">
              <el-input v-model="form.employer" placeholder="签约单位或录取院校名称" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="就业地区">
              <el-input v-model="form.city" placeholder="如 南京/上海" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="月薪(元)">
              <el-input-number v-model="form.salary" :min="0" :step="500" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="联系方式">
              <el-input v-model="form.contact" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="备注">
              <el-input v-model="form.notes" type="textarea" :rows="2" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveItem">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { ElMessage, ElMessageBox } from 'element-plus'
import { employmentApi } from '@/api'
import { useTheme } from '@/composables/useTheme'
import { useAiAssistant } from '@/composables/useAiAssistant'
import RosterSwitch from '@/components/RosterSwitch.vue'

const { currentTheme } = useTheme()
const { openAiAssistant } = useAiAssistant()

function onExcelCommand(cmd) {
  if (cmd === 'template') downloadTemplate()
  else if (cmd === 'import') importInputRef.value?.click()
  else if (cmd === 'export') exportExcel()
}
const thirdChartMode = ref('city')

const statusOptions = ['已签约', '升学考研', '出国出境', '考公考编', '自由职业', '自主创业', '待就业']

const loading = ref(false)
const items = ref([])
const classes = ref([])
const stats = ref({
  total: 0, employed: 0, unemployed: 0, rate: 0, avg_salary: 0,
  by_status: [], by_industry: [], by_city: [], by_class: []
})

const searchQ = ref('')
const filterStatus = ref('')
const filterClass = ref('')
const importInputRef = ref(null)

const statusChartRef = ref(null)
const classChartRef = ref(null)
const cityChartRef = ref(null)
let charts = []

const dialogVisible = ref(false)
const editingId = ref(null)
const defaultForm = () => ({
  student_no: '', name: '', class_name: '', major: '', status: '待就业',
  employer: '', industry: '', city: '', salary: 0, contact: '', notes: ''
})
const form = ref(defaultForm())

let timer = null
function debouncedLoad() {
  clearTimeout(timer)
  timer = setTimeout(loadList, 240)
}

async function loadList() {
  loading.value = true
  try {
    const res = await employmentApi.list({
      q: searchQ.value, status: filterStatus.value, class_name: filterClass.value
    })
    items.value = res.items || []
    classes.value = res.classes || []
  } catch (e) {
    ElMessage.error('加载就业列表失败')
  } finally {
    loading.value = false
  }
}

async function loadStats() {
  try {
    stats.value = await employmentApi.stats()
    await nextTick()
    renderCharts()
  } catch (e) {}
}

function getThemePalette() {
  const cs = getComputedStyle(document.documentElement)
  const isDark = document.documentElement.getAttribute('data-theme') === 'apple-dark'
  const primary = cs.getPropertyValue('--wb-primary').trim() || (isDark ? '#F5F5F7' : '#1D1D1F')
  const cardBg = cs.getPropertyValue('--wb-bg-card').trim() || (isDark ? '#1C1C1E' : '#FFFFFF')
  const textSub = cs.getPropertyValue('--wb-text-secondary').trim() || (isDark ? '#AEAEB2' : '#515154')
  const textMuted = cs.getPropertyValue('--wb-text-muted').trim() || (isDark ? '#8E8E93' : '#86868B')
  const line = cs.getPropertyValue('--wb-border').trim() || (isDark ? 'rgba(255,255,255,0.10)' : 'rgba(0,0,0,0.08)')
  const palette = isDark
    ? ['#F5F5F7', '#D1D1D6', '#AEAEB2', '#8E8E93', '#6E6E73', '#48484A', '#3A3A3C']
    : ['#1D1D1F', '#3A3A3C', '#515154', '#717176', '#86868B', '#AEAEB2', '#D2D2D7']
  return { primary, accent: palette[2], cardBg, textSub, textMuted, line, palette }
}

function renderCharts() {
  charts.forEach((c) => c.dispose())
  charts = []

  const { primary, accent, cardBg, textSub, textMuted, line, palette } = getThemePalette()
  const tooltipStyle = {
    backgroundColor: cardBg,
    borderColor: line,
    borderWidth: 1,
    textStyle: { color: primary, fontSize: 12 }
  }

  if (statusChartRef.value) {
    const c1 = echarts.init(statusChartRef.value)
    c1.setOption({
      color: palette,
      tooltip: { ...tooltipStyle, trigger: 'item', formatter: '{b}: {c}人 ({d}%)' },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: textSub } },
      series: [{
        type: 'pie',
        radius: ['44%', '70%'],
        center: ['50%', '43%'],
        itemStyle: { borderRadius: 6, borderColor: cardBg, borderWidth: 2 },
        label: { show: false },
        data: stats.value.by_status.length ? stats.value.by_status : [{ name: '暂无数据', value: 0 }]
      }]
    })
    charts.push(c1)
  }

  if (classChartRef.value) {
    const c2 = echarts.init(classChartRef.value)
    const cls = stats.value.by_class || []
    if (cls.length === 0) {
      c2.setOption({
        graphic: [{
          type: 'text',
          left: 'center',
          top: 'middle',
          style: { text: '暂无班级就业数据', fill: textMuted, fontSize: 13 }
        }]
      })
    } else {
      c2.setOption({
        color: [primary],
        tooltip: { ...tooltipStyle, trigger: 'axis', formatter: '{b}: {c}%' },
        grid: { left: 42, right: 16, top: 20, bottom: 20, containLabel: true },
        xAxis: {
          type: 'category',
          data: cls.map((x) => x.class_name),
          axisLine: { lineStyle: { color: line } },
          axisLabel: { color: textSub, fontSize: 11, interval: 0, rotate: cls.length > 4 ? 20 : 0 }
        },
        yAxis: {
          type: 'value',
          max: 100,
          splitLine: { lineStyle: { color: line } },
          axisLabel: { color: textMuted, formatter: '{value}%' }
        },
        series: [{
          type: 'bar',
          barMaxWidth: 32,
          itemStyle: { borderRadius: [8, 8, 0, 0] },
          data: cls.map((x) => x.rate)
        }]
      })
    }
    charts.push(c2)
  }

  if (cityChartRef.value) {
    const c3 = echarts.init(cityChartRef.value)
    const listData = thirdChartMode.value === 'city' ? (stats.value.by_city || []) : (stats.value.by_industry || [])
    if (listData.length === 0) {
      c3.setOption({
        graphic: [{
          type: 'text',
          left: 'center',
          top: 'middle',
          style: {
            text: thirdChartMode.value === 'city' ? '暂无就业地区分布数据' : '暂无就业行业分布数据',
            fill: textMuted,
            fontSize: 13
          }
        }]
      })
    } else {
      c3.setOption({
        color: [accent],
        tooltip: { ...tooltipStyle, trigger: 'axis' },
        grid: { left: 68, right: 20, top: 16, bottom: 26, containLabel: true },
        xAxis: {
          type: 'value',
          minInterval: 1,
          splitLine: { lineStyle: { color: line } },
          axisLabel: { color: textMuted }
        },
        yAxis: {
          type: 'category',
          data: listData.map((x) => x.name).reverse(),
          axisLine: { lineStyle: { color: line } },
          axisLabel: { color: textSub, fontSize: 11.5 }
        },
        series: [{
          type: 'bar',
          barMaxWidth: 18,
          itemStyle: { borderRadius: [0, 8, 8, 0] },
          data: listData.map((x) => x.value).reverse()
        }]
      })
    }
    charts.push(c3)
  }
}

watch(currentTheme, () => {
  nextTick(renderCharts)
})

function handleResize() {
  charts.forEach((c) => c.resize())
}

async function loadAll() {
  await Promise.all([loadList(), loadStats()])
}

function openDialog(row) {
  if (row) {
    editingId.value = row.id
    form.value = { ...defaultForm(), ...row }
  } else {
    editingId.value = null
    form.value = defaultForm()
  }
  dialogVisible.value = true
}

async function saveItem() {
  if (!form.value.name.trim()) {
    ElMessage.warning('请填写学生姓名')
    return
  }
  try {
    if (editingId.value) {
      await employmentApi.update(editingId.value, form.value)
      ElMessage.success('已更新')
    } else {
      await employmentApi.create(form.value)
      ElMessage.success('新增成功')
    }
    dialogVisible.value = false
    loadAll()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  }
}

async function removeItem(row) {
  try {
    await ElMessageBox.confirm(`确定删除「${row.name}」的就业记录吗？`, '删除确认', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消'
    })
    await employmentApi.remove(row.id)
    ElMessage.success('已删除')
    loadAll()
  } catch (e) {}
}

function downloadTemplate() {
  window.open(employmentApi.templateUrl, '_blank')
}

function exportExcel() {
  window.open(employmentApi.exportUrl, '_blank')
}

async function handleImport(e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  if (!file) return
  loading.value = true
  try {
    const res = await employmentApi.importExcel(file)
    ElMessage.success(`导入完成：新增 ${res.inserted} 条，更新 ${res.updated} 条`)
    loadAll()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '导入失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadAll()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  charts.forEach((c) => c.dispose())
})
</script>

<style scoped>
.emp-page {
  max-width: 1320px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

@media (max-width: 768px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.kpi-card {
  padding: 18px 20px;
}

.kpi-label {
  font-size: 13px;
  color: var(--wb-text-secondary);
}

.kpi-value {
  margin-top: 8px;
  font-size: 30px;
  font-weight: 600;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
  color: var(--wb-text-primary);
}

.kpi-value span {
  font-size: 13px;
  font-weight: 400;
  color: var(--wb-text-secondary);
}

.kpi-value.primary { color: var(--wb-primary); }
.kpi-value.success { color: var(--wb-semantic-ok); }
.kpi-value.warn { color: var(--wb-semantic-warn); }

.kpi-sub {
  margin-top: 6px;
  font-size: 12px;
  color: var(--wb-text-muted);
}

.chart-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.charts-grid {
  display: grid;
  grid-template-columns: 1.65fr 1fr;
  gap: 16px;
}

.chart-full {
  grid-column: 1 / -1;
}

@media (max-width: 1080px) {
  .charts-grid {
    grid-template-columns: 1fr;
  }
}

.chart-card {
  padding: 20px;
}

.chart-title {
  font-size: 15px;
  font-weight: 600;
  margin-bottom: 12px;
}

.chart-box {
  height: 260px;
  width: 100%;
}

.chart-box.chart-short {
  height: 200px;
}

.table-panel {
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
</style>
