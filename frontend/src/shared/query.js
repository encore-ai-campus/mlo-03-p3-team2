export function queryText(value, { trim = true } = {}) {
  const text = String([value].flat()[0] ?? '')
  return trim ? text.trim() : text
}

// 예전 검색 주소(/#/search?q=)의 검색어를 반환하고, 다른 주소면 null을 반환한다.
// 이미 디코딩된 hash 대신 전체 주소를 받아야 C++, A&B 같은 검색어가 유지된다.
export function legacySearchQuery(fullPath) {
  const match = fullPath.match(/^\/(?:\?[^#]*)?#\/?search(?:\?(.*))?$/)
  return match && (new URLSearchParams(match[1]).get('q') ?? '')
}
