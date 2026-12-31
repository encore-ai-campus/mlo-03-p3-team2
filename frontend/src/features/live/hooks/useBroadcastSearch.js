import { onScopeDispose, reactive } from 'vue'
import { searchBroadcasts } from '../api/catalog'

const emptyResults = () => ({
  items: [], nextAfterId: null, isLoading: false, message: '', hasMore: false,
})

export function useBroadcastSearch() {
  const results = reactive(emptyResults())
  let controller
  let keyword
  let pageCount = 0

  async function loadPage(afterId) {
    const { signal } = controller
    results.isLoading = true
    if (afterId === null) results.message = '방송을 검색하고 있어요.'
    try {
      const page = await searchBroadcasts(keyword, afterId, signal)
      if (signal.aborted) return
      results.items.push(...page.items)
      results.nextAfterId = page.next_after_id
      results.hasMore = page.next_after_id !== null
      results.message = results.items.length ? '' : '조건에 맞는 방송이 없어요.'
      return ++pageCount
    } catch (error) {
      if (signal.aborted) return
      // 더 보기 버튼으로 실패한 페이지를 다시 요청할 수 있게 한다.
      if (afterId === null) results.message = error.message
      results.hasMore = true
    } finally {
      if (!signal.aborted) results.isLoading = false
    }
  }

  async function search(query, pages) {
    controller?.abort()
    controller = new AbortController()
    const { signal } = controller
    keyword = query
    pageCount = 0
    Object.assign(results, emptyResults())
    if (!query || !await loadPage(null)) return
    while (!signal.aborted && pageCount < pages && results.hasMore) {
      if (!await loadPage(results.nextAfterId)) break
    }
  }

  onScopeDispose(() => controller?.abort())
  return { results, search, loadMore: () => loadPage(results.nextAfterId) }
}
