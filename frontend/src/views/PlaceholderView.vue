<template>
  <div class="placeholder-wrap">
    <div class="placeholder-card wb-card">
      <div class="badge">{{ route.meta.stage || '开发中' }}</div>
      <h2 class="title">{{ displayTitle }}</h2>
      <p class="desc">{{ route.meta.desc }}</p>
      <div class="actions">
        <el-button type="primary" @click="router.push('/')">返回首页预览风格</el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()

const displayTitle = computed(() => {
  if (route.params.category) {
    return `工作资料归档 · ${route.params.category}`
  }
  return route.meta.title || '功能模块'
})
</script>

<style scoped>
.placeholder-wrap {
  max-width: 720px;
  margin: 48px auto;
}

.placeholder-card {
  padding: 40px 36px;
  text-align: center;
}

.badge {
  display: inline-block;
  padding: 4px 14px;
  border-radius: 99px;
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
  font-size: 12.5px;
  font-weight: 600;
  margin-bottom: 14px;
}

.title {
  margin: 0 0 12px;
  font-size: 22px;
  color: var(--wb-text-primary);
}

.desc {
  margin: 0 auto 24px;
  max-width: 520px;
  font-size: 14px;
  color: var(--wb-text-secondary);
  line-height: 1.75;
}
</style>
