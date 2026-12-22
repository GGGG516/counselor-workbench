/**
 * 返回本地时区日期字符串 YYYY-MM-DD（避免 toISOString() 在北京时间 00:00~07:59 少一天）
 */
export function getLocalDateStr(d = new Date()) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}
