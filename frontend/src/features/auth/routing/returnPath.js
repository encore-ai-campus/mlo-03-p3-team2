// 로그인 후 돌아갈 주소. 외부 사이트로 이동하지 않도록 앱 내부 경로만 허용한다.
export function getReturnPath(value, fallback = '/') {
  if (typeof value !== 'string' || !value.startsWith('/')) return fallback
  if (value.startsWith('//') || value.startsWith('/\\')) return fallback
  if (value === '/login' || value === '/signup') return fallback
  return value
}
