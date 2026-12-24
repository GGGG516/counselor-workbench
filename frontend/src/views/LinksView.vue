<template>
  <div class="links-page">
    <section class="top-bar wb-card">
      <div class="top-left">
        <el-input
          v-model="searchQ"
          placeholder="搜索常用网站、ima 知识库、学校系统..."
          clearable
          style="width: 340px"
        >
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
      </div>
      <el-button type="primary" @click="openDialog(null)">
        <el-icon><Plus /></el-icon>
        <span>添加常用链接</span>
      </el-button>
    </section>

    <div v-for="group in groupedLinks" :key="group.category" class="group-section">
      <div class="group-title">{{ group.category }}</div>
      <div class="cards-grid">
        <div
          v-for="item in group.items"
          :key="item.id"
          class="link-card wb-card"
          @click="openUrl(item.url)"
        >
          <div class="card-top">
            <div class="link-icon">
              <el-icon :size="20"><component :is="item.icon || 'Link'" /></el-icon>
            </div>
            <div class="card-ops" @click.stop>
              <el-button link size="small" @click="openDialog(item)">编辑</el-button>
              <el-button link type="danger" size="small" @click="removeItem(item)">删除</el-button>
            </div>
          </div>
          <div class="link-title">{{ item.title }}</div>
          <div class="link-desc">{{ item.description || item.url }}</div>
          <div class="link-url">{{ item.url }}</div>
        </div>
      </div>
    </div>

    <div v-if="groupedLinks.length === 0" class="wb-card empty-box">
      没有找到匹配的链接，点击右上角「添加常用链接」即可加入你的 ima 知识库、Skill 或学校系统。
    </div>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑链接' : '添加常用链接'" width="500px">
      <el-form :model="form" label-width="88px">
        <el-form-item label="分类" required>
          <el-select
            v-model="form.category"
            filterable
            allow-create
            default-first-option
            placeholder="选择或输入新分类"
            style="width: 100%"
          >
            <el-option v-for="c in presetCategories" :key="c" :label="c" :value="c" />
          </el-select>
        </el-form-item>
        <el-form-item label="名称" required>
          <el-input v-model="form.title" placeholder="例如：ima 个人知识库 / 校学工系统" />
        </el-form-item>
        <el-form-item label="网址" required>
          <el-input v-model="form.url" placeholder="https://..." />
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="form.description" placeholder="一句话说明用途" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="图标">
              <el-select v-model="form.icon" style="width: 100%">
                <el-option v-for="ic in iconOptions" :key="ic" :label="ic" :value="ic" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="排序权重">
              <el-input-number v-model="form.sort_order" :min="1" :max="999" style="width: 100%" />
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
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { linksApi } from '@/api'

const items = ref([])
const searchQ = ref('')
const dialogVisible = ref(false)
const editingId = ref(null)

const presetCategories = ['知识库与AI', '校内办公', '思政与政策', '自媒体运营', '效率与技能']
const iconOptions = ['Link', 'Collection', 'Reading', 'School', 'Guide', 'Promotion', 'ChatDotSquare', 'Briefcase', 'Star', 'Cpu']

const defaultForm = () => ({
  category: '知识库与AI', title: '', url: '', description: '', icon: 'Link', sort_order: 50
})
const form = ref(defaultForm())

const groupedLinks = computed(() => {
  const q = searchQ.value.trim().toLowerCase()
  const filtered = q
    ? items.value.filter(
        (x) =>
          x.title.toLowerCase().includes(q) ||
          (x.description || '').toLowerCase().includes(q) ||
          (x.category || '').toLowerCase().includes(q)
      )
    : items.value

  const map = new Map()
  for (const x of filtered) {
    const c = x.category || '常用工具'
    if (!map.has(c)) map.set(c, [])
    map.get(c).push(x)
  }
  return Array.from(map.entries()).map(([category, list]) => ({ category, items: list }))
})

async function loadLinks() {
  try {
    const res = await linksApi.list()
    items.value = res.items || []
  } catch (e) {
    ElMessage.error('加载链接失败')
  }
}

function normalizeUrl(raw) {
  const trimmed = String(raw || '').trim()
  if (!trimmed) return ''
  if (/^[a-zA-Z][a-zA-Z\d+\-.]*:/.test(trimmed)) return trimmed
  return `https://${trimmed}`
}

function openUrl(url) {
  const target = normalizeUrl(url)
  if (!target) return
  window.open(target, '_blank', 'noopener,noreferrer')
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
  if (!form.value.title.trim() || !form.value.url.trim()) {
    ElMessage.warning('请填写名称和网址')
    return
  }
  form.value.url = normalizeUrl(form.value.url)
  try {
    if (editingId.value) {
      await linksApi.update(editingId.value, form.value)
      ElMessage.success('链接已更新')
    } else {
      await linksApi.create(form.value)
      ElMessage.success('已添加链接')
    }
    dialogVisible.value = false
    loadLinks()
  } catch (e) {
    ElMessage.error('保存失败')
  }
}

async function removeItem(row) {
  try {
    await ElMessageBox.confirm(`确定删除快捷入口「${row.title}」吗？`, '删除确认', {
      type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消'
    })
    await linksApi.remove(row.id)
    ElMessage.success('已删除')
    loadLinks()
  } catch (e) {}
}

onMounted(loadLinks)
</script>

<style scoped>
.links-page {
  max-width: 1260px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.top-bar {
  padding: 16px 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.group-title {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--wb-text-primary);
  margin-bottom: 12px;
  padding-left: 4px;
}

.cards-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

@media (max-width: 1120px) {
  .cards-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.link-card {
  padding: 16px 20px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  transition: border-color var(--wb-dur-fast) var(--wb-ease),
              background-color var(--wb-dur-fast) var(--wb-ease);
}

.link-card:hover {
  border-color: var(--wb-primary);
  background: var(--wb-bg-soft);
}

.card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.link-icon {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
  color: var(--wb-text-secondary);
  display: flex;
  align-items: center;
  justify-content: center;
}

.link-card:hover .link-icon {
  color: var(--wb-primary);
  border-color: var(--wb-primary);
}

.link-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--wb-text-primary);
}

.link-desc {
  margin-top: 6px;
  font-size: 12.5px;
  color: var(--wb-text-secondary);
  line-height: 1.5;
  flex: 1;
}

.link-url {
  margin-top: 10px;
  font-size: 11px;
  color: var(--wb-text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.empty-box {
  padding: 40px;
  text-align: center;
  color: var(--wb-text-muted);
}
</style>
