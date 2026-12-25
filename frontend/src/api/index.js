import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 90000,
  withCredentials: true
})

let onLockedHandler = null
export function registerLockedHandler(fn) {
  onLockedHandler = fn
}

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err?.response?.status === 401 && err?.response?.data?.locked && onLockedHandler) {
      onLockedHandler()
    }
    return Promise.reject(err)
  }
)

export const authApi = {
  status: () => api.get('/auth/status').then((r) => r.data),
  unlock: (password) => api.post('/auth/unlock', { password }).then((r) => r.data),
  lock: () => api.post('/auth/lock').then((r) => r.data),
  setup: (payload) => api.post('/auth/setup', payload).then((r) => r.data),
  updatePrefs: (payload) => api.post('/auth/prefs', payload).then((r) => r.data),
  disable: (current_password) => api.post('/auth/disable', { current_password }).then((r) => r.data)
}

export const dashboardApi = {
  get: () => api.get('/dashboard').then((r) => r.data)
}

export const settingsApi = {
  get: () => api.get('/settings').then((r) => r.data.data),
  getWithPresets: () => api.get('/settings').then((r) => r.data),
  update: (values) => api.put('/settings', { values }).then((r) => r.data),
  testAi: (payload) => api.post('/settings/test-ai', payload).then((r) => r.data)
}

export const archiveApi = {
  tree: (category = '') =>
    api.get('/archive/tree', { params: category ? { category } : {} }).then((r) => r.data),
  list: (path = '') => api.get('/archive/list', { params: { path } }).then((r) => r.data),
  search: (q, scope = '') =>
    api.get('/archive/search', { params: { q, scope } }).then((r) => r.data.items),
  recent: (limit = 15) =>
    api.get('/archive/recent', { params: { limit } }).then((r) => r.data.items),
  upload: (path, fileList) => {
    const form = new FormData()
    form.append('path', path)
    for (const f of fileList) {
      form.append('files', f)
    }
    return api.post('/archive/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' }
    }).then((r) => r.data)
  },
  mkdir: (parent, name) => api.post('/archive/mkdir', { parent, name }).then((r) => r.data),
  rename: (path, new_name) => api.post('/archive/rename', { path, new_name }).then((r) => r.data),
  remove: (path) => api.delete('/archive/item', { params: { path } }).then((r) => r.data),
  open: (path) => api.post('/archive/open', { path }).then((r) => r.data),
  reveal: (path) => api.post('/archive/reveal', { path }).then((r) => r.data),
  downloadUrl: (path) => `/api/archive/download?path=${encodeURIComponent(path)}`
}

export const studentsApi = {
  list: (params = {}) => api.get('/students', { params }).then((r) => r.data),
  detail: (id) => api.get(`/students/${id}`).then((r) => r.data),
  create: (data) => api.post('/students', data).then((r) => r.data),
  update: (id, data) => api.put(`/students/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/students/${id}`).then((r) => r.data),
  batchRemove: (ids) => api.post('/students/batch-delete', { ids }).then((r) => r.data),
  importExcel: (file) => {
    const form = new FormData()
    form.append('file', file)
    return api.post('/students/import', form, {
      headers: { 'Content-Type': 'multipart/form-data' }
    }).then((r) => r.data)
  },
  templateUrl: '/api/students/template/download',
  exportUrl: '/api/students/export'
}

export const talksApi = {
  list: (params = {}) => api.get('/talks', { params }).then((r) => r.data),
  reminders: () => api.get('/talks/reminders').then((r) => r.data),
  create: (data) => api.post('/talks', data).then((r) => r.data),
  update: (id, data) => api.put(`/talks/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/talks/${id}`).then((r) => r.data),
  exportUrl: '/api/talks/export'
}

export const employmentApi = {
  list: (params = {}) => api.get('/employment', { params }).then((r) => r.data),
  stats: () => api.get('/employment/stats').then((r) => r.data),
  create: (data) => api.post('/employment', data).then((r) => r.data),
  update: (id, data) => api.put(`/employment/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/employment/${id}`).then((r) => r.data),
  importExcel: (file) => {
    const form = new FormData()
    form.append('file', file)
    return api.post('/employment/import', form, {
      headers: { 'Content-Type': 'multipart/form-data' }
    }).then((r) => r.data)
  },
  templateUrl: '/api/employment/template/download',
  exportUrl: '/api/employment/export'
}

export const remindersApi = {
  list: (status = 'all') => api.get('/reminders', { params: { status } }).then((r) => r.data.items),
  due: () => api.get('/reminders/due').then((r) => r.data.items),
  create: (data) => api.post('/reminders', data).then((r) => r.data),
  update: (id, data) => api.put(`/reminders/${id}`, data).then((r) => r.data),
  toggle: (id) => api.post(`/reminders/${id}/toggle`).then((r) => r.data),
  archiveSystemPushes: () => api.post('/reminders/archive-system-pushes').then((r) => r.data),
  remove: (id) => api.delete(`/reminders/${id}`).then((r) => r.data)
}

export const linksApi = {
  list: () => api.get('/links').then((r) => r.data),
  create: (data) => api.post('/links', data).then((r) => r.data),
  update: (id, data) => api.put(`/links/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/links/${id}`).then((r) => r.data)
}

export const dailyNewsApi = {
  list: (push_date = '') =>
    api.get('/daily-news', { params: push_date ? { push_date } : {} }).then((r) => r.data),
  refresh: (push_date = '', force = true) =>
    api.post('/daily-news/refresh', { push_date, force }).then((r) => r.data),
  markRead: (id) => api.post(`/daily-news/${id}/read`).then((r) => r.data)
}

export const quizApi = {
  get: (quiz_date = '') =>
    api.get('/quiz', { params: quiz_date ? { quiz_date } : {} }).then((r) => r.data),
  generate: (quiz_date = '', force = true) =>
    api.post('/quiz/generate', { quiz_date, force }).then((r) => r.data),
  submit: (quiz_date, answers) =>
    api.post('/quiz/submit', { quiz_date, answers }).then((r) => r.data),
  wrongBook: () => api.get('/quiz/wrong-book').then((r) => r.data.items),
  addWrong: (data) => api.post('/quiz/wrong-book', data).then((r) => r.data),
  removeWrong: (id) => api.delete(`/quiz/wrong-book/${id}`).then((r) => r.data)
}

export const mediaApi = {
  list: (params = {}) => api.get('/media', { params }).then((r) => r.data),
  stats: () => api.get('/media/stats').then((r) => r.data),
  create: (data) => api.post('/media', data).then((r) => r.data),
  update: (id, data) => api.put(`/media/${id}`, data).then((r) => r.data),
  remove: (id) => api.delete(`/media/${id}`).then((r) => r.data),
  aiAssist: (data) => api.post('/media/ai-assist', data).then((r) => r.data)
}

export const backupApi = {
  list: () => api.get('/backup/list').then((r) => r.data),
  create: (include_archive = false) =>
    api.post('/backup/create', { include_archive }).then((r) => r.data),
  downloadUrl: (name) => `/api/backup/download?name=${encodeURIComponent(name)}`,
  remove: (name) => api.delete('/backup/item', { params: { name } }).then((r) => r.data),
  restore: (file) => {
    const form = new FormData()
    form.append('file', file)
    return api.post('/backup/restore', form, {
      headers: { 'Content-Type': 'multipart/form-data' }
    }).then((r) => r.data)
  }
}

export const syncApi = {
  exportPackage: (password) =>
    api.post('/sync/export', { password }, { responseType: 'blob' }),
  mergePackage: (file, password) => {
    const form = new FormData()
    form.append('file', file)
    form.append('password', password)
    return api.post('/sync/merge', form, {
      headers: { 'Content-Type': 'multipart/form-data' }
    }).then((r) => r.data)
  },
  apkDownloadUrl: '/api/sync/android-apk/download',
  mobileHtmlDownloadUrl: '/api/sync/mobile-app/download'
}

export const updatesApi = {
  info: () => api.get('/updates/info').then((r) => r.data),
  check: (custom_url = '') =>
    api.get('/updates/check', { params: custom_url ? { custom_url } : {} }).then((r) => r.data),
  applyOnline: (payload = {}) =>
    api.post('/updates/apply-online', payload, { timeout: 120000 }).then((r) => r.data),
  applyFile: (file) => {
    const form = new FormData()
    form.append('file', file)
    return api.post('/updates/apply-file', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000
    }).then((r) => r.data)
  },
  health: () => api.get('/health', { timeout: 2500 }).then((r) => r.data)
}

export const assistantApi = {
  status: () => api.get('/assistant/status').then((r) => r.data),
  schemas: () => api.get('/assistant/schemas').then((r) => r.data.schemas),
  uploadFile: (file) => {
    const form = new FormData()
    form.append('file', file)
    return api.post('/assistant/files/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000
    }).then((r) => r.data)
  },
  rematchFile: (fileId, target_table) =>
    api.post(`/assistant/files/${encodeURIComponent(fileId)}/rematch`, { target_table }).then((r) => r.data),
  sessions: () => api.get('/assistant/sessions').then((r) => r.data),
  messages: (sessionId) => api.get(`/assistant/sessions/${sessionId}/messages`).then((r) => r.data),
  deleteSession: (sessionId) => api.delete(`/assistant/sessions/${sessionId}`).then((r) => r.data),
  chat: (payload) => api.post('/assistant/chat', payload, { timeout: 120000 }).then((r) => r.data),
  confirmAction: (payload) => api.post('/assistant/actions/confirm', payload).then((r) => r.data),
  dismissAction: (payload) => api.post('/assistant/actions/dismiss', payload).then((r) => r.data)
}

export default api
