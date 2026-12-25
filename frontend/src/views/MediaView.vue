<template>
  <div class="media-page">
    <!-- 顶部指标卡片 -->
    <section class="kpi-strip">
      <div class="kpi wb-card">
        <div class="k-label">内容总数 / 已发布</div>
        <div class="k-val">{{ stats.totals.count }} / <span>{{ stats.totals.published }}</span></div>
      </div>
      <div class="kpi wb-card">
        <div class="k-label">累计阅读 / 曝光</div>
        <div class="k-val primary">{{ stats.totals.views }}</div>
      </div>
      <div class="kpi wb-card">
        <div class="k-label">累计点赞 / 收藏</div>
        <div class="k-val">{{ stats.totals.likes }} / {{ stats.totals.collects }}</div>
      </div>
      <div class="kpi wb-card">
        <div class="k-label">累计净涨粉</div>
        <div class="k-val success">+{{ stats.totals.fans_gained }}</div>
      </div>
    </section>

    <!-- 主工作区：内容列表 + 数据复盘切换 -->
    <section class="main-card wb-card">
      <div class="toolbar">
        <div class="filters">
          <el-radio-group v-model="viewMode" @change="onViewChange">
            <el-radio-button value="list">选题与草稿</el-radio-button>
            <el-radio-button value="analytics">数据复盘</el-radio-button>
          </el-radio-group>

          <template v-if="viewMode === 'list'">
            <el-select v-model="filterPlatform" placeholder="全部平台" clearable style="width: 130px" @change="loadList">
              <el-option label="小红书" value="xiaohongshu" />
              <el-option label="微信公众号" value="wechat" />
            </el-select>
            <el-select v-model="filterStatus" placeholder="全部状态" clearable style="width: 125px" @change="loadList">
              <el-option label="选题灵感" value="idea" />
              <el-option label="草稿编写" value="draft" />
              <el-option label="排期待发" value="scheduled" />
              <el-option label="已发布" value="published" />
            </el-select>
            <el-input v-model="searchQ" placeholder="搜索标题/标签" clearable style="width: 190px" @input="debouncedLoad" />
          </template>
        </div>

        <div class="actions">
          <el-button @click="aiDrawerVisible = true">
            <el-icon><EditPen /></el-icon>
            <span>AI 文案助手</span>
          </el-button>
          <el-button type="primary" @click="openEditor(null)">
            <el-icon><Plus /></el-icon>
            <span>新建选题 / 草稿</span>
          </el-button>
        </div>
      </div>

      <!-- 列表视图 -->
      <el-table v-if="viewMode === 'list'" v-loading="loading" :data="items" style="width: 100%; margin-top: 14px">
        <el-table-column label="平台" width="105">
          <template #default="{ row }">
            <el-tag :type="row.platform === 'xiaohongshu' ? 'danger' : 'success'" size="small" effect="light">
              {{ row.platform === 'xiaohongshu' ? '小红书' : '公众号' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip />
        <el-table-column prop="topic_tag" label="选题栏目" width="120" />
        <el-table-column label="状态" width="95">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" size="small" effect="plain">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="publish_date" label="计划/发布日" width="115" />
        <el-table-column label="数据复盘（阅/赞/藏/粉）" width="185">
          <template #default="{ row }">
            <span class="metrics-text">
              {{ row.views }} / {{ row.likes }} / {{ row.collects }} / +{{ row.fans_gained }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="125" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openEditor(row)">编辑</el-button>
            <el-button link type="danger" size="small" @click="removeItem(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 数据复盘视图 -->
      <div v-else class="analytics-wrap">
        <div ref="trendChartRef" class="trend-chart"></div>
      </div>
    </section>

    <!-- 内容编辑弹窗 -->
    <el-dialog v-model="editorVisible" :title="editingId ? '编辑自媒体内容' : '新建选题 / 草稿'" width="720px">
      <el-form :model="form" label-width="92px">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="发布平台">
              <el-select v-model="form.platform" style="width: 100%">
                <el-option label="小红书" value="xiaohongshu" />
                <el-option label="微信公众号" value="wechat" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="当前状态">
              <el-select v-model="form.status" style="width: 100%">
                <el-option label="选题灵感" value="idea" />
                <el-option label="草稿编写" value="draft" />
                <el-option label="排期待发" value="scheduled" />
                <el-option label="已发布" value="published" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="内容标题" required>
              <el-input v-model="form.title" placeholder="输入笔记或文章标题" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="选题方向">
              <el-input v-model="form.topic_tag" placeholder="如 辅导员日常 / 职场成长 / 教育方法论" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="排期日期">
              <el-date-picker v-model="form.publish_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="正文草稿">
              <el-input v-model="form.content_md" type="textarea" :rows="7" placeholder="支持 Markdown 格式编写草稿（请注意保护学生隐私，严禁出现真实学生信息）" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="阅读量" label-width="64px">
              <el-input-number v-model="form.views" :min="0" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="点赞" label-width="52px">
              <el-input-number v-model="form.likes" :min="0" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="收藏" label-width="52px">
              <el-input-number v-model="form.collects" :min="0" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="6">
            <el-form-item label="涨粉" label-width="52px">
              <el-input-number v-model="form.fans_gained" :min="0" controls-position="right" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="复盘笔记">
              <el-input v-model="form.notes" placeholder="爆款原因、封面点击率或后续改进点" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="editorVisible = false">取消</el-button>
        <el-button type="primary" @click="saveItem">保存</el-button>
      </template>
    </el-dialog>

    <!-- AI 创作助手抽屉 -->
    <el-drawer v-model="aiDrawerVisible" title="AI 自媒体文案助手" size="520px">
      <div class="ai-box">
        <el-alert
          type="info"
          :closable="false"
          title="仅基于你输入的公开主题生成灵感与草稿，请勿输入任何真实学生姓名或敏感隐私。"
        />
        <el-form :model="aiForm" label-position="top" style="margin-top: 14px">
          <el-form-item label="目标平台">
            <el-radio-group v-model="aiForm.platform">
              <el-radio-button value="xiaohongshu">小红书图文</el-radio-button>
              <el-radio-button value="wechat">微信公众号</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="辅助任务">
            <el-radio-group v-model="aiForm.task">
              <el-radio-button value="ideas">选题策划</el-radio-button>
              <el-radio-button value="titles">爆款标题</el-radio-button>
              <el-radio-button value="draft">生成初稿</el-radio-button>
              <el-radio-button value="polish">润色改写</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="主题或待润色内容">
            <el-input
              v-model="aiForm.topic"
              type="textarea"
              :rows="4"
              placeholder="例如：高校辅导员期末高效整理材料的时间管理法"
            />
          </el-form-item>
          <el-button type="primary" :loading="aiLoading" style="width: 100%" @click="runAiAssist">
            开始生成
          </el-button>
        </el-form>

        <div v-if="aiResult" class="ai-result-wrap">
          <div class="ai-res-head">
            <strong>生成结果</strong>
            <el-button link type="primary" size="small" @click="useAsNewDraft">转为新草稿</el-button>
          </div>
          <pre class="ai-result">{{ aiResult }}</pre>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { ElMessage, ElMessageBox } from 'element-plus'
import { mediaApi } from '@/api'
import { useTheme } from '@/composables/useTheme'

const { currentTheme } = useTheme()

const loading = ref(false)
const viewMode = ref('list')
const items = ref([])
const stats = ref({
  totals: { count: 0, published: 0, views: 0, likes: 0, collects: 0, fans_gained: 0 },
  trend: []
})

const filterPlatform = ref('')
const filterStatus = ref('')
const searchQ = ref('')

const editorVisible = ref(false)
const editingId = ref(null)
const defaultForm = () => ({
  platform: 'xiaohongshu', title: '', topic_tag: '', status: 'idea',
  publish_date: '', content_md: '', views: 0, likes: 0, collects: 0,
  comments: 0, fans_gained: 0, notes: ''
})
const form = ref(defaultForm())

const aiDrawerVisible = ref(false)
const aiLoading = ref(false)
const aiForm = ref({ platform: 'xiaohongshu', task: 'titles', topic: '' })
const aiResult = ref('')

const trendChartRef = ref(null)
let chartInst = null
let chartResizeObserver = null

function handleChartResize() {
  if (chartInst) chartInst.resize()
}

let timer = null
function debouncedLoad() {
  clearTimeout(timer)
  timer = setTimeout(loadList, 240)
}

async function loadList() {
  loading.value = true
  try {
    const res = await mediaApi.list({
      platform: filterPlatform.value, status: filterStatus.value, q: searchQ.value
    })
    items.value = res.items || []
  } catch (e) {
    ElMessage.error('加载失败')
  } finally {
    loading.value = false
  }
}

async function loadStats() {
  try {
    stats.value = await mediaApi.stats()
    if (viewMode.value === 'analytics') {
      await nextTick()
      renderChart()
    }
  } catch (e) {}
}

async function onViewChange() {
  if (viewMode.value === 'analytics') {
    await nextTick()
    renderChart()
  }
}

function renderChart() {
  if (!trendChartRef.value) return
  if (chartInst) chartInst.dispose()
  chartInst = echarts.init(trendChartRef.value)
  const tr = stats.value.trend || []
  const cs = getComputedStyle(document.documentElement)
  const isDark = document.documentElement.getAttribute('data-theme') === 'apple-dark'
  const primary = cs.getPropertyValue('--wb-primary').trim() || (isDark ? '#F5F5F7' : '#1D1D1F')
  const cardBg = cs.getPropertyValue('--wb-bg-card').trim() || (isDark ? '#1C1C1E' : '#FFFFFF')
  const textSub = cs.getPropertyValue('--wb-text-secondary').trim() || (isDark ? '#AEAEB2' : '#515154')
  const textMuted = cs.getPropertyValue('--wb-text-muted').trim() || (isDark ? '#8E8E93' : '#86868B')
  const line = cs.getPropertyValue('--wb-border').trim() || (isDark ? 'rgba(255,255,255,0.10)' : 'rgba(0,0,0,0.08)')
  const palette = isDark
    ? ['#F5F5F7', '#AEAEB2', '#6E6E73']
    : ['#1D1D1F', '#717176', '#AEAEB2']
  if (tr.length === 0) {
    chartInst.setOption({
      graphic: [{
        type: 'text',
        left: 'center',
        top: 'middle',
        style: {
          text: '暂无已发布内容的数据复盘，发布并录入数据后将自动生成趋势图',
          fill: textMuted,
          fontSize: 13
        }
      }]
    })
  } else {
    chartInst.setOption({
      color: palette,
      tooltip: {
        trigger: 'axis',
        backgroundColor: cardBg,
        borderColor: line,
        borderWidth: 1,
        textStyle: { color: primary, fontSize: 12 }
      },
      legend: { top: 4, textStyle: { color: textSub } },
      grid: { left: 20, right: 20, top: 48, bottom: 18, containLabel: true },
      xAxis: {
        type: 'category',
        data: tr.map((x) => x.label),
        axisLine: { lineStyle: { color: line } },
        axisLabel: {
          color: textSub,
          rotate: tr.length > 3 ? 20 : 0,
          fontSize: 11.5,
          interval: 0,
          formatter: (val) => (val && val.length > 15 ? `${val.slice(0, 15)}…` : val)
        }
      },
      yAxis: [
        { type: 'value', name: '阅读/曝光', minInterval: 1, nameTextStyle: { color: textMuted }, splitLine: { lineStyle: { color: line } }, axisLabel: { color: textMuted } },
        { type: 'value', name: '点赞/收藏', minInterval: 1, nameTextStyle: { color: textMuted }, splitLine: { show: false }, axisLabel: { color: textMuted } }
      ],
      series: [
        {
          name: '阅读/曝光',
          type: 'bar',
          yAxisIndex: 0,
          barMaxWidth: 38,
          itemStyle: { borderRadius: [6, 6, 0, 0] },
          data: tr.map((x) => x.views)
        },
        {
          name: '点赞',
          type: 'line',
          yAxisIndex: 1,
          smooth: true,
          symbolSize: 7,
          data: tr.map((x) => x.likes)
        },
        {
          name: '收藏',
          type: 'line',
          yAxisIndex: 1,
          smooth: true,
          symbolSize: 7,
          data: tr.map((x) => x.collects)
        }
      ]
    })
  }

  if (typeof ResizeObserver !== 'undefined') {
    if (chartResizeObserver) chartResizeObserver.disconnect()
    chartResizeObserver = new ResizeObserver(() => handleChartResize())
    chartResizeObserver.observe(trendChartRef.value)
  }
}

function openEditor(row) {
  if (row) {
    editingId.value = row.id
    form.value = { ...defaultForm(), ...row }
  } else {
    editingId.value = null
    form.value = defaultForm()
  }
  editorVisible.value = true
}

async function saveItem() {
  if (!form.value.title.trim()) {
    ElMessage.warning('请填写标题')
    return
  }
  try {
    if (editingId.value) {
      await mediaApi.update(editingId.value, form.value)
      ElMessage.success('已保存')
    } else {
      await mediaApi.create(form.value)
      ElMessage.success('已创建')
    }
    editorVisible.value = false
    await Promise.all([loadList(), loadStats()])
  } catch (e) {
    ElMessage.error('保存失败')
  }
}

async function removeItem(row) {
  try {
    await ElMessageBox.confirm(`确定删除「${row.title}」吗？`, '删除确认', {
      type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消'
    })
    await mediaApi.remove(row.id)
    ElMessage.success('已删除')
    await Promise.all([loadList(), loadStats()])
  } catch (e) {}
}

async function runAiAssist() {
  if (!aiForm.value.topic.trim()) {
    ElMessage.warning('请输入主题或内容')
    return
  }
  aiLoading.value = true
  try {
    const res = await mediaApi.aiAssist({
      platform: aiForm.value.platform,
      task: aiForm.value.task,
      topic: aiForm.value.topic,
      content: aiForm.value.topic
    })
    aiResult.value = res.result
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '调用 AI 失败，请检查系统设置中的 API Key')
  } finally {
    aiLoading.value = false
  }
}

function useAsNewDraft() {
  editingId.value = null
  form.value = {
    ...defaultForm(),
    platform: aiForm.value.platform,
    title: aiForm.value.topic.slice(0, 30),
    status: 'draft',
    content_md: aiResult.value
  }
  aiDrawerVisible.value = false
  editorVisible.value = true
}

function statusLabel(s) {
  return { idea: '选题灵感', draft: '草稿中', scheduled: '排期待发', published: '已发布' }[s] || s
}

function statusType(s) {
  return { idea: 'info', draft: 'warning', scheduled: 'primary', published: 'success' }[s] || 'info'
}

watch(currentTheme, () => {
  if (viewMode.value === 'analytics') {
    nextTick(renderChart)
  }
})

onMounted(() => {
  loadList()
  loadStats()
  window.addEventListener('resize', handleChartResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleChartResize)
  if (chartResizeObserver) chartResizeObserver.disconnect()
  if (chartInst) chartInst.dispose()
})
</script>

<style scoped>
.media-page {
  max-width: 1320px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.kpi-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

@media (max-width: 768px) {
  .kpi-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.kpi {
  padding: 16px 20px;
}

.k-label {
  font-size: 12.5px;
  color: var(--wb-text-secondary);
}

.k-val {
  margin-top: 8px;
  font-size: 28px;
  font-weight: 600;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.k-val span {
  color: var(--wb-primary);
}

.k-val.primary { color: var(--wb-primary); }
.k-val.success { color: var(--wb-semantic-ok); }

.main-card {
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
  gap: 10px;
  flex-wrap: wrap;
}

.metrics-text {
  font-size: 12.5px;
  color: var(--wb-text-secondary);
}

.analytics-wrap {
  margin-top: 18px;
}

.trend-chart {
  height: 360px;
  width: 100%;
}

.ai-result-wrap {
  margin-top: 18px;
  padding: 14px;
  border-radius: 10px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
}

.ai-res-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.ai-result {
  margin: 0;
  white-space: pre-wrap;
  font-family: inherit;
  font-size: 13px;
  line-height: 1.7;
  color: var(--wb-text-primary);
}
</style>
