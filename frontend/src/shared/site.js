const adminHost = import.meta.env?.VITE_ADMIN_HOST || 'admin.enshora.kro.kr'

export const isAdminSite = window.location.hostname === adminHost

// 관리자 화면에서 이용자 사이트(admin.을 뺀 호스트)의 주소를 만든다.
export function shopUrl(path) {
  const url = new URL(path, window.location.origin)
  url.hostname = url.hostname.replace(/^admin\./, '')
  return url.href
}
