<template>
  <div class="settings-page">
    <!-- 1. 界面风格与基础设置 -->
    <section class="card-block wb-card">
      <div class="block-title">界面风格与提醒规则</div>
      <div class="theme-cards">
        <div
          v-for="t in themes"
          :key="t.id"
          class="theme-card"
          :class="{ active: currentTheme === t.id }"
          @click="setTheme(t.id)"
        >
          <div class="swatches">
            <span v-for="(c, i) in t.swatches" :key="i" class="sw" :style="{ background: c }"></span>
          </div>
          <div>
            <div class="t-name">{{ t.name }}</div>
            <div class="t-desc">{{ t.desc }}</div>
          </div>
        </div>
      </div>

      <el-form :model="form" label-width="140px" style="margin-top: 20px; max-width: 680px">
        <el-form-item label="我的称呼">
          <el-input v-model="form.teacher_name" placeholder="例如：韩老师" style="width: 220px" />
          <span class="unit">将显示在首页问候语与左侧工作台标题中</span>
        </el-form-item>
        <el-form-item label="高危学生复谈周期">
          <el-input-number v-model="form.risk_days_high" :min="1" :max="60" /> <span class="unit">天 / 次</span>
        </el-form-item>
        <el-form-item label="重点学生复谈周期">
          <el-input-number v-model="form.risk_days_key" :min="1" :max="90" /> <span class="unit">天 / 次</span>
        </el-form-item>
        <el-form-item label="关注学生复谈周期">
          <el-input-number v-model="form.risk_days_watch" :min="1" :max="180" /> <span class="unit">天 / 次</span>
        </el-form-item>
        <el-form-item label="每日热点/题库推送">
          <el-time-select
            v-model="form.daily_push_time"
            start="06:00"
            step="00:30"
            end="22:00"
            style="width: 160px"
          />
          <span class="unit">电脑未开机时，下次启动会自动补推当日内容</span>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="saveGeneral">保存基础设置</el-button>
        </el-form-item>
      </el-form>
    </section>

    <!-- 2. 国内大模型 API 配置 -->
    <section class="card-block wb-card">
      <div class="block-title">
        <span>国内大模型 AI 配置（用于每日热点梳理、素能大赛出题与自媒体文案辅助）</span>
      </div>
      <div class="privacy-note">
        <el-icon><Lock /></el-icon>
        <span>隐私承诺：学生个人信息与谈心谈话记录绝对不会发送给任何大模型接口；仅公开新闻、出题与公开自媒体主题会调用 AI。</span>
      </div>

      <el-form :model="aiForm" label-width="140px" style="margin-top: 16px; max-width: 680px">
        <el-form-item label="服务商快捷预设">
          <el-radio-group v-model="aiForm.ai_provider" @change="applyPreset">
            <el-radio-button value="deepseek">DeepSeek（推荐）</el-radio-button>
            <el-radio-button value="qwen">通义千问</el-radio-button>
            <el-radio-button value="kimi">Kimi</el-radio-button>
            <el-radio-button value="zhipu">智谱 GLM</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="API Base URL">
          <el-input v-model="aiForm.ai_base_url" placeholder="https://api.deepseek.com/v1" />
        </el-form-item>
        <el-form-item label="模型名称">
          <el-input v-model="aiForm.ai_model" placeholder="deepseek-chat" />
        </el-form-item>
        <el-form-item label="API Key">
          <el-input
            v-model="aiForm.ai_api_key"
            type="password"
            show-password
            :placeholder="keyMasked ? `已配置：${keyMasked}（留空则保持不变）` : '请输入 API Key，例如 sk-...'"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="saveAiConfig">保存 AI 配置</el-button>
          <el-button :loading="testingAi" @click="testAi">测试连接</el-button>
        </el-form-item>
      </el-form>
    </section>

    <!-- 3. 本地数据一键备份与恢复 -->
    <section class="card-block wb-card">
      <div class="block-head">
        <div class="block-title">本地数据备份与恢复</div>
        <div class="backup-actions">
          <input ref="restoreInputRef" type="file" accept=".zip" style="display: none" @change="handleRestore" />
          <el-button :loading="backingUp" type="primary" @click="createBackup(false)">
            <el-icon><Download /></el-icon>
            <span>一键备份数据库</span>
          </el-button>
          <el-button :loading="backingUp" @click="createBackup(true)">
            <span>全量备份（含归档资料）</span>
          </el-button>
          <el-button type="warning" plain @click="restoreInputRef?.click()">
            <el-icon><Upload /></el-icon>
            <span>从备份包恢复</span>
          </el-button>
        </div>
      </div>
      <div class="backup-dir-tip">备份目录：<code>{{ backupDir }}</code>（换电脑时直接拷走此备份包即可恢复全部数据）</div>

      <el-table :data="backups" style="width: 100%; margin-top: 12px" size="small">
        <el-table-column prop="name" label="备份文件名" min-width="240" />
        <el-table-column label="大小" width="110">
          <template #default="{ row }">{{ formatSize(row.size) }}</template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180" />
        <el-table-column label="操作" width="140">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="downloadBackup(row.name)">下载</el-button>
            <el-button link type="danger" size="small" @click="deleteBackup(row.name)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </section>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { settingsApi, backupApi } from '@/api'
import { useTheme } from '@/composables/useTheme'

const { currentTheme, themes, setTheme, setTeacherNameLocal } = useTheme()

const presets = ref({})
const keyMasked = ref('')
const testingAi = ref(false)
const backingUp = ref(false)
const backups = ref([])
const backupDir = ref('')
const restoreInputRef = ref(null)

const form = ref({
  teacher_name: '韩老师',
  risk_days_high: 7,
  risk_days_key: 14,
  risk_days_watch: 30,
  daily_push_time: '08:00'
})

const aiForm = ref({
  ai_provider: 'deepseek',
  ai_base_url: 'https://api.deepseek.com/v1',
  ai_model: 'deepseek-chat',
  ai_api_key: ''
})

async function loadSettings() {
  try {
    const res = await settingsApi.getWithPresets()
    const d = res.data || {}
    presets.value = res.presets || {}
    form.value = {
      teacher_name: d.teacher_name || '韩老师',
      risk_days_high: Number(d.risk_days_high || 7),
      risk_days_key: Number(d.risk_days_key || 14),
      risk_days_watch: Number(d.risk_days_watch || 30),
      daily_push_time: d.daily_push_time || '08:00'
    }
    aiForm.value = {
      ai_provider: d.ai_provider || 'deepseek',
      ai_base_url: d.ai_base_url || 'https://api.deepseek.com/v1',
      ai_model: d.ai_model || 'deepseek-chat',
      ai_api_key: ''
    }
    keyMasked.value = d.ai_api_key_masked || ''
  } catch (e) {
    ElMessage.error('读取设置失败')
  }
}

function applyPreset(provider) {
  const p = presets.value[provider]
  if (p) {
    aiForm.value.ai_base_url = p.base_url
    aiForm.value.ai_model = p.model
  }
}

async function saveGeneral() {
  const name = (form.value.teacher_name || '').trim() || '韩老师'
  try {
    await settingsApi.update({
      teacher_name: name,
      risk_days_high: String(form.value.risk_days_high),
      risk_days_key: String(form.value.risk_days_key),
      risk_days_watch: String(form.value.risk_days_watch),
      daily_push_time: form.value.daily_push_time
    })
    setTeacherNameLocal(name)
    ElMessage.success('基础设置已保存')
  } catch (e) {
    ElMessage.error('保存失败')
  }
}

async function saveAiConfig() {
  try {
    await settingsApi.update({
      ai_provider: aiForm.value.ai_provider,
      ai_base_url: aiForm.value.ai_base_url.trim(),
      ai_model: aiForm.value.ai_model.trim(),
      ai_api_key: aiForm.value.ai_api_key.trim() ? aiForm.value.ai_api_key.trim() : '__KEEP__'
    })
    ElMessage.success('AI 配置已保存')
    await loadSettings()
  } catch (e) {
    ElMessage.error('保存失败')
  }
}

async function testAi() {
  testingAi.value = true
  try {
    const payload = aiForm.value.ai_api_key.trim()
      ? {
          base_url: aiForm.value.ai_base_url.trim(),
          model: aiForm.value.ai_model.trim(),
          api_key: aiForm.value.ai_api_key.trim()
        }
      : {}
    const res = await settingsApi.testAi(payload)
    ElMessage.success(`连接成功！模型回复：${res.reply}`)
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '测试失败，请检查 Key 与网络')
  } finally {
    testingAi.value = false
  }
}

async function loadBackups() {
  try {
    const res = await backupApi.list()
    backups.value = res.items || []
    backupDir.value = res.backup_dir || ''
  } catch (e) {}
}

async function createBackup(includeArchive) {
  backingUp.value = true
  try {
    const res = await backupApi.create(includeArchive)
    ElMessage.success(`备份成功：${res.name}`)
    loadBackups()
  } catch (e) {
    ElMessage.error('备份失败')
  } finally {
    backingUp.value = false
  }
}

function downloadBackup(name) {
  window.open(backupApi.downloadUrl(name), '_blank')
}

async function deleteBackup(name) {
  try {
    await ElMessageBox.confirm(`确定删除备份文件「${name}」吗？`, '删除确认', {
      type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消'
    })
    await backupApi.remove(name)
    ElMessage.success('已删除')
    loadBackups()
  } catch (e) {}
}

async function handleRestore(e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  if (!file) return
  try {
    await ElMessageBox.confirm(
      '恢复备份将覆盖当前工作台数据库（系统会自动先保存一份当前快照）。确认继续吗？',
      '恢复确认',
      { type: 'warning', confirmButtonText: '确认恢复', cancelButtonText: '取消' }
    )
    await backupApi.restore(file)
    ElMessage.success('数据已恢复，即将刷新页面')
    setTimeout(() => window.location.reload(), 1200)
  } catch (err) {
    if (err !== 'cancel' && err !== 'close') {
      ElMessage.error(err?.response?.data?.detail || '恢复失败')
    }
  }
}

function formatSize(bytes) {
  if (!bytes) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`
}

onMounted(() => {
  loadSettings()
  loadBackups()
})
</script>

<style scoped>
.settings-page {
  max-width: 1080px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.card-block {
  padding: 22px 24px;
}

.block-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}

.block-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--wb-text-primary);
  margin-bottom: 14px;
}

.block-head .block-title {
  margin-bottom: 0;
}

.theme-cards {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.theme-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 13px 14px;
  border-radius: 10px;
  border: 1.5px solid var(--wb-border);
  background: var(--wb-bg-soft);
  cursor: pointer;
}

.theme-card.active {
  border-color: var(--wb-primary);
  background: var(--wb-primary-soft);
}

.swatches {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 3px;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
}

.sw {
  border-radius: 4px;
  border: 1px solid rgba(0, 0, 0, 0.08);
}

.t-name {
  font-size: 14px;
  font-weight: 600;
}

.t-desc {
  font-size: 11.5px;
  color: var(--wb-text-muted);
  margin-top: 2px;
}

.unit {
  margin-left: 10px;
  font-size: 12.5px;
  color: var(--wb-text-muted);
}

.privacy-note {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
  font-size: 12.5px;
}

.backup-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.backup-dir-tip {
  margin-top: 10px;
  font-size: 12.5px;
  color: var(--wb-text-muted);
}
</style>
