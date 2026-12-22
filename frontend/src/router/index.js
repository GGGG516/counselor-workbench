import { createRouter, createWebHistory } from 'vue-router'
import MainLayout from '@/layout/MainLayout.vue'

const routes = [
  {
    path: '/',
    component: MainLayout,
    children: [
      {
        path: '',
        name: 'Dashboard',
        component: () => import('@/views/Dashboard.vue'),
        meta: { title: '工作台首页', group: '概览' }
      },
      // 第一类：工作资料归档
      {
        path: 'archive/:category?',
        name: 'Archive',
        component: () => import('@/views/ArchiveView.vue'),
        meta: { title: '工作资料归档', group: '第一类 · 资料归档' }
      },
      // 第二类：学生数据统计
      {
        path: 'students',
        name: 'Students',
        component: () => import('@/views/StudentsView.vue'),
        meta: { title: '学生信息管理', group: '第二类 · 学生数据' }
      },
      {
        path: 'talks',
        name: 'Talks',
        component: () => import('@/views/TalksView.vue'),
        meta: { title: '谈心谈话记录', group: '第二类 · 学生数据' }
      },
      {
        path: 'employment',
        name: 'Employment',
        component: () => import('@/views/EmploymentView.vue'),
        meta: { title: '毕业就业统计', group: '第二类 · 学生数据' }
      },
      {
        path: 'dorm-check',
        name: 'DormCheck',
        component: () => import('@/views/PlaceholderView.vue'),
        meta: {
          title: '学生定位查寝（预留）',
          group: '第二类 · 学生数据',
          stage: '后续版本预留',
          desc: '根据你的选择，第一版暂不上线学生定位查寝，已为你预留导航入口。后续可根据需要扩展局域网扫码签到或轻量签到页。'
        }
      },
      // 第三类：快捷工具
      {
        path: 'reminders',
        name: 'Reminders',
        component: () => import('@/views/RemindersView.vue'),
        meta: { title: '提醒与日程', group: '第三类 · 快捷工具' }
      },
      {
        path: 'links',
        name: 'Links',
        component: () => import('@/views/LinksView.vue'),
        meta: { title: '常用链接入口', group: '第三类 · 快捷工具' }
      },
      {
        path: 'daily-news',
        name: 'DailyNews',
        component: () => import('@/views/DailyNewsView.vue'),
        meta: { title: '每日时政与思政', group: '第三类 · 快捷工具' }
      },
      {
        path: 'quiz',
        name: 'Quiz',
        component: () => import('@/views/QuizView.vue'),
        meta: { title: '素能大赛每日题库', group: '第三类 · 快捷工具' }
      },
      {
        path: 'media',
        name: 'Media',
        component: () => import('@/views/MediaView.vue'),
        meta: { title: '小红书与公众号', group: '第三类 · 快捷工具' }
      },
      {
        path: 'settings',
        name: 'Settings',
        component: () => import('@/views/SettingsView.vue'),
        meta: { title: '系统设置与备份', group: '系统管理' }
      }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

export default router
