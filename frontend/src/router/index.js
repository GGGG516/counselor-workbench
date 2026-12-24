import { createRouter, createWebHistory } from 'vue-router'
import MainLayout from '@/layout/MainLayout.vue'
import Dashboard from '@/views/Dashboard.vue'
import ArchiveView from '@/views/ArchiveView.vue'
import StudentsView from '@/views/StudentsView.vue'
import TalksView from '@/views/TalksView.vue'
import EmploymentView from '@/views/EmploymentView.vue'
import RemindersView from '@/views/RemindersView.vue'
import LinksView from '@/views/LinksView.vue'
import DailyNewsView from '@/views/DailyNewsView.vue'
import QuizView from '@/views/QuizView.vue'
import MediaView from '@/views/MediaView.vue'
import SettingsView from '@/views/SettingsView.vue'
import PlaceholderView from '@/views/PlaceholderView.vue'

const routes = [
  {
    path: '/',
    component: MainLayout,
    children: [
      {
        path: '',
        name: 'Dashboard',
        component: Dashboard,
        meta: { title: '工作台首页', group: '概览' }
      },
      {
        path: 'archive/:category?',
        name: 'Archive',
        component: ArchiveView,
        meta: { title: '工作资料归档', group: '第一类 · 资料归档' }
      },
      {
        path: 'students',
        name: 'Students',
        component: StudentsView,
        meta: { title: '学生信息管理', group: '第二类 · 学生数据' }
      },
      {
        path: 'talks',
        name: 'Talks',
        component: TalksView,
        meta: { title: '谈心谈话记录', group: '第二类 · 学生数据' }
      },
      {
        path: 'employment',
        name: 'Employment',
        component: EmploymentView,
        meta: { title: '毕业就业统计', group: '第二类 · 学生数据' }
      },
      {
        path: 'dorm-check',
        name: 'DormCheck',
        component: PlaceholderView,
        meta: {
          title: '学生定位查寝（预留）',
          group: '第二类 · 学生数据',
          stage: '后续版本预留',
          desc: '根据你的选择，第一版暂不上线学生定位查寝，已为你预留导航入口。后续可根据需要扩展局域网扫码签到或轻量签到页。'
        }
      },
      {
        path: 'reminders',
        name: 'Reminders',
        component: RemindersView,
        meta: { title: '提醒与日程', group: '第三类 · 快捷工具' }
      },
      {
        path: 'links',
        name: 'Links',
        component: LinksView,
        meta: { title: '常用链接入口', group: '第三类 · 快捷工具' }
      },
      {
        path: 'daily-news',
        name: 'DailyNews',
        component: DailyNewsView,
        meta: { title: '每日时政与思政', group: '第三类 · 快捷工具' }
      },
      {
        path: 'quiz',
        name: 'Quiz',
        component: QuizView,
        meta: { title: '素能大赛每日题库', group: '第三类 · 快捷工具' }
      },
      {
        path: 'media',
        name: 'Media',
        component: MediaView,
        meta: { title: '小红书与公众号', group: '第三类 · 快捷工具' }
      },
      {
        path: 'settings',
        name: 'Settings',
        component: SettingsView,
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
