<template>
  <el-dialog
    v-model="visible"
    title="手机离线加密同步"
    width="620px"
    :close-on-click-modal="false"
    @closed="resetFeedback"
  >
    <div class="sync-dialog">
      <div class="sync-intro">
        <span class="status-dot"></span>
        <span>全程不经过服务器，不依赖局域网。数据在本地使用 AES-256 强加密为 .wbpkg 同步包，通过微信文件传输助手即可在电脑与手机间安全互传。</span>
      </div>

      <!-- 1. 获取手机端应用 -->
      <section class="sync-section">
        <div class="section-head">
          <div class="section-title">
            <span class="step-num tabular-nums">01</span>
            <span>安装手机随身版</span>
          </div>
          <span class="section-meta">本地离线使用 · 支持 App 内一键更新</span>
        </div>
        <p class="section-desc">
          将安卓安装包发送到手机并安装，打开微信里的 .wbpkg 文件选择「用其他应用打开 → {{ teacherName }}工作台」即可载入。
        </p>
        <div class="download-row">
          <a :href="syncApi.apkDownloadUrl" class="primary-link-btn" download>
            <el-icon :size="15"><Iphone /></el-icon>
            <span>下载安卓安装包（.apk）</span>
          </a>
          <a :href="syncApi.mobileHtmlDownloadUrl" class="ghost-link-btn" download>
            <el-icon :size="15"><Document /></el-icon>
            <span>苹果 / 网页离线单页版（.html）</span>
          </a>
        </div>
      </section>

      <!-- 2. 电脑导出到手机 -->
      <section class="sync-section">
        <div class="section-head">
          <div class="section-title">
            <span class="step-num tabular-nums">02</span>
            <span>电脑导出到手机</span>
          </div>
          <span class="section-meta">学生 · 谈话 · 就业 · 自媒体 · 热点题库 · 归档索引</span>
        </div>
        <p class="section-desc">
          设置本次同步密码（至少 4 位），生成加密同步包后发到微信「文件传输助手」，在手机端解密导入。
        </p>
        <div class="form-inline">
          <el-input
            v-model="exportPwd"
            type="password"
            show-password
            placeholder="输入导出密码（至少 4 位）"
            @keyup.enter="handleExport"
          />
          <el-button type="primary" :loading="exporting" @click="handleExport">
            <el-icon :size="15" style="margin-right: 4px"><Download /></el-icon>
            生成加密同步包
          </el-button>
        </div>
      </section>

      <!-- 3. 手机回传合并到电脑 -->
      <section class="sync-section">
        <div class="section-head">
          <div class="section-title">
            <span class="step-num tabular-nums">03</span>
            <span>手机回传合并到电脑</span>
          </div>
          <span class="section-meta">合并前自动快照备份</span>
        </div>
        <p class="section-desc">
          将在手机上导出的 .wbpkg 同步包传回电脑，选择文件并输入密码，系统会智能去重合并新增谈话、学生与待办，不会覆盖旧资料。
        </p>

        <div class="file-picker-row">
          <input
            ref="fileInputRef"
            type="file"
            accept=".wbpkg,*/*"
            class="hidden-file-input"
            @change="onFileSelected"
          />
          <button type="button" class="file-choose-btn" @click="triggerFilePick">
            <el-icon :size="15"><FolderOpened /></el-icon>
            <span>{{ selectedFile ? '更换同步包文件' : '选择 .wbpkg 同步包' }}</span>
          </button>
          <span class="file-name" :class="{ empty: !selectedFile }">
            {{ selectedFile ? `${selectedFile.name}（${formatSize(selectedFile.size)}）` : '尚未选择文件' }}
          </span>
        </div>

        <div class="form-inline" style="margin-top: 12px">
          <el-input
            v-model="mergePwd"
            type="password"
            show-password
            placeholder="输入手机导出时的同步密码"
            @keyup.enter="handleMerge"
          />
          <el-button type="primary" :loading="merging" :disabled="!selectedFile" @click="handleMerge">
            <el-icon :size="15" style="margin-right: 4px"><Upload /></el-icon>
            解密并智能合并
          </el-button>
        </div>

        <div v-if="mergeResult" class="merge-summary">
          <div class="summary-head">
            <span class="summary-ok">合并已完成</span>
            <span class="summary-time tabular-nums">{{ mergeResult.exported_at }}</span>
          </div>
          <div class="summary-grid tabular-nums">
            <div class="summary-cell">
              <span class="cell-label">学生档案</span>
              <span class="cell-val">+{{ mergeResult.students_added }} / 更新 {{ mergeResult.students_updated }}<template v-if="mergeResult.students_deleted"> / 删除 {{ mergeResult.students_deleted }}</template></span>
            </div>
            <div class="summary-cell">
              <span class="cell-label">谈心谈话</span>
              <span class="cell-val">+{{ mergeResult.talks_added }} / 更新 {{ mergeResult.talks_updated }}<template v-if="mergeResult.talks_deleted"> / 删除 {{ mergeResult.talks_deleted }}</template></span>
            </div>
            <div class="summary-cell">
              <span class="cell-label">待办提醒</span>
              <span class="cell-val">+{{ mergeResult.reminders_added }} / 更新 {{ mergeResult.reminders_updated }}<template v-if="mergeResult.reminders_deleted"> / 删除 {{ mergeResult.reminders_deleted }}</template></span>
            </div>
            <div class="summary-cell">
              <span class="cell-label">就业记录</span>
              <span class="cell-val">+{{ mergeResult.employment_added }} / 更新 {{ mergeResult.employment_updated }}<template v-if="mergeResult.employment_deleted"> / 删除 {{ mergeResult.employment_deleted }}</template></span>
            </div>
            <div v-if="mergeResult.media_added || mergeResult.media_updated || mergeResult.media_deleted" class="summary-cell">
              <span class="cell-label">自媒体运营</span>
              <span class="cell-val">+{{ mergeResult.media_added || 0 }} / 更新 {{ mergeResult.media_updated || 0 }}<template v-if="mergeResult.media_deleted"> / 删除 {{ mergeResult.media_deleted }}</template></span>
            </div>
            <div v-if="mergeResult.links_added || mergeResult.wrong_added" class="summary-cell">
              <span class="cell-label">链接与错题</span>
              <span class="cell-val">链接 +{{ mergeResult.links_added || 0 }} · 错题 +{{ mergeResult.wrong_added || 0 }}</span>
            </div>
          </div>
          <div v-if="mergeResult.snapshot" class="summary-snap">
            已自动创建合并前保护快照：{{ mergeResult.snapshot }}
          </div>
        </div>
      </section>
    </div>
  </el-dialog>
</template>

<script setup>
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { syncApi } from '@/api'
import { useTheme } from '@/composables/useTheme'

const { teacherName } = useTheme()

const props = defineProps({
  modelValue: { type: Boolean, default: false }
})
const emit = defineEmits(['update:modelValue', 'merged'])

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v)
})

const exportPwd = ref('')
const exporting = ref(false)
const fileInputRef = ref(null)
const selectedFile = ref(null)
const mergePwd = ref('')
const merging = ref(false)
const mergeResult = ref(null)

function triggerFilePick() {
  fileInputRef.value?.click()
}

function onFileSelected(e) {
  const f = e.target.files?.[0] || null
  selectedFile.value = f
  mergeResult.value = null
}

function formatSize(bytes) {
  if (!bytes) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`
}

function parseFilename(disposition) {
  if (!disposition) return '工作台同步包.wbpkg'
  const match = disposition.match(/filename\*=UTF-8''([^;]+)/i)
  if (match) {
    try {
      return decodeURIComponent(match[1])
    } catch {
      return '工作台同步包.wbpkg'
    }
  }
  const simple = disposition.match(/filename="?([^";]+)"?/i)
  return simple ? simple[1] : '工作台同步包.wbpkg'
}

async function handleExport() {
  const pwd = exportPwd.value.trim()
  if (pwd.length < 4) {
    ElMessage.warning('请设置至少 4 位的同步密码')
    return
  }
  exporting.value = true
  try {
    const res = await syncApi.exportPackage(pwd)
    const filename = parseFilename(res.headers['content-disposition'])
    const url = URL.createObjectURL(res.data)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
    ElMessage.success(`已导出加密同步包：${filename}`)
  } catch (err) {
    let msg = '导出同步包失败'
    if (err?.response?.data instanceof Blob) {
      try {
        const text = await err.response.data.text()
        const obj = JSON.parse(text)
        if (obj.detail) msg = obj.detail
      } catch {}
    } else if (err?.response?.data?.detail) {
      msg = err.response.data.detail
    }
    ElMessage.error(msg)
  } finally {
    exporting.value = false
  }
}

async function handleMerge() {
  if (!selectedFile.value) {
    ElMessage.warning('请先选择 .wbpkg 同步包文件')
    return
  }
  const pwd = mergePwd.value.trim()
  if (pwd.length < 4) {
    ElMessage.warning('请输入至少 4 位同步密码')
    return
  }
  merging.value = true
  mergeResult.value = null
  try {
    const res = await syncApi.mergePackage(selectedFile.value, pwd)
    mergeResult.value = res.stats
    mergePwd.value = ''
    selectedFile.value = null
    if (fileInputRef.value) fileInputRef.value.value = ''
    ElMessage.success('同步包已成功解密并智能合并')
    emit('merged', res.stats)
  } catch (err) {
    ElMessage.error(err?.response?.data?.detail || '解密或合并失败，请检查密码')
  } finally {
    merging.value = false
  }
}

function resetFeedback() {
  exportPwd.value = ''
  mergePwd.value = ''
  selectedFile.value = null
  mergeResult.value = null
  if (fileInputRef.value) fileInputRef.value.value = ''
}
</script>

<style scoped>
.sync-dialog {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.sync-intro {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 12px 14px;
  border-radius: 8px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
  font-size: 13px;
  line-height: 1.6;
  color: var(--wb-text-secondary);
}

.status-dot {
  width: 7px;
  height: 7px;
  margin-top: 7px;
  border-radius: 50%;
  background: var(--wb-semantic-ok);
  flex-shrink: 0;
}

.sync-section {
  padding: 16px;
  border-radius: 10px;
  background: var(--wb-bg-card);
  border: 1px solid var(--wb-border);
}

.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--wb-text-primary);
}

.step-num {
  font-family: var(--wb-font-mono);
  font-size: 11px;
  font-weight: 500;
  padding: 2px 6px;
  border-radius: 5px;
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
}

.section-meta {
  font-size: 12px;
  color: var(--wb-text-muted);
}

.section-desc {
  margin: 0 0 12px;
  font-size: 13px;
  line-height: 1.6;
  color: var(--wb-text-secondary);
}

.download-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.primary-link-btn,
.ghost-link-btn {
  height: 36px;
  padding: 0 14px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: background-color var(--wb-dur-fast) var(--wb-ease),
              border-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease);
}

.primary-link-btn {
  background: var(--wb-primary);
  color: var(--wb-on-primary);
  border: 1px solid var(--wb-primary);
}

.primary-link-btn:hover {
  opacity: 0.92;
}

.ghost-link-btn {
  background: var(--wb-bg-card);
  color: var(--wb-text-secondary);
  border: 1px solid var(--wb-border-strong);
}

.ghost-link-btn:hover {
  border-color: var(--wb-primary);
  color: var(--wb-primary);
}

.form-inline {
  display: flex;
  align-items: center;
  gap: 10px;
}

.file-picker-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.hidden-file-input {
  display: none;
}

.file-choose-btn {
  height: 34px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid var(--wb-border-strong);
  background: var(--wb-bg-soft);
  color: var(--wb-text-primary);
  font-size: 13px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
}

.file-choose-btn:hover {
  border-color: var(--wb-primary);
  color: var(--wb-primary);
}

.file-name {
  font-size: 13px;
  color: var(--wb-text-primary);
  word-break: break-all;
}

.file-name.empty {
  color: var(--wb-text-muted);
}

.merge-summary {
  margin-top: 14px;
  padding: 12px 14px;
  border-radius: 8px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
}

.summary-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.summary-ok {
  font-size: 13px;
  font-weight: 600;
  color: var(--wb-semantic-ok);
}

.summary-time {
  font-size: 12px;
  color: var(--wb-text-muted);
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.summary-cell {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 6px 10px;
  border-radius: 6px;
  background: var(--wb-bg-card);
  border: 1px solid var(--wb-border);
  font-size: 12.5px;
}

.cell-label {
  color: var(--wb-text-secondary);
}

.cell-val {
  color: var(--wb-text-primary);
  font-weight: 500;
}

.summary-snap {
  margin-top: 10px;
  font-size: 12px;
  color: var(--wb-text-muted);
}
</style>
