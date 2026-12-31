import { onScopeDispose, reactive } from 'vue'

export function useSearchResults() {
  const results = reactive({ items: [], totalCount: 0, status: 'idle', error: '' })
  let controller

  function reset() {
    controller?.abort()
    Object.assign(results, { items: [], totalCount: 0, status: 'idle', error: '' })
  }

  async function load(fetchPage) {
    reset()
    const { signal } = (controller = new AbortController())
    results.status = 'loading'
    try {
      const page = await fetchPage(signal)
      if (signal.aborted) return
      Object.assign(results, {
        items: page.items,
        totalCount: page.total_count ?? page.items.length,
        status: 'ready',
      })
    } catch (error) {
      if (!signal.aborted) Object.assign(results, { status: 'error', error: error.message })
    }
  }

  onScopeDispose(() => controller?.abort())
  return { results, load, reset }
}
