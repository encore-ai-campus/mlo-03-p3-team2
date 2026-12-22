// localStorage에 저장한 여러 목록을 화면 상태와 맞춘다. lists는 { 저장 키: { get, set } }이다.
export function createStoredLists(lists) {
  let canStore = true

  function read(key) {
    const text = localStorage.getItem(key)
    try {
      const value = JSON.parse(text)
      return Array.isArray(value) ? value : []
    } catch {
      return []
    }
  }

  function reload() {
    if (!canStore) return
    try {
      const entries = Object.entries(lists).map(([key, list]) => [list, read(key)])
      entries.forEach(([list, value]) => list.set(value))
    } catch {
      // 저장할 수 없는 환경에서는 현재 화면에서만 유지한다.
      canStore = false
    }
  }

  // 다른 탭의 변경을 덮어쓰지 않도록 저장된 최신 값에 변경을 적용한다.
  function update(change) {
    reload()
    const result = change()
    if (!canStore) return result
    try {
      for (const [key, { get }] of Object.entries(lists)) {
        localStorage.setItem(key, JSON.stringify(get()))
      }
    } catch {
      canStore = false
    }
    return result
  }

  return { reload, update }
}
