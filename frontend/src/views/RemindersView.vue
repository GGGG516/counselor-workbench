<template>
  <div class="reminders-page">
    <section class="header-bar wb-card">
      <div class="left-tabs">
        <el-radio-group v-model="filterStatus" @change="loadList">
          <el-radio-button value="pending">待办提醒</el-radio-button>
          <el-radio-button value="all">全部记录</el-radio-button>
          <el-radio-button value="done">已完成</el-radio-button>
        </el-radio-group>
      </div>

      <div class="right-actions">
        <el-button
          v-if="pendingSystemPushCount > 0"
          @click="archiveSystemPushes"
        >
          <span>归档系统推送（{{ pendingSystemPushCount }}）</span>
        </el-button>
        <el-button v-if="notifyState !== 'granted'" @click="requestNotifyPermission">
          <el-icon><Bell /></el-icon>
          <span>开启桌面弹窗通知</span>
        </el-button>
        <el-tag v-else type="success" effect="light">桌面通知已开启</el-tag>
        <el-button type="primary" @click="openDialog(null)">
          <el-icon><Plus /></el-icon>
          <span>新建提醒</span>
        </el-button>
      </div>
    </section>

    <section class="list-panel wb-card" v-loading="loading">
      <div v-if="items.length === 0" class="empty-box">
        暂无提醒事项。点击右上角「新建提醒」添加待办，或等待每日 08:00 自动推送提醒。
      </div>

      <div v-else class="rem-list">
        <div
          v-for="item in items"
          :key="item.id"
          class="rem-row"
          :class="{ done: item.is_done === 1 }"
        >
          <el-checkbox
            :model-value="item.is_done === 1"
            @change="toggleDone(item)"
            class="rem-check"
          />
          <div class="rem-main">
            <div class="rem-title">
              <span>{{ item.title }}</span>
              <el-tag v-if="item.priority === 'high'" size="small" type="danger" effect="light">重要</el-tag>
              <el-tag v-if="item.repeat_type !== 'once'" size="small" type="primary" effect="plain">
                {{ repeatLabel(item.repeat_type) }}
              </el-tag>
            </div>
            <div v-if="item.content" class="rem-content">{{ item.content }}</div>
            <div class="rem-time">
              <el-icon><Clock /></el-icon>
              <span>{{ item.remind_at }}</span>
            </div>
          </div>
          <div class="rem-ops">
            <el-button link type="primary" size="small" @click="openDialog(item)">编辑</el-button>
            <el-button link type="danger" size="small" @click="removeItem(item)">删除</el-button>
          </div>
        </div>
      </div>
    </section>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑提醒' : '新建提醒'" width="500px">
      <el-form :model="form" label-width="88px">
        <el-form-item label="提醒标题" required>
          <el-input v-model="form.title" placeholder="例如：提交本月心理排查汇总表" />
        </el-form-item>
        <el-form-item label="提醒时间" required>
          <el-date-picker
            v-model="form.remind_at"
            type="datetime"
            format="YYYY-MM-DD HH:mm"
            value-format="YYYY-MM-DD HH:mm"
            style="width: 100%"
          />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="重复周期">
              <el-select v-model="form.repeat_type" style="width: 100%">
                <el-option label="仅一次" value="once" />
                <el-option label="每天重复" value="daily" />
                <el-option label="每周重复" value="weekly" />
                <el-option label="每月重复" value="monthly" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="优先级">
              <el-select v-model="form.priority" style="width: 100%">
                <el-option label="普通" value="normal" />
                <el-option label="重要" value="high" />
                <el-option label="较低" value="low" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="备注内容">
          <el-input v-model="form.content" type="textarea" :rows="3" placeholder="补充事项详情或准备材料" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveItem">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { remindersApi } from '@/api'

const loading = ref(false)
const filterStatus = ref('pending')
const items = ref([])
const notifyState = ref(typeof Notification !== 'undefined' ? Notification.permission : 'denied')

const pendingSystemPushCount = computed(() =>
  items.value.filter(
    (x) =>
      x.is_done === 0 &&
      (String(x.title || '').startsWith('今日时政与思政推送已更新（') ||
        String(x.title || '').startsWith('素能大赛每日题库已更新（'))
  ).length
)

const dialogVisible = ref(false)
const editingId = ref(null)

function defaultDateTime() {
  const d = new Date(Date.now() + 3600 * 1000)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

const form = ref({
  title: '', content: '', remind_at: defaultDateTime(), repeat_type: 'once', priority: 'normal'
})

async function loadList() {
  loading.value = true
  try {
    items.value = await remindersApi.list(filterStatus.value)
  } catch (e) {
    ElMessage.error('加载提醒失败')
  } finally {
    loading.value = false
  }
}

async function requestNotifyPermission() {
  if (typeof Notification === 'undefined') {
    ElMessage.warning('当前浏览器不支持桌面通知')
    return
  }
  const res = await Notification.requestPermission()
  notifyState.value = res
  if (res === 'granted') {
    ElMessage.success('已开启桌面提醒通知')
  }
}

function openDialog(row) {
  if (row) {
    editingId.value = row.id
    form.value = {
      title: row.title,
      content: row.content || '',
      remind_at: row.remind_at,
      repeat_type: row.repeat_type || 'once',
      priority: row.priority || 'normal'
    }
  } else {
    editingId.value = null
    form.value = {
      title: '', content: '', remind_at: defaultDateTime(), repeat_type: 'once', priority: 'normal'
    }
  }
  dialogVisible.value = true
}

async function saveItem() {
  if (!form.value.title.trim() || !form.value.remind_at) {
    ElMessage.warning('请填写标题和提醒时间')
    return
  }
  try {
    if (editingId.value) {
      await remindersApi.update(editingId.value, form.value)
      ElMessage.success('提醒已更新')
    } else {
      await remindersApi.create(form.value)
      ElMessage.success('已添加提醒')
    }
    dialogVisible.value = false
    loadList()
  } catch (e) {
    ElMessage.error('保存失败')
  }
}

async function toggleDone(row) {
  try {
    const res = await remindersApi.toggle(row.id)
    if (res.advanced_to) {
      ElMessage.success(`已完成本期，下次周期提醒已顺延至 ${res.advanced_to}`)
    }
    loadList()
  } catch (e) {}
}

async function archiveSystemPushes() {
  try {
    const res = await remindersApi.archiveSystemPushes()
    if (res.archived > 0) {
      ElMessage.success(`已将 ${res.archived} 条系统推送提醒归档至「已完成」`)
    } else {
      ElMessage.info('当前没有需要归档的系统推送提醒')
    }
    loadList()
  } catch (e) {
    ElMessage.error('归档失败')
  }
}

async function removeItem(row) {
  try {
    await ElMessageBox.confirm(`确定删除提醒「${row.title}」吗？`, '删除确认', {
      type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消'
    })
    await remindersApi.remove(row.id)
    ElMessage.success('已删除')
    loadList()
  } catch (e) {}
}

function repeatLabel(t) {
  return { daily: '每天', weekly: '每周', monthly: '每月' }[t] || ''
}

onMounted(loadList)
</script>

<style scoped>
.reminders-page {
  max-width: 1020px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.header-bar {
  padding: 16px 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.right-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.list-panel {
  padding: 18px 20px;
}

.empty-box {
  padding: 40px 20px;
  text-align: center;
  color: var(--wb-text-muted);
  font-size: 13.5px;
}

.rem-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.rem-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 10px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
}

.rem-row.done {
  opacity: 0.6;
}

.rem-row.done .rem-title {
  text-decoration: line-through;
}

.rem-check {
  margin-top: 2px;
}

.rem-main {
  flex: 1;
  min-width: 0;
}

.rem-title {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--wb-text-primary);
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.rem-content {
  margin-top: 5px;
  font-size: 13px;
  color: var(--wb-text-secondary);
  line-height: 1.55;
}

.rem-time {
  margin-top: 7px;
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--wb-primary);
}

.rem-ops {
  display: flex;
  gap: 4px;
  flex-shrink: 0;
}
</style>
