<template>
  <div class="archive-shell">
    <!-- 顶栏 01–07 归档目录快捷切换条 -->
    <nav class="cat-strip wb-card" aria-label="归档目录快捷切换">
      <button
        v-for="cat in archiveCategories"
        :key="cat.key"
        type="button"
        class="cat-pill"
        :class="{ active: activeCategory === cat.key }"
        @click="switchCategory(cat.key)"
      >
        <span class="cat-code tabular-nums">{{ cat.code }}</span>
        <span class="cat-label">{{ cat.label }}</span>
        <span v-if="cat.localOnly" class="cat-lock-dot" title="含仅本地存储敏感目录"></span>
      </button>
    </nav>

    <div class="archive-page">
    <!-- 左侧子目录树面板 -->
    <aside class="tree-panel wb-card">
      <div class="tree-header">
        <div class="tree-title">{{ categoryTitle }}</div>
        <span class="tree-count">{{ totalFiles }} 份文件</span>
      </div>

      <div class="tree-mode-tabs">
        <button
          class="mode-btn"
          :class="{ active: viewMode === 'browse' }"
          @click="switchToBrowse"
        >
          <el-icon><FolderOpened /></el-icon>
          <span>目录浏览</span>
        </button>
        <button
          class="mode-btn"
          :class="{ active: viewMode === 'recent' }"
          @click="loadRecent"
        >
          <el-icon><Clock /></el-icon>
          <span>最近文件</span>
        </button>
      </div>

      <div class="tree-list">
        <div
          class="tree-node root-node"
          :class="{ active: viewMode === 'browse' && currentPath === activeCategory }"
          @click="openDir(activeCategory)"
        >
          <el-icon><Folder /></el-icon>
          <span class="node-name">全部子目录</span>
        </div>

        <template v-for="node in treeNodes" :key="node.path">
          <div
            class="tree-node"
            :class="{ active: viewMode === 'browse' && currentPath === node.path }"
            @click="openDir(node.path)"
          >
            <el-icon class="node-icon">
              <Lock v-if="node.local_only" class="lock-color" />
              <Folder v-else />
            </el-icon>
            <span class="node-name" :title="node.name">{{ node.name }}</span>
            <span v-if="node.file_count > 0" class="node-badge">{{ node.file_count }}</span>
          </div>

          <div
            v-for="child in node.children"
            :key="child.path"
            class="tree-node child-node"
            :class="{ active: viewMode === 'browse' && currentPath === child.path }"
            @click="openDir(child.path)"
          >
            <el-icon class="node-icon"><Folder /></el-icon>
            <span class="node-name" :title="child.name">{{ child.name }}</span>
            <span v-if="child.file_count > 0" class="node-badge">{{ child.file_count }}</span>
          </div>
        </template>
      </div>
    </aside>

    <!-- 右侧文件管理区 -->
    <section
      class="file-panel wb-card"
      :class="{ 'drag-over': isDragging }"
      @dragover.prevent="onDragOver"
      @dragleave.prevent="onDragLeave"
      @drop.prevent="onDrop"
    >
      <!-- 顶部工具栏 -->
      <div class="toolbar">
        <div class="breadcrumbs">
          <template v-if="viewMode === 'recent'">
            <span class="crumb current">最近修改的文件（全部归档目录）</span>
          </template>
          <template v-else-if="viewMode === 'search'">
            <span class="crumb current">搜索结果：“{{ searchKeyword }}”</span>
            <el-button link type="primary" size="small" @click="clearSearch">返回目录</el-button>
          </template>
          <template v-else>
            <template v-for="(seg, idx) in breadcrumbs" :key="seg.path">
              <span v-if="idx > 0" class="crumb-sep">/</span>
              <span
                class="crumb"
                :class="{ current: idx === breadcrumbs.length - 1 }"
                @click="openDir(seg.path)"
              >
                {{ seg.label }}
              </span>
            </template>
          </template>
        </div>

        <div class="toolbar-actions">
          <el-input
            v-model="searchInput"
            placeholder="搜索文件名（回车）"
            clearable
            size="default"
            class="search-box"
            @keyup.enter="doSearch"
            @clear="clearSearch"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>

          <input
            ref="fileInputRef"
            type="file"
            multiple
            style="display: none"
            @change="onFileInputChange"
          />

          <input
            ref="cameraInputRef"
            type="file"
            accept="image/*"
            capture="environment"
            style="display: none"
            @change="onCameraCapture"
          />

          <el-button
            v-if="viewMode === 'browse'"
            type="primary"
            @click="triggerUpload"
          >
            <el-icon><Upload /></el-icon>
            <span>上传文件</span>
          </el-button>

          <el-button
            v-if="viewMode === 'browse'"
            class="mobile-capture-btn"
            @click="cameraInputRef?.click()"
            title="调用摄像头拍照归档"
          >
            <el-icon><Camera /></el-icon>
            <span>拍照归档</span>
          </el-button>

          <el-button v-if="viewMode === 'browse'" @click="openMkdirDialog">
            <el-icon><FolderAdd /></el-icon>
            <span>新建文件夹</span>
          </el-button>

          <el-button
            v-if="viewMode === 'browse'"
            @click="revealItem(currentPath)"
            title="在 Windows 资源管理器中打开此真实文件夹"
          >
            <el-icon><Monitor /></el-icon>
            <span>打开文件夹</span>
          </el-button>
        </div>
      </div>

      <!-- 敏感目录本地存储保护提示 -->
      <div v-if="viewMode === 'browse' && currentLocalOnly" class="local-only-banner">
        <el-icon><Lock /></el-icon>
        <span>
          <strong>仅本地存储敏感目录：</strong>本目录材料严格保存在你本机硬盘，不得用于内容创作、不得联网、不得发布于任何社群平台。
        </span>
      </div>

      <!-- 目录归档说明 -->
      <div v-if="viewMode === 'browse' && currentDesc" class="desc-banner">
        <el-icon><InfoFilled /></el-icon>
        <span><strong>建议归档内容：</strong>{{ currentDesc }}</span>
      </div>

      <!-- 文件表格 -->
      <div class="table-wrap" v-loading="loading">
        <el-table
          v-if="items.length > 0"
          :data="items"
          style="width: 100%"
          @row-dblclick="handleRowDblClick"
          row-class-name="file-row"
        >
          <el-table-column label="名称" min-width="140">
            <template #default="{ row }">
              <div class="name-cell">
                <el-icon class="file-icon" :style="{ color: getFileColor(row) }" :size="18">
                  <component :is="getFileIcon(row)" />
                </el-icon>
                <div class="name-text-wrap">
                  <div class="file-name">
                    {{ row.name }}
                    <el-tag
                      v-if="row.is_dir && row.local_only"
                      size="small"
                      type="warning"
                      effect="plain"
                      class="mini-lock-tag"
                    >
                      仅本地
                    </el-tag>
                  </div>
                  <div v-if="viewMode !== 'browse'" class="file-subpath">{{ row.path }}</div>
                  <div v-else-if="row.is_dir && row.desc" class="file-subpath">{{ row.desc }}</div>
                </div>
              </div>
            </template>
          </el-table-column>

          <el-table-column label="大小" width="110">
            <template #default="{ row }">
              <span class="muted-text">{{ row.is_dir ? '-' : formatSize(row.size) }}</span>
            </template>
          </el-table-column>

          <el-table-column label="修改时间" width="160">
            <template #default="{ row }">
              <span class="muted-text">{{ row.modified_at }}</span>
            </template>
          </el-table-column>

          <el-table-column label="操作" width="186" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click="openRow(row)">
                {{ row.is_dir ? '进入' : '打开' }}
              </el-button>
              <el-button
                v-if="!row.is_dir"
                link
                type="primary"
                size="small"
                @click="downloadFile(row)"
              >
                下载
              </el-button>
              <el-button link type="primary" size="small" @click="revealItem(row.path)">
                定位
              </el-button>
              <el-button link type="info" size="small" @click="openRenameDialog(row)">
                重命名
              </el-button>
              <el-button link type="danger" size="small" @click="confirmDelete(row)">
                删除
              </el-button>
            </template>
          </el-table-column>
        </el-table>

        <!-- 空目录提示（含拖拽引导） -->
        <div v-else class="empty-box">
          <el-icon :size="44" class="empty-icon"><UploadFilled /></el-icon>
          <div class="empty-title">
            {{ viewMode === 'search' ? '未找到匹配的文件或文件夹' : '当前文件夹暂无文件' }}
          </div>
          <div v-if="viewMode === 'browse'" class="empty-hint">
            直接将 Word / Excel / PDF / 图片拖拽到此区域即可归档，或点击右上角「上传文件」
          </div>
          <el-button v-if="viewMode === 'browse'" type="primary" plain @click="triggerUpload">
            选择文件上传
          </el-button>
        </div>
      </div>

      <!-- 拖拽上传高亮浮层 -->
      <div v-if="isDragging && viewMode === 'browse'" class="drag-overlay">
        <el-icon :size="48"><UploadFilled /></el-icon>
        <div>松开鼠标，立即上传到「{{ currentPath || '归档资料' }}」</div>
      </div>
    </section>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { archiveApi } from '@/api'

const route = useRoute()
const router = useRouter()

const archiveCategories = [
  { code: '01', key: '01-常规工作材料归档', label: '常规材料', localOnly: true },
  { code: '02', key: '02-素质能力与学习晋升', label: '素质晋升' },
  { code: '03', key: '03-数据分析', label: '数据分析', localOnly: true },
  { code: '04', key: '04-小红书运营', label: '小红书' },
  { code: '05', key: '05-内容创作', label: '公众号' },
  { code: '06', key: '06-教学辅助', label: '教学辅助' },
  { code: '07', key: '07-模板库', label: '模板库' }
]

function switchCategory(key) {
  if (activeCategory.value === key) return
  router.push('/archive/' + encodeURIComponent(key))
}

const loading = ref(false)
const treeNodes = ref([])
const totalFiles = ref(0)
const currentPath = ref('')
const currentLocalOnly = ref(false)
const currentDesc = ref('')
const items = ref([])
const viewMode = ref('browse') // browse | search | recent
const searchInput = ref('')
const searchKeyword = ref('')
const isDragging = ref(false)
const fileInputRef = ref(null)
const cameraInputRef = ref(null)

const activeCategory = computed(() => {
  return decodeURIComponent(route.params.category || '01-常规工作材料归档')
})

const categoryTitle = computed(() => {
  return activeCategory.value.replace(/^\d+-/, '')
})

const breadcrumbs = computed(() => {
  if (!currentPath.value) return [{ label: '归档资料', path: '' }]
  const parts = currentPath.value.split('/')
  const list = []
  let acc = ''
  for (const p of parts) {
    acc = acc ? `${acc}/${p}` : p
    list.push({ label: p, path: acc })
  }
  return list
})

async function loadTree() {
  try {
    const res = await archiveApi.tree(activeCategory.value)
    treeNodes.value = res.data || []
    totalFiles.value = res.total_files || 0
  } catch (e) {
    ElMessage.error('加载目录树失败')
  }
}

async function openDir(path) {
  viewMode.value = 'browse'
  loading.value = true
  try {
    const res = await archiveApi.list(path)
    currentPath.value = res.path
    currentLocalOnly.value = res.local_only
    currentDesc.value = res.desc
    items.value = res.items || []
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '读取目录失败')
  } finally {
    loading.value = false
  }
}

function switchToBrowse() {
  openDir(currentPath.value || activeCategory.value)
}

async function loadRecent() {
  viewMode.value = 'recent'
  loading.value = true
  try {
    items.value = await archiveApi.recent(25)
  } catch (e) {
    ElMessage.error('获取最近文件失败')
  } finally {
    loading.value = false
  }
}

async function doSearch() {
  const q = searchInput.value.trim()
  if (!q) {
    clearSearch()
    return
  }
  viewMode.value = 'search'
  searchKeyword.value = q
  loading.value = true
  try {
    items.value = await archiveApi.search(q, '')
  } catch (e) {
    ElMessage.error('搜索失败')
  } finally {
    loading.value = false
  }
}

function clearSearch() {
  searchInput.value = ''
  searchKeyword.value = ''
  openDir(currentPath.value || activeCategory.value)
}

function triggerUpload() {
  fileInputRef.value?.click()
}

async function doUpload(fileList) {
  if (!fileList || fileList.length === 0) return
  loading.value = true
  try {
    await archiveApi.upload(currentPath.value, fileList)
    ElMessage.success(`成功归档 ${fileList.length} 个文件`)
    await Promise.all([openDir(currentPath.value), loadTree()])
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '上传失败')
  } finally {
    loading.value = false
  }
}

function onFileInputChange(e) {
  const files = Array.from(e.target.files || [])
  e.target.value = ''
  doUpload(files)
}

function onCameraCapture(e) {
  const rawFiles = Array.from(e.target.files || [])
  e.target.value = ''
  if (!rawFiles.length) return
  const pad = (n) => String(n).padStart(2, '0')
  const now = new Date()
  const ts = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}_${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`
  const renamed = rawFiles.map((f, idx) => {
    const ext = (f.name && f.name.includes('.')) ? f.name.slice(f.name.lastIndexOf('.')) : '.jpg'
    return new File([f], `手机拍照_${ts}${idx ? '_' + idx : ''}${ext}`, { type: f.type || 'image/jpeg' })
  })
  doUpload(renamed)
}

function onDragOver() {
  if (viewMode.value === 'browse') {
    isDragging.value = true
  }
}

function onDragLeave(e) {
  if (e.currentTarget.contains(e.relatedTarget)) return
  isDragging.value = false
}

function onDrop(e) {
  isDragging.value = false
  if (viewMode.value !== 'browse') return
  const files = Array.from(e.dataTransfer?.files || [])
  doUpload(files)
}

async function openMkdirDialog() {
  try {
    const { value } = await ElMessageBox.prompt('请输入新文件夹名称', '新建文件夹', {
      confirmButtonText: '创建',
      cancelButtonText: '取消',
      inputPlaceholder: '例如：2026年春季学期'
    })
    if (!value?.trim()) return
    await archiveApi.mkdir(currentPath.value, value.trim())
    ElMessage.success('文件夹已创建')
    await Promise.all([openDir(currentPath.value), loadTree()])
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') {
      ElMessage.error(e?.response?.data?.detail || '创建失败')
    }
  }
}

async function openRenameDialog(row) {
  try {
    const { value } = await ElMessageBox.prompt('请输入新名称', '重命名', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputValue: row.name
    })
    if (!value?.trim() || value.trim() === row.name) return
    await archiveApi.rename(row.path, value.trim())
    ElMessage.success('重命名成功')
    if (viewMode.value === 'browse') {
      await Promise.all([openDir(currentPath.value), loadTree()])
    } else if (viewMode.value === 'recent') {
      await loadRecent()
    } else {
      await doSearch()
    }
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') {
      ElMessage.error(e?.response?.data?.detail || '重命名失败')
    }
  }
}

async function confirmDelete(row) {
  const tip = row.is_dir
    ? `确定要删除文件夹「${row.name}」及其内部全部文件吗？此操作将直接从硬盘删除且不可恢复。`
    : `确定要删除文件「${row.name}」吗？`
  try {
    await ElMessageBox.confirm(tip, '删除确认', {
      type: 'warning',
      confirmButtonText: '确认删除',
      cancelButtonText: '取消'
    })
    await archiveApi.remove(row.path)
    ElMessage.success('已删除')
    if (viewMode.value === 'browse') {
      await Promise.all([openDir(currentPath.value), loadTree()])
    } else if (viewMode.value === 'recent') {
      await loadRecent()
    } else {
      await doSearch()
    }
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') {
      ElMessage.error(e?.response?.data?.detail || '删除失败')
    }
  }
}

async function openRow(row) {
  if (row.is_dir) {
    openDir(row.path)
    return
  }
  try {
    await archiveApi.open(row.path)
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '无法打开文件')
  }
}

function handleRowDblClick(row) {
  openRow(row)
}

async function revealItem(path) {
  try {
    await archiveApi.reveal(path)
  } catch (e) {
    ElMessage.error('无法打开资源管理器')
  }
}

function downloadFile(row) {
  window.open(archiveApi.downloadUrl(row.path), '_blank')
}

function formatSize(bytes) {
  if (!bytes) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`
}

function getFileIcon(row) {
  if (row.is_dir) return row.local_only ? 'Lock' : 'Folder'
  const ext = row.ext
  if (['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg'].includes(ext)) return 'Picture'
  if (['mp4', 'mov', 'avi', 'mkv'].includes(ext)) return 'VideoCamera'
  if (['xls', 'xlsx', 'csv'].includes(ext)) return 'Grid'
  return 'Document'
}

function getFileColor(row) {
  if (row.is_dir) return row.local_only ? 'var(--wb-text-primary)' : 'var(--wb-text-secondary)'
  const ext = row.ext
  if (['doc', 'docx', 'xls', 'xlsx', 'csv', 'ppt', 'pptx', 'pdf'].includes(ext)) {
    return 'var(--wb-text-primary)'
  }
  return 'var(--wb-text-muted)'
}

async function initCategory() {
  await loadTree()
  await openDir(activeCategory.value)
}

watch(activeCategory, () => {
  initCategory()
})

onMounted(() => {
  initCategory()
})
</script>

<style scoped>
.archive-shell {
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: calc(100vh - 148px);
  min-height: 520px;
}

.cat-strip {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  padding: 6px 8px;
  flex-shrink: 0;
}

.cat-pill {
  height: 29px;
  padding: 0 9px;
  border-radius: 7px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--wb-text-secondary);
  font-size: 12.5px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  white-space: nowrap;
  cursor: pointer;
  flex-shrink: 0;
  transition: background-color var(--wb-dur-fast) var(--wb-ease),
              border-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease);
}

.cat-pill:hover {
  background: var(--wb-bg-soft);
  color: var(--wb-text-primary);
}

.cat-pill.active {
  background: var(--wb-primary-soft);
  border-color: var(--wb-primary);
  color: var(--wb-primary);
  font-weight: 500;
}

.cat-code {
  font-family: var(--wb-font-mono);
  font-size: 11px;
  color: var(--wb-text-muted);
}

.cat-pill.active .cat-code {
  color: var(--wb-primary);
}

.cat-lock-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--wb-semantic-warn);
  opacity: 0.78;
}

.archive-page {
  display: flex;
  gap: 16px;
  flex: 1;
  min-height: 0;
}

.tree-panel {
  width: 204px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  padding: 14px 12px;
  overflow: hidden;
}

.tree-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 4px 12px;
  border-bottom: 1px solid var(--wb-border);
}

.tree-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--wb-text-primary);
}

.tree-count {
  font-size: 11.5px;
  color: var(--wb-text-muted);
}

.tree-mode-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
  margin: 12px 0;
}

.mode-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 32px;
  padding: 0 8px;
  border-radius: 8px;
  border: 1px solid var(--wb-border);
  background: var(--wb-bg-soft);
  color: var(--wb-text-secondary);
  font-size: 12.5px;
  cursor: pointer;
  transition: background-color var(--wb-dur-fast) var(--wb-ease),
              border-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease);
}

.mode-btn.active {
  background: var(--wb-primary-soft);
  border-color: var(--wb-primary);
  color: var(--wb-primary);
  font-weight: 600;
}

.tree-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.tree-node {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 8px;
  font-size: 13px;
  color: var(--wb-text-secondary);
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.tree-node:hover {
  background: var(--wb-bg-soft);
  color: var(--wb-text-primary);
}

.tree-node.active {
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
  font-weight: 600;
}

.tree-node.child-node {
  padding-left: 26px;
  font-size: 12.5px;
}

.node-icon {
  flex-shrink: 0;
}

.lock-color {
  color: var(--wb-text-primary);
}

.node-name {
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.node-badge {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 99px;
  background: var(--wb-bg-card);
  border: 1px solid var(--wb-border);
  color: var(--wb-text-muted);
}

.file-panel {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  padding: 18px 20px;
  position: relative;
  overflow: hidden;
}

.file-panel.drag-over {
  border-color: var(--wb-primary);
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--wb-border);
}

.breadcrumbs {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 13.5px;
}

.crumb {
  color: var(--wb-text-secondary);
  cursor: pointer;
}

.crumb:hover {
  color: var(--wb-primary);
}

.crumb.current {
  color: var(--wb-text-primary);
  font-weight: 600;
  cursor: default;
}

.crumb-sep {
  color: var(--wb-border-strong);
}

.toolbar-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.search-box {
  width: 210px;
}

@media (min-width: 769px) {
  .mobile-capture-btn {
    display: none;
  }
}

.local-only-banner {
  margin-top: 12px;
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border-strong);
  color: var(--wb-text-primary);
  font-size: 12.5px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.desc-banner {
  margin-top: 10px;
  padding: 9px 14px;
  border-radius: 10px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
  color: var(--wb-text-secondary);
  font-size: 12.5px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.table-wrap {
  flex: 1;
  overflow-y: auto;
  margin-top: 12px;
}

.name-cell {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
}

.file-icon {
  flex-shrink: 0;
}

.name-text-wrap {
  min-width: 0;
}

.file-name {
  font-size: 13.5px;
  font-weight: 500;
  color: var(--wb-text-primary);
  display: flex;
  align-items: center;
  gap: 6px;
}

.mini-lock-tag {
  height: 18px;
  padding: 0 5px;
  font-size: 10px;
}

.file-subpath {
  font-size: 11.5px;
  color: var(--wb-text-muted);
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 420px;
}

.muted-text {
  font-size: 12.5px;
  color: var(--wb-text-muted);
}

.empty-box {
  height: 100%;
  min-height: 280px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: var(--wb-text-muted);
  text-align: center;
}

.empty-icon {
  color: var(--wb-border-strong);
}

.empty-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--wb-text-secondary);
}

.empty-hint {
  font-size: 12.5px;
  max-width: 380px;
  line-height: 1.6;
  margin-bottom: 6px;
}

.drag-overlay {
  position: absolute;
  inset: 12px;
  border-radius: 14px;
  border: 2px dashed var(--wb-primary);
  background: var(--wb-bg-overlay);
  backdrop-filter: blur(14px);
  color: var(--wb-primary);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  font-size: 15px;
  font-weight: 600;
  z-index: 20;
  pointer-events: none;
}

@media (max-width: 768px) {
  .archive-shell {
    height: auto;
    min-height: 0;
  }

  .archive-page {
    flex-direction: column;
    height: auto;
    min-height: 0;
  }

  .tree-panel {
    width: 100%;
    max-height: 220px;
  }

  .file-panel {
    min-height: 360px;
    padding: 14px;
  }

  .search-box {
    width: 100%;
  }
}
</style>
