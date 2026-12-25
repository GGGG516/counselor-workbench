<template>
  <div class="quiz-page">
    <!-- 顶部切换栏 -->
    <section class="top-bar wb-card">
      <div class="left-group">
        <el-radio-group v-model="activeTab">
          <el-radio-button value="practice">每日一练</el-radio-button>
          <el-radio-button value="wrong">错题收藏本（{{ wrongBook.length }}）</el-radio-button>
        </el-radio-group>

        <el-select
          v-if="activeTab === 'practice'"
          v-model="selectedDate"
          style="width: 170px"
          @change="loadQuiz"
        >
          <el-option v-for="d in dateOptions" :key="d" :label="d" :value="d" />
        </el-select>

        <el-tag v-if="quiz && quiz.score >= 0" type="success" effect="light">
          客观题得分：{{ quiz.score }} 分
        </el-tag>
      </div>

      <div class="right-group" v-if="activeTab === 'practice'">
        <el-button :loading="generating" @click="regenerateQuiz">
          <el-icon><Refresh /></el-icon>
          <span>{{ quiz ? '重新生成一套新题' : '生成今日题库' }}</span>
        </el-button>
        <el-button v-if="quiz" type="primary" :loading="submitting" @click="submitAnswers">
          交卷并查看解析
        </el-button>
      </div>
    </section>

    <!-- 每日刷题区 -->
    <template v-if="activeTab === 'practice'">
      <div v-if="!quiz && !loading" class="wb-card empty-box">
        <div>当日还没有生成题库，点击上方「生成今日题库」立刻开始练习（10 单选 + 10 填空 + 1 案例分析 + 1 谈心谈话）。</div>
        <el-button type="primary" style="margin-top: 14px" :loading="generating" @click="regenerateQuiz">
          立即生成今日题库
        </el-button>
      </div>

      <div v-else-if="quiz" class="quiz-content" v-loading="loading">
        <div class="quiz-banner wb-card">
          <div>
            <h2>{{ quiz.title }}</h2>
            <div class="banner-sub">
              题源：{{ quiz.source_mode === 'ai' ? 'AI 每日原创命题' : '内置素能大赛精选库（在系统设置填 AI Key 可每天出新题）' }}
              <span v-if="quiz.submitted_at"> · 上次交卷：{{ quiz.submitted_at }}</span>
            </div>
          </div>
          <el-switch v-model="showAnalysis" active-text="显示答案与解析" />
        </div>

        <!-- 一、单选题 -->
        <section class="section-card wb-card">
          <h3 class="sec-title">一、单项选择题（共 {{ singleList.length }} 题）</h3>
          <div v-for="(q, idx) in singleList" :key="idx" class="q-item">
            <div class="q-head">
              <div class="q-text">{{ idx + 1 }}. {{ q.question }}</div>
              <el-button
                link
                :type="isCollected(q) ? 'success' : 'warning'"
                size="small"
                @click="toggleWrong('单选', q, answers.single_choice[String(idx)])"
              >
                {{ isCollected(q) ? '已收藏（点击移出）' : '收藏错题' }}
              </el-button>
            </div>
            <el-radio-group v-model="answers.single_choice[String(idx)]" class="opt-group">
              <el-radio
                v-for="opt in q.options"
                :key="opt"
                :value="String(opt || '').trim().slice(0, 1).toUpperCase()"
                class="opt-radio"
              >
                {{ opt }}
              </el-radio>
            </el-radio-group>
            <div v-if="showAnalysis" class="analysis-box" :class="isSingleCorrect(idx, q) ? 'ok' : 'err'">
              <div>
                <strong>标准答案：{{ q.answer }}</strong>
                <span v-if="answers.single_choice[String(idx)]" style="margin-left: 10px">
                  （你的选择：{{ answers.single_choice[String(idx)] }} · {{ isSingleCorrect(idx, q) ? '回答正确' : '回答有误' }}）
                </span>
              </div>
              <div class="ana-text">解析：{{ q.analysis }}</div>
            </div>
          </div>
        </section>

        <!-- 二、填空题 -->
        <section class="section-card wb-card">
          <h3 class="sec-title">二、填空题（共 {{ fillList.length }} 题）</h3>
          <div v-for="(q, idx) in fillList" :key="idx" class="q-item">
            <div class="q-head">
              <div class="q-text">{{ idx + 1 }}. {{ q.question }}</div>
              <el-button
                link
                :type="isCollected(q) ? 'success' : 'warning'"
                size="small"
                @click="toggleWrong('填空', q, answers.fill_blank[String(idx)])"
              >
                {{ isCollected(q) ? '已收藏（点击移出）' : '收藏错题' }}
              </el-button>
            </div>
            <el-input
              v-model="answers.fill_blank[String(idx)]"
              placeholder="请输入填空关键词"
              style="max-width: 340px; margin-top: 8px"
            />
            <div v-if="showAnalysis" class="analysis-box" :class="isFillCorrect(idx, q) ? 'ok' : 'err'">
              <div><strong>参考答案：{{ q.answer }}</strong></div>
              <div class="ana-text">解析：{{ q.analysis }}</div>
            </div>
          </div>
        </section>

        <!-- 三、案例分析 -->
        <section class="section-card wb-card" v-if="quiz.payload.case_analysis">
          <div class="q-head">
            <h3 class="sec-title" style="margin: 0">三、案例分析题（1 题）</h3>
            <el-button
              link
              :type="isCollected(quiz.payload.case_analysis) ? 'success' : 'warning'"
              size="small"
              @click="toggleWrong('案例分析', quiz.payload.case_analysis, answers.case_analysis)"
            >
              {{ isCollected(quiz.payload.case_analysis) ? '已收藏（点击移出）' : '收藏本题' }}
            </el-button>
          </div>
          <div class="subj-question">{{ quiz.payload.case_analysis.question }}</div>
          <el-input
            v-model="answers.case_analysis"
            type="textarea"
            :rows="5"
            placeholder="请从问题定性、短期处置、中期帮扶、长效机制四个层次作答..."
          />
          <div v-if="showAnalysis" class="analysis-box subj">
            <div class="ana-pre">{{ quiz.payload.case_analysis.analysis }}</div>
          </div>
        </section>

        <!-- 四、谈心谈话 -->
        <section class="section-card wb-card" v-if="quiz.payload.talk_simulation">
          <div class="q-head">
            <h3 class="sec-title" style="margin: 0">四、谈心谈话情景模拟（1 题）</h3>
            <el-button
              link
              :type="isCollected(quiz.payload.talk_simulation) ? 'success' : 'warning'"
              size="small"
              @click="toggleWrong('谈心谈话', quiz.payload.talk_simulation, answers.talk_simulation)"
            >
              {{ isCollected(quiz.payload.talk_simulation) ? '已收藏（点击移出）' : '收藏本题' }}
            </el-button>
          </div>
          <div class="subj-question">{{ quiz.payload.talk_simulation.question }}</div>
          <el-input
            v-model="answers.talk_simulation"
            type="textarea"
            :rows="5"
            placeholder="请写出谈话目标、共情破冰话术、核心引导策略与后续跟进..."
          />
          <div v-if="showAnalysis" class="analysis-box subj">
            <div class="ana-pre">{{ quiz.payload.talk_simulation.analysis }}</div>
          </div>
        </section>
      </div>
    </template>

    <!-- 错题收藏本 -->
    <section v-else class="wb-card wrong-panel">
      <div v-if="wrongBook.length === 0" class="empty-box">
        错题本还是空的。刷题时点击题目右侧「收藏错题」即可收入这里复习。
      </div>
      <div v-else class="wrong-list">
        <div v-for="w in wrongBook" :key="w.id" class="w-card">
          <div class="q-head">
            <div>
              <el-tag size="small" effect="plain">{{ w.q_type }}</el-tag>
              <span class="w-date">{{ w.quiz_date }}</span>
            </div>
            <el-button link type="danger" size="small" @click="removeWrong(w.id)">移出错题本</el-button>
          </div>
          <div class="w-q">{{ w.question }}</div>
          <div v-if="w.options && w.options.length" class="w-opts">
            <div v-for="o in w.options" :key="o">{{ o }}</div>
          </div>
          <div v-if="w.answer" class="w-ans">标准答案：{{ w.answer }}</div>
          <div class="ana-pre w-ana">{{ w.analysis }}</div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { quizApi } from '@/api'
import { getLocalDateStr } from '@/utils/date'

const todayStr = getLocalDateStr()
const activeTab = ref('practice')
const selectedDate = ref(todayStr)
const history = ref([])
const quiz = ref(null)
const wrongBook = ref([])

const loading = ref(false)
const generating = ref(false)
const submitting = ref(false)
const showAnalysis = ref(false)

const answers = ref({
  single_choice: {},
  fill_blank: {},
  case_analysis: '',
  talk_simulation: ''
})

const dateOptions = computed(() => {
  const set = new Set([todayStr, ...history.value.map((h) => h.quiz_date)])
  return Array.from(set).sort().reverse()
})

const singleList = computed(() => quiz.value?.payload?.single_choice || [])
const fillList = computed(() => quiz.value?.payload?.fill_blank || [])
const wrongQuestionMap = computed(() => {
  const map = new Map()
  for (const item of wrongBook.value) {
    if (item?.question) map.set(item.question, item.id)
  }
  return map
})

function isCollected(q) {
  return Boolean(q?.question && wrongQuestionMap.value.has(q.question))
}

async function loadQuiz() {
  loading.value = true
  try {
    const res = await quizApi.get(selectedDate.value)
    quiz.value = res.quiz
    history.value = res.history || []
    if (res.quiz?.user_answers) {
      answers.value = {
        single_choice: res.quiz.user_answers.single_choice || {},
        fill_blank: res.quiz.user_answers.fill_blank || {},
        case_analysis: res.quiz.user_answers.case_analysis || '',
        talk_simulation: res.quiz.user_answers.talk_simulation || ''
      }
      showAnalysis.value = res.quiz.score >= 0
    } else {
      answers.value = { single_choice: {}, fill_blank: {}, case_analysis: '', talk_simulation: '' }
      showAnalysis.value = false
    }
  } catch (e) {
    ElMessage.error('加载题库失败')
  } finally {
    loading.value = false
  }
}

async function loadWrongBook() {
  try {
    wrongBook.value = await quizApi.wrongBook()
  } catch (e) {}
}

async function regenerateQuiz() {
  generating.value = true
  try {
    await quizApi.generate(selectedDate.value, true)
    ElMessage.success('题库已生成')
    await loadQuiz()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '生成失败')
  } finally {
    generating.value = false
  }
}

async function submitAnswers() {
  submitting.value = true
  try {
    const res = await quizApi.submit(selectedDate.value, answers.value)
    showAnalysis.value = true
    ElMessage.success(`交卷成功！客观题答对 ${res.correct}/${res.total_obj} 题，得分 ${res.score} 分`)
    await loadQuiz()
    showAnalysis.value = true
  } catch (e) {
    ElMessage.error('提交失败')
  } finally {
    submitting.value = false
  }
}

function isSingleCorrect(idx, q) {
  const mine = String(answers.value.single_choice[String(idx)] || '').trim().toUpperCase()
  const std = String(q.answer || '').trim().toUpperCase().slice(0, 1)
  return mine && mine === std
}

function normFillText(s) {
  return String(s || '').trim().replace(/[\s,，、；;。.“”"'（）()【】\[\]—\-]+/g, '').toLowerCase()
}

function isFillCorrect(idx, q) {
  const u = normFillText(answers.value.fill_blank[String(idx)])
  const s = normFillText(q.answer)
  if (!u || !s) return false
  if (u === s) return true
  return s.length >= 2 && !/^\d+$/.test(s) && u.includes(s) && u.length <= s.length + 4
}

async function toggleWrong(qType, q, myAns) {
  if (!q?.question) return
  const existingId = wrongQuestionMap.value.get(q.question)
  if (existingId) {
    await removeWrong(existingId)
    return
  }
  await collectWrong(qType, q, myAns)
}

async function collectWrong(qType, q, myAns) {
  try {
    const res = await quizApi.addWrong({
      quiz_date: selectedDate.value,
      q_type: qType,
      question: q.question,
      options: q.options || [],
      answer: q.answer || '',
      analysis: q.analysis || '',
      my_answer: String(myAns || '')
    })
    ElMessage.success(res.duplicated ? '本题已在错题本中' : '已加入错题收藏本')
    await loadWrongBook()
  } catch (e) {}
}

async function removeWrong(id) {
  await quizApi.removeWrong(id)
  ElMessage.success('已移出错题收藏本')
  await loadWrongBook()
}

onMounted(() => {
  loadQuiz()
  loadWrongBook()
})
</script>

<style scoped>
.quiz-page {
  max-width: 1080px;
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

.left-group, .right-group {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.quiz-content {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.quiz-banner {
  padding: 18px 22px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}

.quiz-banner h2 {
  margin: 0;
  font-size: 18px;
}

.banner-sub {
  margin-top: 5px;
  font-size: 12.5px;
  color: var(--wb-text-muted);
}

.section-card {
  padding: 20px 24px;
}

.sec-title {
  margin: 0 0 16px;
  font-size: 15.5px;
  color: var(--wb-primary);
}

.q-item {
  padding: 14px 0;
  border-bottom: 1px dashed var(--wb-border);
}

.q-item:last-child {
  border-bottom: none;
}

.q-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.q-text {
  font-size: 14px;
  font-weight: 500;
  line-height: 1.6;
}

.opt-group {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
  margin-top: 10px;
}

.opt-radio {
  margin-right: 0;
  height: auto;
  white-space: normal;
}

.subj-question {
  margin: 12px 0;
  padding: 14px 16px;
  border-radius: 10px;
  background: var(--wb-bg-soft);
  font-size: 14px;
  line-height: 1.7;
}

.analysis-box {
  margin-top: 10px;
  padding: 10px 14px;
  border-radius: 8px;
  font-size: 13px;
  line-height: 1.65;
}

.analysis-box.ok {
  background: var(--wb-semantic-ok-bg);
  border: 1px solid var(--wb-semantic-ok-border);
  color: var(--wb-semantic-ok);
}

.analysis-box.err {
  background: var(--wb-semantic-danger-bg);
  border: 1px solid var(--wb-semantic-danger-border);
  color: var(--wb-semantic-danger);
}

.analysis-box.subj {
  background: var(--wb-primary-soft);
  border: 1px solid var(--wb-border-strong);
  color: var(--wb-text-primary);
}

.ana-pre {
  white-space: pre-wrap;
  line-height: 1.75;
}

.empty-box {
  padding: 40px 24px;
  text-align: center;
  color: var(--wb-text-muted);
}

.wrong-panel {
  padding: 20px;
}

.wrong-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.w-card {
  padding: 15px 18px;
  border-radius: 10px;
  background: var(--wb-bg-soft);
  border: 1px solid var(--wb-border);
}

.w-date {
  margin-left: 8px;
  font-size: 12px;
  color: var(--wb-text-muted);
}

.w-q {
  margin-top: 8px;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.6;
}

.w-opts {
  margin-top: 6px;
  font-size: 13px;
  color: var(--wb-text-secondary);
}

.w-ans {
  margin-top: 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--wb-primary);
}

.w-ana {
  margin-top: 6px;
  font-size: 12.5px;
  color: var(--wb-text-secondary);
}
</style>
