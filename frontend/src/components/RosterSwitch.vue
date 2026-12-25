<template>
  <nav class="roster-switch" aria-label="台账模块切换">
    <router-link
      v-for="tab in tabs"
      :key="tab.path"
      :to="tab.path"
      class="rs-item"
      :class="{ active: route.path === tab.path }"
    >
      <el-icon :size="14"><component :is="tab.icon" /></el-icon>
      <span>{{ tab.label }}</span>
    </router-link>
  </nav>
</template>

<script setup>
import { useRoute } from 'vue-router'

const route = useRoute()
const tabs = [
  { path: '/students', label: '学生信息管理', icon: 'User' },
  { path: '/talks', label: '谈心谈话记录', icon: 'ChatDotRound' },
  { path: '/employment', label: '毕业就业统计', icon: 'DataLine' }
]
</script>

<style scoped>
.roster-switch {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px;
  border-radius: 10px;
  background: var(--wb-bg-card);
  border: 1px solid var(--wb-border);
  width: fit-content;
  max-width: 100%;
  overflow-x: auto;
}

.rs-item {
  height: 30px;
  padding: 0 12px;
  border-radius: 7px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 500;
  color: var(--wb-text-secondary);
  text-decoration: none;
  white-space: nowrap;
  transition: background-color var(--wb-dur-fast) var(--wb-ease),
              color var(--wb-dur-fast) var(--wb-ease);
}

.rs-item:hover {
  background: var(--wb-bg-soft);
  color: var(--wb-text-primary);
}

.rs-item.active {
  background: var(--wb-primary-soft);
  color: var(--wb-primary);
}
</style>
