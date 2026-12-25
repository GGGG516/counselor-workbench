<template>
  <div class="settings-layout">
    <!-- 左侧 5 栏模块化导航 -->
    <aside class="settings-nav wb-card" aria-label="设置分类导航">
      <div class="snav-title">系统设置</div>
      <button
        v-for="tab in settingsTabs"
        :key="tab.id"
        type="button"
        class="snav-item"
        :class="{ active: activeTab === tab.id }"
        @click="selectTab(tab.id)"
      >
        <el-icon :size="15"><component :is="tab.icon" /></el-icon>
        <span class="snav-label">{{ tab.label }}</span>
        <span v-if="tab.id === 'security' && lockEnabled" class="snav-dot on" title="已开启隐私锁"></span>
        <span v-if="tab.id === 'updates'" class="snav-ver tabular-nums">v{{ updateInfo.version }}</span>
      </button>
    </aside>

    <!-- 右侧单屏聚焦内容区 -->
    <div class="settings-content">
      <!-- 版本与一键更新 -->
      <section v-show="activeTab === 'updates'" id="updates" class="card-block wb-card">
      <div class="block-head">
        <div>
          <div class="block-title" style="margin-bottom: 4px">软件版本与一键更新</div>
          <div class="ver-meta tabular-nums">
            当前版本：电脑端 <strong>v{{ updateInfo.version }}</strong> · 安卓端 v{{ updateInfo.apk_version }}
            <span v-if="updateInfo.build_date"> · {{ updateInfo.build_date }}</span>
            <span v-if="updateInfo.last_update?.applied_at"> · 上次升级 {{ updateInfo.last_update.applied_at }}</span>
          </div>
        </div>
        <div class="backup-actions">
          <el-button type="primary" :loading="checkingUpdate" :disabled="applyingUpdate" @click="checkOnlineUpdate">
            <el-icon><Refresh /></el-icon>
            <span>检查在线更新</span>
          </el-button>
        </div>
      </div>

      <!-- 正在重启应用升级进度提示 -->
      <div v-if="applyingUpdate" class="update-progress-box">
        <div class="upd-prog-title">{{ updateProgressText }}</div>
        <div v-if="updateSnapshotName" class="upd-prog-sub">
          已自动创建安全快照：{{ updateSnapshotName }}（个人数据与归档资料绝不受影响）
        </div>
      </div>

      <!-- 在线检查结果 -->
      <div v-else-if="onlineCheckRes" class="update-result-box" :class="onlineCheckRes.has_update ? 'has-new' : ''">
        <template v-if="onlineCheckRes.ok && onlineCheckRes.has_update">
          <div class="upd-res-head">
            <div>
              <strong>发现新版本 v{{ onlineCheckRes.latest_version }}</strong>
              <span class="upd-via tabular-nums">
                {{ onlineCheckRes.via_source }}<template v-if="onlineCheckRes.package_size"> · {{ formatSize(onlineCheckRes.package_size) }}</template>
              </span>
            </div>
            <el-button type="primary" size="small" @click="runOnlineUpdate">
              立即在线升级
            </el-button>
          </div>
          <div v-if="onlineCheckRes.release_notes" class="upd-notes">{{ onlineCheckRes.release_notes }}</div>
        </template>
        <template v-else-if="onlineCheckRes.ok">
          <div class="upd-ok-line">当前已是最新版本 v{{ onlineCheckRes.current_version }}（通过 {{ onlineCheckRes.via_source }} 检测）</div>
        </template>
        <template v-else>
          <div class="upd-offline-line">{{ onlineCheckRes.detail }}</div>
        </template>
      </div>

      <!-- 离线双保险：直接拖入 .wbupd 升级包 -->
      <input
        ref="updateFileInputRef"
        type="file"
        accept=".wbupd,.zip"
        style="display: none"
        @change="onUpdateFilePicked"
      />
      <div
        class="update-drop-zone"
        :class="{ active: updateDragging, disabled: applyingUpdate }"
        @click="!applyingUpdate && updateFileInputRef?.click()"
        @dragover.prevent="!applyingUpdate && (updateDragging = true)"
        @dragleave.prevent="updateDragging = false"
        @drop.prevent="onUpdateFileDropped"
      >
        <el-icon :size="20" class="upd-drop-icon"><UploadFilled /></el-icon>
        <div class="upd-drop-text">
          <div class="upd-drop-main">或直接拖入 / 点击选择 .wbupd 离线升级包一键升级</div>
          <div class="upd-drop-sub">升级前自动备份数据库，仅更新程序与内置安卓安装包，绝不触碰学生数据与归档文件</div>
        </div>
      </div>
    </section>

    <!-- 1. 界面外观与基础设置（Apple 黑白双主题） -->
    <section v-show="activeTab === 'general'" class="card-block wb-card">
      <div class="block-title">外观与提醒规则</div>
      <div class="theme-cards">
        <button
          v-for="t in themes"
          :key="t.id"
          type="button"
          class="theme-card"
          :class="[t.id, { active: currentTheme === t.id }]"
          @click="setTheme(t.id)"
        >
          <div class="mini-win" :class="t.id" aria-hidden="true">
            <div class="mw-side">
              <span class="mw-dot"></span>
              <span class="mw-line"></span>
              <span class="mw-line short"></span>
              <span class="mw-line"></span>
            </div>
            <div class="mw-main">
              <div class="mw-top">
                <span class="mw-title-bar"></span>
                <span class="mw-btn"></span>
              </div>
              <div class="mw-card-row">
                <span class="mw-card"></span>
                <span class="mw-card"></span>
              </div>
              <div class="mw-card wide"></div>
            </div>
          </div>
          <div class="t-meta">
            <div class="t-name-row">
              <span class="t-name">{{ t.name }}</span>
              <span v-if="currentTheme === t.id" class="t-badge">当前</span>
            </div>
            <div class="t-desc">{{ t.desc }}</div>
          </div>
        </button>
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

    <!-- 1.5 隐私密码锁 -->
    <section v-show="activeTab === 'security'" class="card-block wb-card">
      <div class="block-head">
        <div class="block-title">隐私密码锁（防止他人使用电脑时浏览工作台资料）</div>
        <div class="lock-status-row">
          <span class="lock-state-dot" :class="{ on: lockEnabled }"></span>
          <span class="lock-state-text">{{ lockEnabled ? '已开启保护' : '未开启' }}</span>
          <el-button v-if="lockEnabled" size="small" @click="lockNow">立即锁屏</el-button>
        </div>
      </div>

      <p class="lock-desc">
        开启后，重新打开工作台、重启电脑、点击顶部「锁屏」（快捷键 <code>Ctrl+Shift+L</code>）或超过设定时间无操作时，都会自动锁定界面并拦截所有后台数据接口。
      </p>

      <!-- 未开启：首次设置密码 -->
      <el-form
        v-if="!lockEnabled"
        :model="lockForm"
        label-width="140px"
        style="margin-top: 16px; max-width: 680px"
      >
        <el-form-item label="设置隐私密码" required>
          <el-input
            v-model="lockForm.new_password"
            type="password"
            show-password
            placeholder="至少 4 位，建议字母或数字组合"
            style="width: 280px"
          />
        </el-form-item>
        <el-form-item label="再次确认密码" required>
          <el-input
            v-model="lockForm.confirm_password"
            type="password"
            show-password
            placeholder="请再次输入密码"
            style="width: 280px"
          />
        </el-form-item>
        <el-form-item label="密码提示（可选）">
          <el-input
            v-model="lockForm.hint"
            placeholder="例如：常用办公密码（仅给自己看的提示）"
            style="width: 280px"
          />
        </el-form-item>
        <el-form-item label="无操作自动锁屏">
          <el-select v-model="lockForm.auto_lock_minutes" style="width: 250px">
            <el-option :value="5" label="5 分钟后自动锁屏" />
            <el-option :value="15" label="15 分钟后自动锁屏（推荐）" />
            <el-option :value="30" label="30 分钟后自动锁屏" />
            <el-option :value="60" label="60 分钟后自动锁屏" />
            <el-option :value="0" label="不自动锁屏（仅手动/重启锁）" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="lockSaving" @click="enableLock">开启隐私密码锁</el-button>
        </el-form-item>
      </el-form>

      <!-- 已开启：偏好设置 + 修改/关闭密码 -->
      <div v-else style="margin-top: 16px; max-width: 680px">
        <el-form :model="lockPrefs" label-width="140px">
          <el-form-item label="密码提示">
            <el-input v-model="lockPrefs.hint" placeholder="留空则锁屏页不显示提示" style="width: 280px" />
          </el-form-item>
          <el-form-item label="无操作自动锁屏">
            <el-select v-model="lockPrefs.auto_lock_minutes" style="width: 250px">
              <el-option :value="5" label="5 分钟后自动锁屏" />
              <el-option :value="15" label="15 分钟后自动锁屏" />
              <el-option :value="30" label="30 分钟后自动锁屏" />
              <el-option :value="60" label="60 分钟后自动锁屏" />
              <el-option :value="0" label="不自动锁屏（仅手动/重启锁）" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="saveLockPrefs">保存锁屏设置</el-button>
            <el-button @click="changePwdDialog = true">修改密码</el-button>
            <el-button type="danger" plain @click="disablePwdDialog = true">关闭密码锁</el-button>
          </el-form-item>
        </el-form>
      </div>
    </section>

    <!-- 修改隐私密码弹窗 -->
    <el-dialog v-model="changePwdDialog" title="修改隐私密码" width="440px">
      <el-form :model="changeForm" label-width="96px">
        <el-form-item label="当前密码" required>
          <el-input v-model="changeForm.current_password" type="password" show-password />
        </el-form-item>
        <el-form-item label="新密码" required>
          <el-input v-model="changeForm.new_password" type="password" show-password placeholder="至少 4 位" />
        </el-form-item>
        <el-form-item label="确认新密码" required>
          <el-input v-model="changeForm.confirm_password" type="password" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="changePwdDialog = false">取消</el-button>
        <el-button type="primary" :loading="lockSaving" @click="submitChangePassword">确认修改</el-button>
      </template>
    </el-dialog>

    <!-- 关闭隐私密码锁弹窗 -->
    <el-dialog v-model="disablePwdDialog" title="关闭隐私密码锁" width="420px">
      <el-form label-width="96px">
        <el-form-item label="当前密码" required>
          <el-input v-model="disablePwdInput" type="password" show-password placeholder="验证当前密码后关闭" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="disablePwdDialog = false">取消</el-button>
        <el-button type="danger" :loading="lockSaving" @click="submitDisableLock">确认关闭</el-button>
      </template>
    </el-dialog>

    <!-- 2. 国内大模型 API 配置 -->
    <section v-show="activeTab === 'ai'" class="card-block wb-card">
      <div class="block-title">
        <span>国内大模型 AI 配置（用于 AI 随身助手、每日热点、素能出题与自媒体文案）</span>
      </div>
      <div class="privacy-note">
        <el-icon><Lock /></el-icon>
        <span>隐私保护：默认开启「本地自动脱敏」，使用 AI 助手整理谈话时会自动将学生姓名、学号、手机号替换为占位符后再发给模型，拿到结果后在本地还原，且绝不发送全库名单。</span>
      </div>

      <el-form :model="aiForm" label-width="148px" style="margin-top: 16px; max-width: 720px">
        <el-form-item label="主对话服务商">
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
        <el-form-item label="AI 助手本地脱敏">
          <el-switch v-model="aiForm.ai_privacy_mask" />
          <span class="unit">开启后发往云端前自动替换学生姓名/学号/手机号，落库前本地还原</span>
        </el-form-item>

        <el-divider content-position="left">照片识别模型（可选 · DeepSeek 纯文字版传照片时配置）</el-divider>

        <el-form-item label="视觉看图模型">
          <el-select v-model="aiForm.ai_vision_provider" style="width: 100%" @change="applyVisionPreset">
            <el-option
              v-for="(vp, k) in visionPresets"
              :key="k"
              :value="k"
              :label="vp.name"
            />
          </el-select>
        </el-form-item>
        <template v-if="aiForm.ai_vision_provider !== 'same'">
          <el-form-item label="视觉 Base URL">
            <el-input v-model="aiForm.ai_vision_base_url" placeholder="https://open.bigmodel.cn/api/paas/v4" />
          </el-form-item>
          <el-form-item label="视觉模型名称">
            <el-input v-model="aiForm.ai_vision_model" placeholder="glm-4v-flash" />
          </el-form-item>
          <el-form-item label="视觉 API Key">
            <el-input
              v-model="aiForm.ai_vision_api_key"
              type="password"
              show-password
              :placeholder="visionKeyMasked ? `已配置：${visionKeyMasked}（留空保持不变）` : '与主模型同服务商时可留空复用主 Key'"
            />
          </el-form-item>
        </template>

        <el-form-item>
          <el-button type="primary" @click="saveAiConfig">保存 AI 配置</el-button>
          <el-button :loading="testingAi" @click="testAi('main')">测试主模型</el-button>
          <el-button
            v-if="aiForm.ai_vision_provider !== 'same'"
            :loading="testingVision"
            @click="testAi('vision')"
          >
            测试看图模型
          </el-button>
        </el-form-item>
      </el-form>
    </section>

    <!-- 3. 本地数据一键备份与手机同步 -->
    <div v-show="activeTab === 'backup'" class="backup-stack">
      <section class="card-block wb-card sync-promo-card">
        <div class="block-head">
          <div>
            <div class="block-title" style="margin-bottom: 4px">手机端 App 与加密离线同步</div>
            <div class="ver-meta tabular-nums">
              内置安卓安装包 v{{ updateInfo.apk_version }} · 使用 <code>.wbpkg</code> 加密包在电脑与手机间安全合并数据，无需联网
            </div>
          </div>
          <el-button type="primary" @click="openSyncDialog">
            <el-icon><Iphone /></el-icon>
            <span>打开手机同步面板</span>
          </el-button>
        </div>
      </section>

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
        <el-table-column prop="name" label="备份文件名" min-width="150" show-overflow-tooltip />
        <el-table-column label="大小" width="84">
          <template #default="{ row }">{{ formatSize(row.size) }}</template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="142" />
        <el-table-column label="操作" width="104" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="downloadBackup(row.name)">下载</el-button>
            <el-button link type="danger" size="small" @click="deleteBackup(row.name)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </section>
    </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { settingsApi, backupApi, authApi, updatesApi } from '@/api'
import { useTheme } from '@/composables/useTheme'
import { usePrivacyLock } from '@/composables/usePrivacyLock'
import { useSyncDialog } from '@/composables/useSyncDialog'

const route = useRoute()
const router = useRouter()
const { openSyncDialog } = useSyncDialog()

const settingsTabs = [
  { id: 'general', label: '风格与基础规则', icon: 'Brush' },
  { id: 'ai', label: 'AI 模型与脱敏', icon: 'MagicStick' },
  { id: 'security', label: '隐私密码锁', icon: 'Lock' },
  { id: 'backup', label: '备份与手机同步', icon: 'FolderChecked' },
  { id: 'updates', label: '版本与一键更新', icon: 'Refresh' }
]
const validTabIds = new Set(settingsTabs.map((t) => t.id))

function resolveTabFromQuery(q) {
  const s = String(q || '').trim()
  return validTabIds.has(s) ? s : 'general'
}

const activeTab = ref(resolveTabFromQuery(route.query.tab))

function selectTab(id) {
  activeTab.value = id
  router.replace({ path: '/settings', query: id === 'general' ? {} : { tab: id } })
}

watch(
  () => route.query.tab,
  (val) => {
    activeTab.value = resolveTabFromQuery(val)
  }
)

const { currentTheme, themes, setTheme, setTeacherNameLocal } = useTheme()
const { lockEnabled, passwordHint, autoLockMinutes, checkAuthStatus, lockNow } = usePrivacyLock()

// 软件更新状态
const updateInfo = ref({ version: '1.5.0', apk_version: '1.1.0', build_date: '', last_update: null })
const checkingUpdate = ref(false)
const onlineCheckRes = ref(null)
const applyingUpdate = ref(false)
const updateProgressText = ref('')
const updateSnapshotName = ref('')
const updateFileInputRef = ref(null)
const updateDragging = ref(false)

const lockSaving = ref(false)
const lockForm = ref({
  new_password: '',
  confirm_password: '',
  hint: '',
  auto_lock_minutes: 15
})
const lockPrefs = ref({
  hint: '',
  auto_lock_minutes: 15
})
const changePwdDialog = ref(false)
const changeForm = ref({ current_password: '', new_password: '', confirm_password: '' })
const disablePwdDialog = ref(false)
const disablePwdInput = ref('')

const presets = ref({})
const visionPresets = ref({})
const keyMasked = ref('')
const visionKeyMasked = ref('')
const testingAi = ref(false)
const testingVision = ref(false)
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
  ai_api_key: '',
  ai_privacy_mask: true,
  ai_vision_provider: 'same',
  ai_vision_base_url: '',
  ai_vision_model: '',
  ai_vision_api_key: ''
})

async function loadSettings() {
  try {
    const res = await settingsApi.getWithPresets()
    const d = res.data || {}
    presets.value = res.presets || {}
    visionPresets.value = res.vision_presets || {}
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
      ai_api_key: '',
      ai_privacy_mask: d.ai_privacy_mask !== '0',
      ai_vision_provider: d.ai_vision_provider || 'same',
      ai_vision_base_url: d.ai_vision_base_url || '',
      ai_vision_model: d.ai_vision_model || '',
      ai_vision_api_key: ''
    }
    keyMasked.value = d.ai_api_key_masked || ''
    visionKeyMasked.value = d.ai_vision_api_key_masked || ''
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

function applyVisionPreset(provider) {
  const p = visionPresets.value[provider]
  if (p) {
    aiForm.value.ai_vision_base_url = p.base_url || ''
    aiForm.value.ai_vision_model = p.model || ''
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
      ai_api_key: aiForm.value.ai_api_key.trim() ? aiForm.value.ai_api_key.trim() : '__KEEP__',
      ai_privacy_mask: aiForm.value.ai_privacy_mask ? '1' : '0',
      ai_vision_provider: aiForm.value.ai_vision_provider,
      ai_vision_base_url: aiForm.value.ai_vision_base_url.trim(),
      ai_vision_model: aiForm.value.ai_vision_model.trim(),
      ai_vision_api_key: aiForm.value.ai_vision_api_key.trim() ? aiForm.value.ai_vision_api_key.trim() : '__KEEP__'
    })
    ElMessage.success('AI 配置已保存')
    await loadSettings()
  } catch (e) {
    ElMessage.error('保存失败')
  }
}

async function testAi(target = 'main') {
  const isVision = target === 'vision'
  if (isVision) testingVision.value = true
  else testingAi.value = true
  try {
    const payload = isVision
      ? {
          target: 'vision',
          base_url: aiForm.value.ai_vision_base_url.trim(),
          model: aiForm.value.ai_vision_model.trim(),
          ...(aiForm.value.ai_vision_api_key.trim() ? { api_key: aiForm.value.ai_vision_api_key.trim() } : {})
        }
      : {
          target: 'main',
          base_url: aiForm.value.ai_base_url.trim(),
          model: aiForm.value.ai_model.trim(),
          ...(aiForm.value.ai_api_key.trim() ? { api_key: aiForm.value.ai_api_key.trim() } : {})
        }
    const res = await settingsApi.testAi(payload)
    ElMessage.success(`${isVision ? '视觉模型' : '主模型'}连接成功：${res.reply}`)
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '测试失败，请检查 Key 与网络')
  } finally {
    if (isVision) testingVision.value = false
    else testingAi.value = false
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

async function enableLock() {
  if (lockForm.value.new_password.trim().length < 4) {
    ElMessage.warning('隐私密码长度至少为 4 位')
    return
  }
  if (lockForm.value.new_password !== lockForm.value.confirm_password) {
    ElMessage.warning('两次输入的密码不一致')
    return
  }
  lockSaving.value = true
  try {
    await authApi.setup({
      new_password: lockForm.value.new_password,
      hint: lockForm.value.hint,
      auto_lock_minutes: lockForm.value.auto_lock_minutes
    })
    lockForm.value.new_password = ''
    lockForm.value.confirm_password = ''
    await syncLockState()
    ElMessage.success('隐私密码锁已开启，顶部已新增「锁屏」快捷按钮')
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '设置失败')
  } finally {
    lockSaving.value = false
  }
}

async function saveLockPrefs() {
  try {
    await authApi.updatePrefs({
      hint: lockPrefs.value.hint,
      auto_lock_minutes: lockPrefs.value.auto_lock_minutes
    })
    await syncLockState()
    ElMessage.success('锁屏设置已保存')
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  }
}

async function submitChangePassword() {
  if (changeForm.value.new_password.trim().length < 4) {
    ElMessage.warning('新密码长度至少为 4 位')
    return
  }
  if (changeForm.value.new_password !== changeForm.value.confirm_password) {
    ElMessage.warning('两次输入的新密码不一致')
    return
  }
  lockSaving.value = true
  try {
    await authApi.setup({
      current_password: changeForm.value.current_password,
      new_password: changeForm.value.new_password,
      hint: lockPrefs.value.hint,
      auto_lock_minutes: lockPrefs.value.auto_lock_minutes
    })
    changeForm.value = { current_password: '', new_password: '', confirm_password: '' }
    changePwdDialog.value = false
    await syncLockState()
    ElMessage.success('隐私密码已修改')
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '修改失败')
  } finally {
    lockSaving.value = false
  }
}

async function submitDisableLock() {
  if (!disablePwdInput.value) {
    ElMessage.warning('请输入当前密码')
    return
  }
  lockSaving.value = true
  try {
    await authApi.disable(disablePwdInput.value)
    disablePwdInput.value = ''
    disablePwdDialog.value = false
    await syncLockState()
    ElMessage.success('已关闭隐私密码锁')
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '验证失败')
  } finally {
    lockSaving.value = false
  }
}

async function syncLockState() {
  await checkAuthStatus()
  lockPrefs.value = {
    hint: passwordHint.value,
    auto_lock_minutes: autoLockMinutes.value
  }
}

async function loadUpdateInfo() {
  try {
    updateInfo.value = await updatesApi.info()
  } catch (e) {}
}

async function checkOnlineUpdate() {
  checkingUpdate.value = true
  try {
    onlineCheckRes.value = await updatesApi.check()
    if (onlineCheckRes.value.ok && !onlineCheckRes.value.has_update) {
      ElMessage.success(`当前已是最新版本 v${onlineCheckRes.value.current_version}`)
    }
  } catch (e) {
    onlineCheckRes.value = {
      ok: false,
      has_update: false,
      detail: '无法连接到在线更新源，请使用下方拖入 .wbupd 离线升级包完成升级。'
    }
  } finally {
    checkingUpdate.value = false
  }
}

async function waitForRestartAndReload(targetVersion) {
  updateProgressText.value = `正在安全替换程序并重启至 v${targetVersion}，请勿关闭页面...`
  await new Promise((r) => setTimeout(r, 2400))
  for (let i = 0; i < 28; i++) {
    try {
      const h = await updatesApi.health()
      if (h && h.status === 'ok') {
        const finalVer = h.version || targetVersion
        updateProgressText.value = `已升级至 v${finalVer}，正在刷新进入新版工作台...`
        ElMessage.success(`已成功升级至 v${finalVer}`)
        setTimeout(() => {
          window.location.replace(`/?v=${encodeURIComponent(finalVer)}`)
        }, 700)
        return
      }
    } catch (e) {
      // 重启过渡期间端口短暂断开属于正常现象
    }
    await new Promise((r) => setTimeout(r, 1200))
  }
  applyingUpdate.value = false
  ElMessage.warning('重启耗时较长，请稍后手动刷新浏览器页面查看是否已升级完成')
}

async function runOnlineUpdate() {
  if (!onlineCheckRes.value?.package_url) return
  try {
    await ElMessageBox.confirm(
      `确认在线升级至 v${onlineCheckRes.value.latest_version} 吗？系统会先自动备份当前数据库，随后短暂重启约 5 秒。`,
      '在线一键升级',
      { type: 'info', confirmButtonText: '立即升级', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  applyingUpdate.value = true
  updateSnapshotName.value = ''
  updateProgressText.value = `正在下载并校验 v${onlineCheckRes.value.latest_version} 升级包...`
  try {
    const res = await updatesApi.applyOnline({
      package_url: onlineCheckRes.value.package_url,
      package_sha256: onlineCheckRes.value.package_sha256 || '',
      mirror_prefix: onlineCheckRes.value.mirror_prefix || ''
    })
    if (res.already_latest) {
      applyingUpdate.value = false
      ElMessage.success('当前已是最新版本')
      return
    }
    updateSnapshotName.value = res.snapshot || ''
    await waitForRestartAndReload(res.target_version)
  } catch (e) {
    applyingUpdate.value = false
    ElMessage.error(e?.response?.data?.detail || '在线升级失败，可改用拖入离线升级包')
  }
}

async function runOfflineUpdateFile(file) {
  if (!file) return
  try {
    await ElMessageBox.confirm(
      `确认使用「${file.name}」进行一键升级吗？系统会先自动校验完整性并备份数据库，随后重启约 5 秒。`,
      '离线升级包确认',
      { type: 'info', confirmButtonText: '开始升级', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  applyingUpdate.value = true
  updateSnapshotName.value = ''
  updateProgressText.value = `正在校验并解包「${file.name}」...`
  try {
    const res = await updatesApi.applyFile(file)
    updateSnapshotName.value = res.snapshot || ''
    await waitForRestartAndReload(res.target_version)
  } catch (e) {
    applyingUpdate.value = false
    ElMessage.error(e?.response?.data?.detail || '升级包校验失败，请检查文件是否完整')
  }
}

function onUpdateFilePicked(e) {
  const f = e.target.files?.[0]
  e.target.value = ''
  runOfflineUpdateFile(f)
}

function onUpdateFileDropped(e) {
  updateDragging.value = false
  if (applyingUpdate.value) return
  const f = e.dataTransfer?.files?.[0]
  runOfflineUpdateFile(f)
}

onMounted(() => {
  loadUpdateInfo()
  loadSettings()
  loadBackups()
  syncLockState()
})
</script>

<style scoped>
.settings-layout {
  max-width: 1120px;
  margin: 0 auto;
  display: flex;
  align-items: flex-start;
  gap: 20px;
}

.settings-nav {
  width: 192px;
  flex-shrink: 0;
  padding: 12px 10px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  position: sticky;
  top: 0;
}

.snav-title {
  font-size: 12px;
  font-weight: 500;
  color: var(--wb-text-muted);
  padding: 2px 10px 8px;
}

.snav-item {
  height: 36px;
  padding: 0 10px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--wb-text-secondary);
  font-size: 13.5px;
  font-weight: 400;
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  text-align: left;
  transition: background-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease);
}

.snav-item:hover {
  background: var(--wb-bg-soft);
  color: var(--wb-text-primary);
}

.snav-item.active {
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
  font-weight: 500;
}

.snav-label {
  flex: 1;
  white-space: nowrap;
}

.snav-dot.on {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--wb-semantic-ok);
}

.snav-ver {
  font-family: var(--wb-font-mono);
  font-size: 11px;
  color: var(--wb-text-muted);
}

.settings-content {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.backup-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.card-block {
  padding: 22px 24px;
}

@media (max-width: 768px) {
  .settings-layout {
    flex-direction: column;
    gap: 12px;
  }

  .settings-nav {
    width: 100%;
    position: static;
    flex-direction: row;
    overflow-x: auto;
    padding: 6px 8px;
  }

  .snav-title {
    display: none;
  }

  .snav-item {
    flex-shrink: 0;
    height: 32px;
    padding: 0 11px;
    font-size: 13px;
  }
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
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

@media (max-width: 640px) {
  .theme-cards {
    grid-template-columns: 1fr;
  }
}

.theme-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 12px;
  border-radius: 14px;
  border: 1.5px solid var(--wb-border);
  background: var(--wb-bg-soft);
  cursor: pointer;
  text-align: left;
  transition: border-color var(--wb-dur-fast) var(--wb-ease),
              background-color var(--wb-dur-fast) var(--wb-ease),
              transform var(--wb-dur-fast) var(--wb-ease-spring);
}

.theme-card:hover {
  border-color: var(--wb-border-strong);
}

.theme-card:active {
  transform: scale(0.99);
}

.theme-card.active {
  border-color: var(--wb-primary);
  background: var(--wb-bg-card);
  box-shadow: var(--wb-shadow-sm);
}

/* macOS 系统设置风格的微缩预览窗口 */
.mini-win {
  width: 100%;
  height: 92px;
  border-radius: 10px;
  padding: 8px;
  display: grid;
  grid-template-columns: 44px 1fr;
  gap: 8px;
  border: 1px solid var(--wb-border);
}

.mini-win.apple-light {
  background: #F5F5F7;
}
.mini-win.apple-light .mw-side {
  background: rgba(255, 255, 255, 0.85);
}
.mini-win.apple-light .mw-dot,
.mini-win.apple-light .mw-btn,
.mini-win.apple-light .mw-title-bar {
  background: #1D1D1F;
}
.mini-win.apple-light .mw-line {
  background: rgba(0, 0, 0, 0.14);
}
.mini-win.apple-light .mw-card {
  background: #FFFFFF;
  border: 1px solid rgba(0, 0, 0, 0.06);
}

.mini-win.apple-dark {
  background: #000000;
}
.mini-win.apple-dark .mw-side {
  background: #1C1C1E;
}
.mini-win.apple-dark .mw-dot,
.mini-win.apple-dark .mw-btn,
.mini-win.apple-dark .mw-title-bar {
  background: #F5F5F7;
}
.mini-win.apple-dark .mw-line {
  background: rgba(255, 255, 255, 0.22);
}
.mini-win.apple-dark .mw-card {
  background: #1C1C1E;
  border: 1px solid rgba(255, 255, 255, 0.10);
}

.mw-side {
  border-radius: 6px;
  padding: 6px 5px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.mw-dot {
  width: 10px;
  height: 10px;
  border-radius: 3px;
}

.mw-line {
  height: 4px;
  border-radius: 99px;
}

.mw-line.short {
  width: 70%;
}

.mw-main {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.mw-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 2px 0;
}

.mw-title-bar {
  width: 48px;
  height: 6px;
  border-radius: 99px;
}

.mw-btn {
  width: 24px;
  height: 9px;
  border-radius: 99px;
}

.mw-card-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
}

.mw-card {
  height: 22px;
  border-radius: 6px;
}

.mw-card.wide {
  flex: 1;
}

.t-meta {
  padding: 0 2px;
}

.t-name-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.t-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--wb-text-primary);
}

.t-badge {
  font-size: 11px;
  font-weight: 500;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--wb-primary);
  color: var(--wb-on-primary);
}

.t-desc {
  font-size: 12px;
  color: var(--wb-text-muted);
  margin-top: 3px;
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

.lock-status-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.lock-state-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--wb-text-muted);
}

.lock-state-dot.on {
  background: var(--wb-semantic-ok);
}

.lock-state-text {
  font-size: 13px;
  font-weight: 500;
  color: var(--wb-text-secondary);
}

.lock-desc {
  margin: 10px 0 0;
  font-size: 13px;
  color: var(--wb-text-secondary);
  line-height: 1.6;
}

.ver-meta {
  font-size: 12.5px;
  color: var(--wb-text-secondary);
}

.update-progress-box {
  margin-top: 14px;
  padding: 12px 14px;
  border-radius: 8px;
  background: var(--wb-primary-soft);
  border: 1px solid var(--wb-primary);
  color: var(--wb-primary);
}

.upd-prog-title {
  font-size: 13.5px;
  font-weight: 600;
}

.upd-prog-sub {
  margin-top: 4px;
  font-size: 12px;
  color: var(--wb-text-secondary);
}

.update-result-box {
  margin-top: 14px;
  padding: 12px 14px;
  border-radius: 8px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
  font-size: 13px;
}

.update-result-box.has-new {
  background: var(--wb-primary-soft);
  border-color: var(--wb-primary);
}

.upd-res-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.upd-via {
  margin-left: 8px;
  font-size: 12px;
  color: var(--wb-text-muted);
}

.upd-notes {
  margin-top: 8px;
  font-size: 12.5px;
  color: var(--wb-text-secondary);
  white-space: pre-wrap;
  line-height: 1.6;
}

.upd-ok-line {
  color: var(--wb-semantic-ok);
  font-weight: 500;
}

.upd-offline-line {
  color: var(--wb-text-secondary);
  line-height: 1.6;
}

.update-drop-zone {
  margin-top: 14px;
  padding: 14px 16px;
  border-radius: 10px;
  border: 1.5px dashed var(--wb-border-strong);
  background: var(--wb-bg-soft);
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
  transition: border-color var(--wb-dur-fast) var(--wb-ease),
              background-color var(--wb-dur-fast) var(--wb-ease);
}

.update-drop-zone:hover,
.update-drop-zone.active {
  border-color: var(--wb-primary);
  background: var(--wb-primary-soft);
}

.update-drop-zone.disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.upd-drop-icon {
  color: var(--wb-primary);
  flex-shrink: 0;
}

.upd-drop-main {
  font-size: 13.5px;
  font-weight: 500;
  color: var(--wb-text-primary);
}

.upd-drop-sub {
  margin-top: 2px;
  font-size: 12px;
  color: var(--wb-text-muted);
}
</style>
