<template>
  <div class="news-page">
    <section class="top-bar wb-card">
      <div class="left-info">
        <el-select v-model="selectedDate" style="width: 160px" @change="loadNews">
          <el-option v-for="d in dateOptions" :key="d" :label="d" :value="d" />
        </el-select>
        <el-tag v-if="hasAiKey" type="success" effect="light">已启用 AI 辅导员视角提炼</el-tag>
        <el-tag v-else type="info" effect="plain">
          当前为公开 RSS + 精选模式（到「系统设置」填 AI Key 可深度解读）
        </el-tag>
      </div>

      <div class="right-ops">
        <el-button type="primary" :loading="refreshing" @click="refreshNow">
          <el-icon><Refresh /></el-icon>
          <span>{{ selectedDate === todayStr ? '立即更新今日推送' : '切回并更新今日推送' }}</span>
        </el-button>
      </div>
    </section>

    <div class="columns" v-loading="loading">
      <!-- 每日时政热点 -->
      <section class="panel wb-card">
        <div class="panel-head">
          <div class="panel-title">
            <span>每日社会与高教时政热点</span>
            <span class="count-meta tabular-nums">{{ hotspots.length }}</span>
          </div>
          <span class="sub">每日 08:00 更新</span>
        </div>

        <div v-if="hotspots.length === 0" class="empty-tip">
          当日暂无推送内容，点击右上角「立即更新今日推送」马上抓取。
        </div>

        <div v-else class="card-list">
          <article
            v-for="item in hotspots"
            :key="item.id"
            class="news-card"
            :class="{ read: item.is_read === 1 }"
          >
            <div class="n-head">
              <h3 class="n-title">{{ item.title }}</h3>
              <span class="n-source">{{ item.source_name }}</span>
            </div>
            <p class="n-summary">{{ item.summary }}</p>
            <div v-if="item.counselor_angle" class="n-angle">
              <strong>辅导员工作切入点：</strong>{{ item.counselor_angle }}
            </div>
            <div class="n-foot">
              <a
                v-if="item.source_url"
                :href="item.source_url"
                target="_blank"
                rel="noopener noreferrer"
                class="n-link"
                @click="markRead(item)"
              >
                阅读原文 ↗
              </a>
              <el-button
                v-if="item.is_read === 0"
                link
                type="primary"
                size="small"
                @click="markRead(item)"
              >
                标记已读
              </el-button>
              <span v-else class="read-tag">已阅</span>
            </div>
          </article>
        </div>
      </section>

      <!-- 每日思政政策学习 -->
      <section class="panel wb-card">
        <div class="panel-head">
          <div class="panel-title">
            <span>每日思政政策学习推送</span>
            <span class="count-meta tabular-nums">{{ ideology.length }}</span>
          </div>
          <a href="https://www.xuexi.cn/" target="_blank" rel="noopener noreferrer" class="n-link">
            前往学习强国 ↗
          </a>
        </div>

        <div v-if="ideology.length === 0" class="empty-tip">
          当日暂无思政学习推送，点击「立即更新今日推送」生成。
        </div>

        <div v-else class="card-list">
          <article
            v-for="item in ideology"
            :key="item.id"
            class="news-card ideology-card"
            :class="{ read: item.is_read === 1 }"
          >
            <div class="n-head">
              <h3 class="n-title">{{ item.title }}</h3>
              <span class="n-source">{{ item.source_name }}</span>
            </div>
            <p class="n-summary">{{ item.summary }}</p>
            <div v-if="item.counselor_angle" class="n-angle">
              <strong>思政融入建议：</strong>{{ item.counselor_angle }}
            </div>
            <div class="n-foot">
              <a
                v-if="item.source_url"
                :href="item.source_url"
                target="_blank"
                rel="noopener noreferrer"
                class="n-link"
                @click="markRead(item)"
              >
                打开学习入口 ↗
              </a>
              <el-button
                v-if="item.is_read === 0"
                link
                type="primary"
                size="small"
                @click="markRead(item)"
              >
                打卡已学
              </el-button>
              <span v-else class="read-tag">已学</span>
            </div>
          </article>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { dailyNewsApi } from '@/api'
import { getLocalDateStr } from '@/utils/date'

const todayStr = getLocalDateStr()
const selectedDate = ref(todayStr)
const dates = ref([])
const hotspots = ref([])
const ideology = ref([])
const hasAiKey = ref(false)
const loading = ref(false)
const refreshing = ref(false)

const dateOptions = computed(() => {
  const set = new Set([todayStr, ...dates.value])
  return Array.from(set).sort().reverse()
})

async function loadNews() {
  loading.value = true
  try {
    const res = await dailyNewsApi.list(selectedDate.value)
    hotspots.value = res.hotspots || []
    ideology.value = res.ideology || []
    dates.value = res.dates || []
    hasAiKey.value = !!res.has_ai_key
  } catch (e) {
    ElMessage.error('加载推送失败')
  } finally {
    loading.value = false
  }
}

async function refreshNow() {
  refreshing.value = true
  try {
    selectedDate.value = todayStr
    const res = await dailyNewsApi.refresh(todayStr, true)
    ElMessage.success(`今日推送更新完成，共整理 ${res.count} 条内容`)
    await loadNews()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '更新失败')
  } finally {
    refreshing.value = false
  }
}

async function markRead(item) {
  if (item.is_read === 1) return
  try {
    await dailyNewsApi.markRead(item.id)
    item.is_read = 1
  } catch (e) {}
}

onMounted(loadNews)
</script>

<style scoped>
.news-page {
  max-width: 1320px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.top-bar {
  padding: 15px 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.left-info {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.columns {
  display: grid;
  grid-template-columns: 1.2fr 1fr;
  gap: 18px;
}

@media (max-width: 1024px) {
  .columns {
    grid-template-columns: 1fr;
  }
}

.panel {
  padding: 20px;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.panel-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 600;
}

.count-meta {
  font-size: 12px;
  font-weight: 500;
  color: var(--wb-text-muted);
}

.sub {
  font-size: 12px;
  color: var(--wb-text-muted);
}

.card-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.news-card {
  padding: 16px;
  border-radius: 8px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
}

.news-card.ideology-card {
  border-left: 2px solid var(--wb-primary);
}

.news-card.read {
  opacity: 0.72;
}

.n-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.n-title {
  margin: 0;
  font-size: 14.5px;
  font-weight: 600;
  line-height: 1.45;
  color: var(--wb-text-primary);
}

.n-source {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--wb-text-muted);
}

.n-summary {
  margin: 8px 0;
  font-size: 13px;
  color: var(--wb-text-secondary);
  line-height: 1.65;
}

.n-angle {
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
  font-size: 12.5px;
  line-height: 1.55;
}

.n-foot {
  margin-top: 10px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.n-link {
  font-size: 12.5px;
  color: var(--wb-primary);
  text-decoration: none;
  font-weight: 500;
}

.n-link:hover {
  text-decoration: underline;
}

.read-tag {
  font-size: 12px;
  color: var(--wb-text-muted);
}

.empty-tip {
  padding: 36px 20px;
  text-align: center;
  color: var(--wb-text-muted);
  font-size: 13.5px;
}
</style>
