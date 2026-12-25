<template>
  <el-drawer
    :model-value="modelValue"
    direction="btt"
    size="88%"
    :with-header="false"
    :append-to-body="true"
    class="ai-sheet-drawer"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div
      class="ai-shell"
      :class="{ dragging: isDragging }"
      @dragenter.prevent="onDragEnter"
      @dragover.prevent="isDragging = true"
      @dragleave.prevent="onDragLeave"
      @drop.prevent="onDropFiles"
    >
      <!-- 拖拽上传提示遮罩 -->
      <div v-if="isDragging" class="drop-overlay">
        <div class="drop-box">
          <el-icon :size="26"><UploadFilled /></el-icon>
          <div class="drop-title">松开鼠标即可上传文件或照片</div>
          <div class="drop-sub">支持任意 Excel (.xlsx/.csv)、Word (.docx)、文本及截图</div>
        </div>
      </div>

      <!-- 顶部极简导航栏 -->
      <header class="ai-header">
        <div class="ai-header-left">
          <el-popover
            v-model:visible="historyVisible"
            placement="bottom-start"
            :width="290"
            trigger="click"
          >
            <template #reference>
              <button class="ai-icon-btn" title="历史会话" @click="loadSessions">
                <el-icon :size="16"><Clock /></el-icon>
                <span class="ai-btn-text">历史</span>
              </button>
            </template>
            <div class="session-pop">
              <div class="session-pop-head">
                <span>近期对话</span>
                <button class="session-new-link" @click="startNewChat">新对话</button>
              </div>
              <div v-if="!sessions.length" class="session-empty">暂无历史对话</div>
              <div v-else class="session-list">
                <div
                  v-for="s in sessions"
                  :key="s.id"
                  class="session-item"
                  :class="{ active: currentSessionId === s.id }"
                  @click="selectSession(s.id)"
                >
                  <div class="session-title">{{ s.title || '新对话' }}</div>
                  <button
                    class="session-del"
                    title="删除会话"
                    @click.stop="removeSession(s.id)"
                  >
                    <el-icon :size="13"><Delete /></el-icon>
                  </button>
                </div>
              </div>
            </div>
          </el-popover>

          <button class="ai-icon-btn" title="开启新对话" @click="startNewChat">
            <el-icon :size="16"><EditPen /></el-icon>
            <span class="ai-btn-text">新对话</span>
          </button>
        </div>

        <div class="ai-header-center">
          <span class="ai-title">AI 助手</span>
          <span class="ai-model-tag tabular-nums">
            {{ statusInfo.has_ai_key ? statusInfo.model : '本地表格导入可用 · 未配 Key' }}
          </span>
        </div>

        <div class="ai-header-right">
          <button class="ai-icon-btn" title="模型与看图设置" @click="goSettings">
            <el-icon :size="16"><Setting /></el-icon>
          </button>
          <button class="ai-icon-btn" title="关闭 (Esc)" @click="$emit('update:modelValue', false)">
            <el-icon :size="16"><Close /></el-icon>
          </button>
        </div>
      </header>

      <!-- 对话主体滚动区（仿 DeepSeek 居中留白阅读列） -->
      <div ref="scrollAreaRef" class="ai-body">
        <div class="ai-column">
          <!-- 未配置 Key 的温和提示条 -->
          <div v-if="statusLoaded && !statusInfo.has_ai_key" class="ai-setup-banner">
            <div class="ai-setup-text">
              <div class="ai-setup-title">尚未配置大模型 API Key（已可直接拖入 Excel 离线智能映射导入）</div>
              <div class="ai-setup-desc">配置 DeepSeek / 通义千问 / 智谱 GLM 后，可开启自然语言整理谈话与看图识别。</div>
            </div>
            <el-button type="primary" size="small" @click="goSettings">前往配置</el-button>
          </div>

          <!-- 空状态：极简开场 -->
          <div v-if="!messages.length && !sending" class="ai-empty">
            <div class="ai-mark" aria-hidden="true">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
                <rect x="3" y="4" width="18" height="14" rx="4" stroke="currentColor" stroke-width="1.8" />
                <path d="M8 9.5H16M8 13H13" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
                <path d="M9 18L7.5 21L12.5 18" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </div>
            <h2 class="ai-empty-title">今天想整理什么信息？</h2>
            <p class="ai-empty-sub">
              直接拖入任意学院 Excel 表格一键映射导入，或口述谈话、粘贴截图生成确认入库卡片
            </p>

            <div class="ai-quick-chips">
              <button class="quick-chip primary-chip" @click="triggerFilePick">
                传 Excel / Word 一键导入
              </button>
              <button class="quick-chip" @click="usePrompt('今天和学生面谈了一次，他最近情绪有点低落，作业和睡眠不太稳定，帮我整理成谈心谈话记录。', false)">
                记一次谈心谈话
              </button>
              <button class="quick-chip" @click="triggerImagePick">
                传照片 / 截图整理
              </button>
              <button class="quick-chip" @click="usePrompt('帮我梳理一下当前需要重点复谈的学生和未完成的待办事项。', true)">
                查重点复谈与待办
              </button>
            </div>
          </div>

          <!-- 对话流 -->
          <div v-else class="ai-feed">
            <div
              v-for="(msg, idx) in messages"
              :key="msg.id || `tmp-${idx}`"
              class="msg-row"
              :class="msg.role"
            >
              <!-- 用户消息 -->
              <template v-if="msg.role === 'user'">
                <div class="user-bubble">
                  <div v-if="msg.files && msg.files.length" class="msg-files">
                    <div v-for="(f, fi) in msg.files" :key="fi" class="msg-file-pill">
                      <el-icon :size="14"><Document /></el-icon>
                      <span class="msg-file-name">{{ f.filename }}</span>
                      <span v-if="f.file_kind === 'table'" class="msg-file-meta tabular-nums">{{ f.row_count }}行</span>
                    </div>
                  </div>
                  <div v-if="msg.images && msg.images.length" class="msg-images">
                    <img
                      v-for="(img, i) in msg.images"
                      :key="i"
                      :src="img"
                      class="msg-thumb"
                      alt="上传图片"
                      @click="previewImageUrl = img"
                    />
                  </div>
                  <div v-if="msg.content" class="msg-text">{{ msg.content }}</div>
                </div>
              </template>

              <!-- 助手消息 -->
              <template v-else>
                <div class="assistant-block">
                  <div class="assistant-avatar" aria-hidden="true">AI</div>
                  <div class="assistant-main">
                    <div class="assistant-text">{{ msg.content }}</div>
                    <div v-if="msg.masked_notice" class="masked-note">
                      <el-icon :size="12"><Lock /></el-icon>
                      <span>{{ msg.masked_notice }}</span>
                    </div>

                    <!-- 结构化待确认入库卡片 -->
                    <div v-if="msg.actions && msg.actions.length" class="action-cards">
                      <div
                        v-for="card in msg.actions"
                        :key="card.action_id"
                        class="action-card"
                        :class="card.status"
                      >
                        <div class="ac-head">
                          <span class="ac-badge">{{ actionTypeLabel(card.type, card.data) }}</span>
                          <span class="ac-status" :class="card.status">
                            {{ card.status === 'confirmed' ? '已入库' : card.status === 'dismissed' ? '已忽略' : '待核对入库' }}
                          </span>
                        </div>

                        <!-- 已入库摘要 -->
                        <div v-if="card.status === 'confirmed'" class="ac-done-line">
                          <el-icon :size="14"><CircleCheck /></el-icon>
                          <span>{{ card.result_summary || '已写入本地工作台数据库' }}</span>
                        </div>

                        <!-- 已忽略 -->
                        <div v-else-if="card.status === 'dismissed'" class="ac-muted-line">
                          已忽略此条建议，未修改本地数据
                        </div>

                        <!-- 可编辑表单：批量一键导入任意 Excel/CSV/Word 表格 -->
                        <div v-else-if="card.type === 'bulk_import'" class="ac-form">
                          <div class="bulk-top-bar">
                            <div class="bulk-file-info">
                              <el-icon :size="15"><Document /></el-icon>
                              <strong>{{ card.data.filename }}</strong>
                              <span class="bulk-meta tabular-nums">
                                {{ card.data.sheet_name ? card.data.sheet_name + ' · ' : '' }}共 {{ card.data.row_count }} 行
                              </span>
                            </div>
                            <div class="bulk-target-pick">
                              <span>导入到</span>
                              <el-select
                                v-model="card.data.target_table"
                                size="small"
                                style="width: 148px"
                                @change="onBulkTargetChange(card, $event)"
                              >
                                <el-option
                                  v-for="(sc, key) in schemas"
                                  :key="key"
                                  :value="key"
                                  :label="sc.label"
                                />
                              </el-select>
                            </div>
                          </div>

                          <!-- 若自动提取出默认补充字段（如文件名中的班级） -->
                          <div v-if="card.data.default_values && Object.keys(card.data.default_values).length" class="bulk-defaults">
                            <span class="bulk-def-label">自动补充默认值：</span>
                            <div v-for="(dv, dk) in card.data.default_values" :key="dk" class="bulk-def-item">
                              <span>{{ fieldLabelOf(card.data.target_table, dk) }}</span>
                              <el-input v-model="card.data.default_values[dk]" size="small" style="width: 140px" />
                            </div>
                          </div>

                          <!-- 逐列智能映射核对区 -->
                          <div class="map-header-row">
                            <span>原表格列名（附首行样例）</span>
                            <span>映射至工作台字段（已选 {{ countMappedCols(card) }}/{{ (card.data.headers || []).length }} 列）</span>
                          </div>
                          <div class="map-grid">
                            <div
                              v-for="(colName, cIdx) in (card.data.headers || [])"
                              :key="colName"
                              class="map-row"
                              :class="{ mapped: Boolean(card.data.column_mapping?.[colName]) }"
                            >
                              <div class="map-src">
                                <div class="map-col-name" :title="colName">{{ colName }}</div>
                                <div class="map-col-sample" :title="sampleCellOf(card, cIdx)">
                                  {{ sampleCellOf(card, cIdx) || '（首行为空）' }}
                                </div>
                              </div>
                              <span class="map-arrow">→</span>
                              <el-select
                                v-model="card.data.column_mapping[colName]"
                                size="small"
                                style="width: 156px; flex-shrink: 0"
                                placeholder="忽略此列"
                              >
                                <el-option value="" label="忽略此列" />
                                <el-option
                                  v-for="f in (schemas[card.data.target_table]?.fields || [])"
                                  :key="f.key"
                                  :value="f.key"
                                  :label="f.label"
                                />
                              </el-select>
                            </div>
                          </div>

                          <!-- 映射结果前 3 行即时预览 -->
                          <div v-if="mappedPreviewCols(card).length && (card.data.sample_rows || []).length" class="preview-wrap">
                            <div class="preview-title">导入效果预览（前 {{ card.data.sample_rows.length }} 行）</div>
                            <div class="preview-scroll">
                              <table class="preview-table">
                                <thead>
                                  <tr>
                                    <th v-for="col in mappedPreviewCols(card)" :key="col.src">{{ col.label }}</th>
                                  </tr>
                                </thead>
                                <tbody>
                                  <tr v-for="(srow, rIdx) in card.data.sample_rows" :key="rIdx">
                                    <td v-for="col in mappedPreviewCols(card)" :key="col.src">
                                      {{ srow[col.idx] || '-' }}
                                    </td>
                                  </tr>
                                </tbody>
                              </table>
                            </div>
                          </div>

                          <div class="ac-foot">
                            <el-button size="small" @click="dismissCard(msg.id, card)">忽略</el-button>
                            <el-button
                              type="primary"
                              size="small"
                              :loading="confirmingId === card.action_id"
                              @click="confirmCard(msg.id, card)"
                            >
                              确认一键导入全部 {{ card.data.row_count }} 条
                            </el-button>
                          </div>
                        </div>

                        <!-- 可编辑表单：新建谈心谈话 -->
                        <div v-else-if="card.type === 'create_talk'" class="ac-form">
                          <div v-if="card.candidates && card.candidates.length > 1" class="cand-bar">
                            <span class="cand-label">匹配到多位学生，请点选：</span>
                            <button
                              v-for="c in card.candidates"
                              :key="c.id"
                              class="cand-pill"
                              :class="{ active: card.data.student_id === c.id }"
                              @click="pickCandidate(card, c)"
                            >
                              {{ c.name }}（{{ c.class_name || c.student_no }}）
                            </button>
                          </div>

                          <div class="ac-grid-2">
                            <label class="ac-field">
                              <span>谈话学生</span>
                              <el-select
                                v-model="card.data.student_id"
                                filterable
                                placeholder="请选择在籍学生"
                                size="small"
                                style="width: 100%"
                                @change="onSelectStudentForCard(card, $event)"
                              >
                                <el-option
                                  v-for="s in allStudents"
                                  :key="s.id"
                                  :value="s.id"
                                  :label="`${s.name} · ${s.student_no}${s.class_name ? ' (' + s.class_name + ')' : ''}`"
                                />
                              </el-select>
                            </label>
                            <label class="ac-field">
                              <span>谈话日期</span>
                              <el-input v-model="card.data.talk_date" size="small" placeholder="YYYY-MM-DD" />
                            </label>
                            <label class="ac-field">
                              <span>谈话方式</span>
                              <el-select v-model="card.data.method" size="small" style="width: 100%">
                                <el-option value="面谈" label="面谈" />
                                <el-option value="宿舍走访" label="宿舍走访" />
                                <el-option value="电话" label="电话" />
                                <el-option value="微信" label="微信" />
                                <el-option value="家长沟通" label="家长沟通" />
                              </el-select>
                            </label>
                            <label class="ac-field">
                              <span>风险评估</span>
                              <el-select v-model="card.data.risk_level" size="small" style="width: 100%">
                                <el-option value="normal" label="正常" />
                                <el-option value="watch" label="关注" />
                                <el-option value="key" label="重点" />
                                <el-option value="high" label="高危" />
                              </el-select>
                            </label>
                          </div>

                          <div class="ac-grid-2">
                            <label class="ac-field">
                              <span>谈话主题</span>
                              <el-input v-model="card.data.topic" size="small" placeholder="简明谈话主题" />
                            </label>
                            <label class="ac-field">
                              <span>计划复谈日期</span>
                              <el-input v-model="card.data.next_talk_date" size="small" placeholder="留空按风险周期自动算" />
                            </label>
                          </div>

                          <label class="ac-field">
                            <span>谈话要点与学生情况</span>
                            <el-input v-model="card.data.content" type="textarea" :rows="3" size="small" />
                          </label>
                          <label class="ac-field">
                            <span>后续跟进措施</span>
                            <el-input v-model="card.data.follow_up" size="small" placeholder="选填" />
                          </label>

                          <div class="ac-foot">
                            <el-button size="small" @click="dismissCard(msg.id, card)">忽略</el-button>
                            <el-button
                              type="primary"
                              size="small"
                              :loading="confirmingId === card.action_id"
                              @click="confirmCard(msg.id, card)"
                            >
                              确认写入谈心记录
                            </el-button>
                          </div>
                        </div>

                        <!-- 可编辑表单：新建待办提醒 -->
                        <div v-else-if="card.type === 'create_reminder'" class="ac-form">
                          <label class="ac-field">
                            <span>待办标题</span>
                            <el-input v-model="card.data.title" size="small" />
                          </label>
                          <div class="ac-grid-2">
                            <label class="ac-field">
                              <span>提醒时间</span>
                              <el-input v-model="card.data.remind_at" size="small" placeholder="YYYY-MM-DD HH:MM" />
                            </label>
                            <label class="ac-field">
                              <span>优先级</span>
                              <el-select v-model="card.data.priority" size="small" style="width: 100%">
                                <el-option value="normal" label="普通" />
                                <el-option value="high" label="重要" />
                                <el-option value="low" label="一般" />
                              </el-select>
                            </label>
                          </div>
                          <label class="ac-field">
                            <span>补充说明</span>
                            <el-input v-model="card.data.content" type="textarea" :rows="2" size="small" />
                          </label>
                          <div class="ac-foot">
                            <el-button size="small" @click="dismissCard(msg.id, card)">忽略</el-button>
                            <el-button
                              type="primary"
                              size="small"
                              :loading="confirmingId === card.action_id"
                              @click="confirmCard(msg.id, card)"
                            >
                              确认新建待办
                            </el-button>
                          </div>
                        </div>

                        <!-- 可编辑表单：更新/新增学生档案 -->
                        <div v-else-if="card.type === 'upsert_student'" class="ac-form">
                          <div class="ac-grid-2">
                            <label class="ac-field">
                              <span>姓名</span>
                              <el-input v-model="card.data.name" size="small" />
                            </label>
                            <label class="ac-field">
                              <span>学号</span>
                              <el-input v-model="card.data.student_no" size="small" />
                            </label>
                            <label class="ac-field">
                              <span>班级</span>
                              <el-input v-model="card.data.class_name" size="small" />
                            </label>
                            <label class="ac-field">
                              <span>宿舍</span>
                              <el-input v-model="card.data.dorm" size="small" />
                            </label>
                            <label class="ac-field">
                              <span>联系电话</span>
                              <el-input v-model="card.data.phone" size="small" />
                            </label>
                            <label class="ac-field">
                              <span>风险等级</span>
                              <el-select v-model="card.data.risk_level" size="small" clearable style="width: 100%" placeholder="保持不变">
                                <el-option value="normal" label="正常" />
                                <el-option value="watch" label="关注" />
                                <el-option value="key" label="重点" />
                                <el-option value="high" label="高危" />
                              </el-select>
                            </label>
                          </div>
                          <label class="ac-field">
                            <span>补充备注</span>
                            <el-input v-model="card.data.notes" type="textarea" :rows="2" size="small" />
                          </label>
                          <div class="ac-foot">
                            <el-button size="small" @click="dismissCard(msg.id, card)">忽略</el-button>
                            <el-button
                              type="primary"
                              size="small"
                              :loading="confirmingId === card.action_id"
                              @click="confirmCard(msg.id, card)"
                            >
                              {{ card.data.is_update ? '确认更新学生档案' : '确认新增学生' }}
                            </el-button>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </template>
            </div>

            <!-- 思考中占位 -->
            <div v-if="sending" class="msg-row assistant">
              <div class="assistant-block">
                <div class="assistant-avatar" aria-hidden="true">AI</div>
                <div class="assistant-main">
                  <div class="thinking-line">正在分析文件结构与本地台账...</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 底部圆角极简输入区（DeepSeek 风格） -->
      <footer class="ai-footer">
        <div class="ai-column">
          <div class="composer-box">
            <!-- 待发送文件标签条 -->
            <div v-if="pendingFiles.length" class="composer-files">
              <div v-for="(f, idx) in pendingFiles" :key="f.file_id" class="comp-file-chip">
                <el-icon :size="14"><Document /></el-icon>
                <span class="comp-file-name">{{ f.filename }}</span>
                <span v-if="f.file_kind === 'table'" class="comp-file-meta tabular-nums">{{ f.row_count }}行</span>
                <button class="comp-file-rm" title="移除文件" @click="pendingFiles.splice(idx, 1)">×</button>
              </div>
            </div>

            <!-- 已附照片缩略图预览条 -->
            <div v-if="pendingImages.length" class="composer-images">
              <div v-for="(img, idx) in pendingImages" :key="idx" class="comp-thumb-wrap">
                <img :src="img" class="comp-thumb" alt="待发送图片" />
                <button class="comp-thumb-rm" title="移除图片" @click="pendingImages.splice(idx, 1)">×</button>
              </div>
              <span v-if="!statusInfo.can_vision" class="vision-warn-inline">
                当前主模型仅支持文字，请先在设置中配看图模型
              </span>
            </div>

            <textarea
              ref="textareaRef"
              v-model="draftText"
              class="composer-input"
              rows="2"
              placeholder="告诉 AI 今天的谈话、直接拖入任意 Excel/Word 文件，或 Ctrl+V 粘贴截图..."
              @keydown="onInputKeydown"
              @paste="onPaste"
            ></textarea>

            <div class="composer-bar">
              <div class="composer-left">
                <input
                  ref="fileInputRef"
                  type="file"
                  accept=".xlsx,.xlsm,.csv,.tsv,.docx,.txt,.md,.json"
                  multiple
                  style="display: none"
                  @change="onDocFilesPicked"
                />
                <input
                  ref="imageInputRef"
                  type="file"
                  accept="image/*"
                  multiple
                  style="display: none"
                  @change="onImagePicked"
                />
                <button
                  class="comp-tool-btn"
                  :disabled="uploadingFile || pendingFiles.length >= 3 || sending"
                  @click="triggerFilePick"
                >
                  <el-icon :size="15"><Paperclip /></el-icon>
                  <span>{{ uploadingFile ? '解析中...' : '文件 / 表格' }}</span>
                </button>
                <button
                  class="comp-tool-btn"
                  :disabled="pendingImages.length >= 3 || sending"
                  @click="triggerImagePick"
                >
                  <el-icon :size="15"><Picture /></el-icon>
                  <span>照片 / 截图</span>
                </button>
                <span class="privacy-pill" :title="statusInfo.privacy_mask ? '发往云端前自动本地脱敏姓名、学号与电话，表格仅发结构样例' : '当前未启用本地脱敏'">
                  <el-icon :size="12"><Lock /></el-icon>
                  <span>{{ statusInfo.privacy_mask ? '本地脱敏已开' : '未脱敏' }}</span>
                </span>
              </div>

              <button
                class="send-btn"
                :disabled="sending || uploadingFile || (!draftText.trim() && !pendingImages.length && !pendingFiles.length)"
                title="发送 (Enter)"
                @click="sendMessage"
              >
                <el-icon :size="16"><Top /></el-icon>
              </button>
            </div>
          </div>
          <div class="composer-footnote">
            支持拖拽 Excel (.xlsx/.csv) / Word (.docx) / 照片 · 表格仅本地入库，确认后才写入
          </div>
        </div>
      </footer>
    </div>

    <!-- 简易大图预览 -->
    <el-dialog v-model="previewVisible" title="图片预览" width="680px" append-to-body>
      <img v-if="previewImageUrl" :src="previewImageUrl" style="width: 100%; border-radius: 8px" alt="预览" />
    </el-dialog>
  </el-drawer>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { assistantApi, studentsApi } from '@/api'
import { useAiAssistant } from '@/composables/useAiAssistant'

const props = defineProps({
  modelValue: { type: Boolean, default: false }
})
const emit = defineEmits(['update:modelValue', 'mutated'])

const router = useRouter()
const { consumeAiIntent } = useAiAssistant()
const scrollAreaRef = ref(null)
const textareaRef = ref(null)
const imageInputRef = ref(null)
const fileInputRef = ref(null)

const statusLoaded = ref(false)
const statusInfo = ref({
  has_ai_key: false,
  model: 'deepseek-chat',
  can_vision: false,
  privacy_mask: true
})
const schemas = ref({
  students: { label: '学生信息台账', fields: [] },
  employment: { label: '毕业班就业统计', fields: [] },
  talks: { label: '谈心谈话记录', fields: [] },
  reminders: { label: '待办与日程提醒', fields: [] }
})

const historyVisible = ref(false)
const sessions = ref([])
const currentSessionId = ref(null)
const messages = ref([])
const allStudents = ref([])

const draftText = ref('')
const pendingImages = ref([])
const pendingFiles = ref([])
const uploadingFile = ref(false)
const isDragging = ref(false)
let dragDepth = 0

const sending = ref(false)
const confirmingId = ref('')
const previewImageUrl = ref('')
const previewVisible = computed({
  get: () => Boolean(previewImageUrl.value),
  set: (v) => { if (!v) previewImageUrl.value = '' }
})

watch(
  () => props.modelValue,
  async (open) => {
    if (open) {
      const intent = consumeAiIntent()
      await Promise.all([loadStatus(), loadSchemas(), loadStudentsBrief(), loadSessions()])
      nextTick(() => {
        if (intent?.prompt) {
          draftText.value = intent.prompt
        }
        if (intent?.autoPickFile) {
          triggerFilePick()
        } else {
          textareaRef.value?.focus()
        }
      })
    }
  }
)

async function loadStatus() {
  try {
    statusInfo.value = await assistantApi.status()
    statusLoaded.value = true
  } catch (e) {}
}

async function loadSchemas() {
  try {
    const res = await assistantApi.schemas()
    if (res) schemas.value = res
  } catch (e) {}
}

async function loadStudentsBrief() {
  try {
    const res = await studentsApi.list({ page: 1, page_size: 500 })
    allStudents.value = res.items || []
  } catch (e) {}
}

async function loadSessions() {
  try {
    const res = await assistantApi.sessions()
    sessions.value = res.items || []
  } catch (e) {}
}

async function selectSession(id) {
  historyVisible.value = false
  currentSessionId.value = id
  try {
    const res = await assistantApi.messages(id)
    messages.value = res.items || []
    scrollToBottom()
  } catch (e) {
    ElMessage.error('加载历史会话失败')
  }
}

async function removeSession(id) {
  try {
    await assistantApi.deleteSession(id)
    if (currentSessionId.value === id) {
      startNewChat()
    }
    await loadSessions()
  } catch (e) {}
}

function startNewChat() {
  historyVisible.value = false
  currentSessionId.value = null
  messages.value = []
  pendingImages.value = []
  pendingFiles.value = []
  nextTick(() => textareaRef.value?.focus())
}

function goSettings() {
  emit('update:modelValue', false)
  router.push('/settings?tab=ai')
}

function usePrompt(text, sendNow) {
  draftText.value = text
  if (sendNow) {
    sendMessage()
  } else {
    nextTick(() => textareaRef.value?.focus())
  }
}

function triggerImagePick() {
  imageInputRef.value?.click()
}

function triggerFilePick() {
  fileInputRef.value?.click()
}

function compressImageFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onerror = () => reject(new Error('读取图片失败'))
    reader.onload = () => {
      const img = new Image()
      img.onerror = () => reject(new Error('图片解码失败'))
      img.onload = () => {
        const maxSide = 1280
        let w = img.width
        let h = img.height
        if (w > maxSide || h > maxSide) {
          const ratio = Math.min(maxSide / w, maxSide / h)
          w = Math.round(w * ratio)
          h = Math.round(h * ratio)
        }
        const canvas = document.createElement('canvas')
        canvas.width = w
        canvas.height = h
        const ctx = canvas.getContext('2d')
        ctx.drawImage(img, 0, 0, w, h)
        resolve(canvas.toDataURL('image/jpeg', 0.82))
      }
      img.src = reader.result
    }
    reader.readAsDataURL(file)
  })
}

async function addImageFiles(files) {
  for (const f of files) {
    if (!f || !f.type?.startsWith('image/')) continue
    if (pendingImages.value.length >= 3) {
      ElMessage.warning('单次最多附带 3 张照片')
      break
    }
    try {
      const dataUrl = await compressImageFile(f)
      pendingImages.value.push(dataUrl)
    } catch (e) {
      ElMessage.error('图片压缩处理失败')
    }
  }
}

async function addDocFiles(files) {
  if (!files.length) return
  uploadingFile.value = true
  try {
    for (const f of files) {
      if (pendingFiles.value.length >= 3) {
        ElMessage.warning('单次最多附带 3 个文件')
        break
      }
      try {
        const meta = await assistantApi.uploadFile(f)
        pendingFiles.value.push(meta)
      } catch (e) {
        ElMessage.error(e?.response?.data?.detail || `解析「${f.name}」失败`)
      }
    }
  } finally {
    uploadingFile.value = false
  }
}

async function onImagePicked(e) {
  const files = Array.from(e.target.files || [])
  e.target.value = ''
  await addImageFiles(files)
}

async function onDocFilesPicked(e) {
  const files = Array.from(e.target.files || [])
  e.target.value = ''
  await addDocFiles(files)
}

function onDragEnter() {
  dragDepth += 1
  isDragging.value = true
}

function onDragLeave() {
  dragDepth = Math.max(0, dragDepth - 1)
  if (dragDepth === 0) isDragging.value = false
}

async function onDropFiles(e) {
  dragDepth = 0
  isDragging.value = false
  const all = Array.from(e.dataTransfer?.files || [])
  if (!all.length) return
  const imgs = all.filter((f) => f.type?.startsWith('image/'))
  const docs = all.filter((f) => !f.type?.startsWith('image/'))
  if (imgs.length) await addImageFiles(imgs)
  if (docs.length) await addDocFiles(docs)
}

async function onPaste(e) {
  const items = Array.from(e.clipboardData?.items || [])
  const imgFiles = items
    .filter((it) => it.kind === 'file' && it.type.startsWith('image/'))
    .map((it) => it.getAsFile())
    .filter(Boolean)
  if (imgFiles.length) {
    e.preventDefault()
    await addImageFiles(imgFiles)
  }
}

function onInputKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    sendMessage()
  }
}

function scrollToBottom() {
  nextTick(() => {
    if (scrollAreaRef.value) {
      scrollAreaRef.value.scrollTop = scrollAreaRef.value.scrollHeight
    }
  })
}

async function sendMessage() {
  if (sending.value || uploadingFile.value) return
  const text = draftText.value.trim()
  const imgs = [...pendingImages.value]
  const files = [...pendingFiles.value]
  if (!text && !imgs.length && !files.length) return

  draftText.value = ''
  pendingImages.value = []
  pendingFiles.value = []
  messages.value.push({
    id: `local-${Date.now()}`,
    role: 'user',
    content: text,
    images: imgs,
    files: files.map((f) => ({
      file_id: f.file_id,
      filename: f.filename,
      file_kind: f.file_kind,
      row_count: f.row_count
    })),
    actions: []
  })
  sending.value = true
  scrollToBottom()

  try {
    const res = await assistantApi.chat({
      session_id: currentSessionId.value,
      message: text,
      images: imgs,
      file_ids: files.map((f) => f.file_id)
    })
    currentSessionId.value = res.session_id
    messages.value.push(res.message)
    loadSessions()
  } catch (e) {
    const errMsg = e?.response?.data?.detail || e?.message || '请求大模型失败，请检查配置与网络'
    messages.value.push({
      id: `err-${Date.now()}`,
      role: 'assistant',
      content: `处理未完成：${errMsg}`,
      actions: [],
      masked_notice: ''
    })
  } finally {
    sending.value = false
    scrollToBottom()
  }
}

function actionTypeLabel(type, data) {
  if (type === 'bulk_import') {
    const tLabel = schemas.value[data?.target_table]?.label || '批量数据'
    return `批量一键导入 · ${tLabel}`
  }
  if (type === 'create_talk') return '新建谈心谈话记录'
  if (type === 'create_reminder') return '新建待办提醒'
  if (type === 'upsert_student') return data?.is_update ? '更新学生档案' : '新增学生档案'
  return '工作台记录'
}

function fieldLabelOf(targetTable, fieldKey) {
  const list = schemas.value[targetTable]?.fields || []
  const hit = list.find((f) => f.key === fieldKey)
  return hit ? hit.label.replace('（必填）', '') : fieldKey
}

function sampleCellOf(card, colIdx) {
  const rows = card.data?.sample_rows || []
  for (const r of rows) {
    const v = r?.[colIdx]
    if (v && String(v).trim()) return String(v).trim()
  }
  return ''
}

function countMappedCols(card) {
  const map = card.data?.column_mapping || {}
  return Object.values(map).filter((v) => v && String(v).trim() !== '').length
}

function mappedPreviewCols(card) {
  const headers = card.data?.headers || []
  const map = card.data?.column_mapping || {}
  const target = card.data?.target_table || 'students'
  const out = []
  headers.forEach((h, idx) => {
    const fk = map[h]
    if (fk) {
      out.push({
        src: h,
        idx,
        label: fk === '__append_notes__' ? `${h}(备注)` : fieldLabelOf(target, fk)
      })
    }
  })
  return out
}

async function onBulkTargetChange(card, newTarget) {
  if (!card.data?.file_id) return
  try {
    const res = await assistantApi.rematchFile(card.data.file_id, newTarget)
    if (res?.column_mapping) {
      card.data.column_mapping = res.column_mapping
    }
    card.data.default_values = res?.default_values || {}
  } catch (e) {
    // 兜底清空不兼容的旧映射
    const validKeys = new Set((schemas.value[newTarget]?.fields || []).map((f) => f.key))
    for (const h of Object.keys(card.data.column_mapping || {})) {
      if (!validKeys.has(card.data.column_mapping[h])) {
        card.data.column_mapping[h] = ''
      }
    }
  }
}

function pickCandidate(card, stu) {
  card.data.student_id = stu.id
  card.data.student_no = stu.student_no
  card.data.student_name = stu.name
  card.data.class_name = stu.class_name || ''
}

function onSelectStudentForCard(card, studentId) {
  const s = allStudents.value.find((item) => item.id === studentId)
  if (s) {
    card.data.student_no = s.student_no
    card.data.student_name = s.name
    card.data.class_name = s.class_name || ''
  }
}

async function confirmCard(messageId, card) {
  confirmingId.value = card.action_id
  try {
    const res = await assistantApi.confirmAction({
      message_id: typeof messageId === 'number' ? messageId : null,
      action_id: card.action_id,
      action_type: card.type,
      data: card.data
    })
    card.status = 'confirmed'
    card.result_summary = res.summary || '已写入工作台'
    ElMessage.success(card.result_summary)
    emit('mutated')
    if (card.type === 'upsert_student' || (card.type === 'bulk_import' && card.data?.target_table === 'students')) {
      loadStudentsBrief()
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '入库失败，请检查必填项')
  } finally {
    confirmingId.value = ''
  }
}

async function dismissCard(messageId, card) {
  card.status = 'dismissed'
  if (typeof messageId === 'number') {
    try {
      await assistantApi.dismissAction({ message_id: messageId, action_id: card.action_id })
    } catch (e) {}
  }
}
</script>

<style scoped>
:deep(.el-drawer__body) {
  padding: 0;
  overflow: hidden;
}

.ai-shell {
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--wb-bg-card);
  color: var(--wb-text-primary);
}

.drop-overlay {
  position: absolute;
  inset: 0;
  z-index: 40;
  background: var(--wb-bg-overlay);
  backdrop-filter: blur(14px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.drop-box {
  width: 100%;
  max-width: 460px;
  padding: 40px 24px;
  border-radius: 16px;
  border: 2px dashed var(--wb-primary);
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
  text-align: center;
}

.drop-title {
  margin-top: 10px;
  font-size: 16px;
  font-weight: 600;
}

.drop-sub {
  margin-top: 4px;
  font-size: 12.5px;
  color: var(--wb-text-secondary);
}

.ai-header {
  height: 52px;
  padding: 0 20px;
  border-bottom: 1px solid var(--wb-border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-shrink: 0;
}

.ai-header-left,
.ai-header-right {
  display: flex;
  align-items: center;
  gap: 6px;
}

.ai-header-center {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ai-title {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--wb-text-primary);
}

.ai-model-tag {
  font-size: 11.5px;
  color: var(--wb-text-muted);
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
  padding: 2px 8px;
  border-radius: 99px;
}

.ai-icon-btn {
  height: 30px;
  padding: 0 10px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--wb-text-secondary);
  font-size: 12.5px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
  transition: background-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease);
}

.ai-icon-btn:hover {
  background: var(--wb-bg-soft);
  color: var(--wb-text-primary);
}

.ai-body {
  flex: 1;
  overflow-y: auto;
  padding: 24px 20px;
}

.ai-column {
  max-width: 740px;
  margin: 0 auto;
  width: 100%;
}

.ai-setup-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 16px;
  border-radius: 10px;
  border: 1px solid var(--wb-border-strong);
  background: var(--wb-bg-soft);
  margin-bottom: 20px;
}

.ai-setup-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--wb-text-primary);
}

.ai-setup-desc {
  font-size: 12px;
  color: var(--wb-text-muted);
  margin-top: 2px;
}

.ai-empty {
  padding: 60px 12px 32px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.ai-mark {
  width: 48px;
  height: 48px;
  border-radius: 14px;
  background: var(--wb-primary);
  color: var(--wb-on-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 18px;
}

.ai-empty-title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: var(--wb-text-primary);
}

.ai-empty-sub {
  margin: 8px 0 28px;
  max-width: 460px;
  font-size: 13px;
  color: var(--wb-text-muted);
  line-height: 1.6;
}

.ai-quick-chips {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  max-width: 560px;
}

.quick-chip {
  height: 34px;
  padding: 0 14px;
  border-radius: 99px;
  border: 1px solid var(--wb-border-strong);
  background: var(--wb-bg-card);
  color: var(--wb-text-secondary);
  font-size: 13px;
  cursor: pointer;
  transition: border-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease),
              background-color var(--wb-dur-fast) var(--wb-ease);
}

.quick-chip.primary-chip {
  border-color: var(--wb-primary);
  color: var(--wb-primary);
  background: var(--wb-primary-soft);
  font-weight: 500;
}

.quick-chip:hover {
  border-color: var(--wb-primary);
  color: var(--wb-primary);
  background: var(--wb-primary-soft);
}

.ai-feed {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.msg-row.user {
  display: flex;
  justify-content: flex-end;
}

.user-bubble {
  max-width: 82%;
  padding: 10px 14px;
  border-radius: 14px 14px 4px 14px;
  background: var(--wb-primary-soft);
  color: var(--wb-text-primary);
  border: 1px solid var(--wb-border);
}

.msg-files {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 6px;
}

.msg-file-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 9px;
  border-radius: 7px;
  background: var(--wb-bg-card);
  border: 1px solid var(--wb-border-strong);
  font-size: 12px;
  color: var(--wb-text-primary);
}

.msg-file-name {
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.msg-file-meta {
  font-size: 11px;
  color: var(--wb-primary);
  font-weight: 500;
}

.msg-images {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 6px;
}

.msg-thumb {
  width: 88px;
  height: 88px;
  object-fit: cover;
  border-radius: 8px;
  border: 1px solid var(--wb-border);
  cursor: pointer;
}

.msg-text {
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 14px;
  line-height: 1.65;
}

.assistant-block {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.assistant-avatar {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: var(--wb-primary);
  color: var(--wb-on-primary);
  font-size: 11px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 2px;
}

.assistant-main {
  flex: 1;
  min-width: 0;
}

.assistant-text {
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 14px;
  line-height: 1.75;
  color: var(--wb-text-primary);
}

.thinking-line {
  font-size: 13.5px;
  color: var(--wb-text-muted);
  padding-top: 3px;
}

.masked-note {
  margin-top: 8px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--wb-text-muted);
}

.action-cards {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.action-card {
  border: 1px solid var(--wb-border-strong);
  border-radius: 12px;
  padding: 14px 16px;
  background: var(--wb-bg-soft);
}

.action-card.confirmed {
  border-color: var(--wb-semantic-ok-border);
  background: var(--wb-semantic-ok-bg);
}

.action-card.dismissed {
  opacity: 0.65;
}

.ac-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.ac-badge {
  font-size: 13px;
  font-weight: 600;
  color: var(--wb-text-primary);
}

.ac-status {
  font-size: 11.5px;
  padding: 2px 8px;
  border-radius: 99px;
  background: var(--wb-bg-card);
  border: 1px solid var(--wb-border);
  color: var(--wb-text-secondary);
}

.ac-status.confirmed {
  color: var(--wb-semantic-ok);
  border-color: var(--wb-semantic-ok-border);
}

.ac-done-line {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--wb-semantic-ok);
}

.ac-muted-line {
  font-size: 12.5px;
  color: var(--wb-text-muted);
}

.ac-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

/* 批量导入卡片专属样式 */
.bulk-top-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--wb-bg-card);
  border: 1px solid var(--wb-border);
}

.bulk-file-info {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--wb-text-primary);
  min-width: 0;
}

.bulk-meta {
  font-size: 11.5px;
  color: var(--wb-text-muted);
}

.bulk-target-pick {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--wb-text-secondary);
}

.bulk-defaults {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 7px 10px;
  border-radius: 8px;
  background: var(--wb-primary-soft);
  font-size: 12px;
  color: var(--wb-primary);
}

.bulk-def-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.map-header-row {
  display: flex;
  justify-content: space-between;
  font-size: 11.5px;
  color: var(--wb-text-muted);
  padding: 0 2px;
}

.map-grid {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 260px;
  overflow-y: auto;
  padding-right: 2px;
}

.map-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 10px;
  border-radius: 8px;
  background: var(--wb-bg-card);
  border: 1px solid var(--wb-border);
}

.map-row.mapped {
  border-color: var(--wb-border-strong);
}

.map-src {
  flex: 1;
  min-width: 0;
}

.map-col-name {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--wb-text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.map-col-sample {
  font-size: 11px;
  color: var(--wb-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.map-arrow {
  font-size: 12px;
  color: var(--wb-text-muted);
  flex-shrink: 0;
}

.preview-wrap {
  border: 1px solid var(--wb-border);
  border-radius: 8px;
  background: var(--wb-bg-card);
  overflow: hidden;
}

.preview-title {
  font-size: 11.5px;
  color: var(--wb-text-muted);
  padding: 6px 10px;
  border-bottom: 1px solid var(--wb-border);
  background: var(--wb-bg-soft);
}

.preview-scroll {
  overflow-x: auto;
}

.preview-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}

.preview-table th,
.preview-table td {
  padding: 6px 10px;
  text-align: left;
  border-bottom: 1px solid var(--wb-border);
  white-space: nowrap;
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.preview-table th {
  font-weight: 500;
  color: var(--wb-text-secondary);
  background: var(--wb-bg-card);
}

.preview-table tr:last-child td {
  border-bottom: none;
}

.cand-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--wb-bg-card);
  border: 1px solid var(--wb-border);
}

.cand-label {
  font-size: 12px;
  color: var(--wb-text-secondary);
}

.cand-pill {
  height: 26px;
  padding: 0 10px;
  border-radius: 99px;
  border: 1px solid var(--wb-border-strong);
  background: var(--wb-bg-soft);
  color: var(--wb-text-primary);
  font-size: 12px;
  cursor: pointer;
}

.cand-pill.active {
  border-color: var(--wb-primary);
  background: var(--wb-primary);
  color: var(--wb-on-primary);
}

.ac-grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.ac-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.ac-field > span {
  font-size: 12px;
  color: var(--wb-text-secondary);
}

.ac-foot {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 4px;
}

/* 底部圆角输入舱 */
.ai-footer {
  padding: 12px 20px 16px;
  border-top: 1px solid var(--wb-border);
  background: var(--wb-bg-card);
  flex-shrink: 0;
}

.composer-box {
  border: 1px solid var(--wb-border-strong);
  border-radius: 16px;
  background: var(--wb-bg-soft);
  padding: 10px 12px 8px;
  transition: border-color var(--wb-dur-fast) var(--wb-ease),
              background-color var(--wb-dur-fast) var(--wb-ease);
}

.composer-box:focus-within {
  border-color: var(--wb-primary);
  background: var(--wb-bg-card);
}

.composer-files {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.comp-file-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 8px 0 9px;
  border-radius: 8px;
  background: var(--wb-bg-card);
  border: 1px solid var(--wb-border-strong);
  font-size: 12px;
  color: var(--wb-text-primary);
}

.comp-file-name {
  max-width: 190px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.comp-file-meta {
  font-size: 11px;
  color: var(--wb-primary);
  font-weight: 500;
}

.comp-file-rm {
  border: none;
  background: transparent;
  color: var(--wb-text-muted);
  font-size: 14px;
  line-height: 1;
  cursor: pointer;
  padding: 0 2px;
}

.comp-file-rm:hover {
  color: var(--wb-semantic-danger);
}

.composer-images {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.comp-thumb-wrap {
  position: relative;
  width: 52px;
  height: 52px;
}

.comp-thumb {
  width: 52px;
  height: 52px;
  object-fit: cover;
  border-radius: 8px;
  border: 1px solid var(--wb-border);
}

.comp-thumb-rm {
  position: absolute;
  top: -6px;
  right: -6px;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  border: none;
  background: var(--wb-text-primary);
  color: var(--wb-on-primary);
  font-size: 12px;
  line-height: 1;
  cursor: pointer;
}

.vision-warn-inline {
  font-size: 12px;
  color: var(--wb-semantic-warn);
}

.composer-input {
  width: 100%;
  border: none;
  outline: none;
  resize: none;
  background: transparent;
  font-family: inherit;
  font-size: 14px;
  line-height: 1.55;
  color: var(--wb-text-primary);
}

.composer-bar {
  margin-top: 6px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.composer-left {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.comp-tool-btn {
  height: 30px;
  padding: 0 10px;
  border-radius: 8px;
  border: 1px solid var(--wb-border);
  background: var(--wb-bg-card);
  color: var(--wb-text-secondary);
  font-size: 12.5px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
}

.comp-tool-btn:hover:not(:disabled) {
  border-color: var(--wb-primary);
  color: var(--wb-primary);
}

.comp-tool-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.privacy-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: var(--wb-text-muted);
}

.send-btn {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: none;
  background: var(--wb-primary);
  color: var(--wb-on-primary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  transition: opacity var(--wb-dur-fast) var(--wb-ease),
              transform var(--wb-dur-fast) var(--wb-ease);
}

.send-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.send-btn:active:not(:disabled) {
  transform: scale(0.95);
}

.composer-footnote {
  margin-top: 6px;
  text-align: center;
  font-size: 11.5px;
  color: var(--wb-text-muted);
}

/* 历史会话列表 */
.session-pop-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--wb-text-secondary);
  margin-bottom: 8px;
}

.session-new-link {
  border: none;
  background: transparent;
  color: var(--wb-primary);
  font-size: 12px;
  cursor: pointer;
}

.session-empty {
  padding: 16px 0;
  text-align: center;
  font-size: 12.5px;
  color: var(--wb-text-muted);
}

.session-list {
  max-height: 280px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.session-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 10px;
  border-radius: 8px;
  cursor: pointer;
}

.session-item:hover {
  background: var(--wb-bg-soft);
}

.session-item.active {
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
}

.session-title {
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
}

.session-del {
  border: none;
  background: transparent;
  color: var(--wb-text-muted);
  cursor: pointer;
  padding: 2px;
  display: inline-flex;
}

.session-del:hover {
  color: var(--wb-semantic-danger);
}

@media (max-width: 640px) {
  .ac-grid-2 {
    grid-template-columns: 1fr;
  }
  .ai-btn-text {
    display: none;
  }
}
</style>
