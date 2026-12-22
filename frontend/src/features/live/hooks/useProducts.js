import { onScopeDispose, reactive } from 'vue'

export function useProducts() {
  const products = reactive({ items: [], totalCount: 0, status: 'idle', error: '' })
  let controller

  function reset() {
    controller?.abort()
    Object.assign(products, { items: [], totalCount: 0, status: 'idle', error: '' })
  }

  async function loadProducts(fetchPage) {
    reset()
    const { signal } = (controller = new AbortController())
    products.status = 'loading'
    try {
      const page = await fetchPage(signal)
      if (signal.aborted) return
      Object.assign(products, {
        items: page.items,
        totalCount: page.total_count ?? page.items.length,
        status: 'ready',
      })
    } catch (error) {
      if (!signal.aborted) Object.assign(products, { status: 'error', error: error.message })
    }
  }

  onScopeDispose(() => controller?.abort())
  return { products, loadProducts, resetProducts: reset }
}
