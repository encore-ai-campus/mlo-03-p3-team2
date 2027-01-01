<script setup>
import { computed, nextTick, ref, watch, watchEffect } from 'vue'
import { useRouter } from 'vue-router'
import { SEARCH_PAGE_SIZE, searchProducts } from '../features/live/api/catalog'
import { fetchBroadcastDetail } from '../features/live/api/liveBroadcasts'
import BroadcastCard from '../features/live/components/BroadcastCard.vue'
import BroadcastSkeleton from '../features/live/components/BroadcastSkeleton.vue'
import ProductGrid from '../features/live/components/ProductGrid.vue'
import { broadcasts as catalog, catalogState, categories, loadCategories } from '../features/live/data/broadcastCatalog'
import { useBroadcastSearch } from '../features/live/hooks/useBroadcastSearch'
import { useSearchResults } from '../features/live/hooks/useSearchResults'
import PageNav from '../shared/components/PageNav.vue'
import { queryText } from '../shared/query'
import { changeQuery } from '../shared/routeState'

const router = useRouter()
const route = router.currentRoute
const keyword = computed(() => queryText(route.value.query.q))
const { results: products, load: loadProducts, reset: resetProducts } = useSearchResults()
const { results: broadcasts, search: searchBroadcasts } = useBroadcastSearch()

function readPage(value) {
  const page = Number(value)
  return typeof value === 'string' && /^\d+$/.test(value) && Number.isSafeInteger(page) && page > 0 ? page : 1
}

const productPage = computed(() => readPage(route.value.query.product_page))
const broadcastPage = computed(() => readPage(route.value.query.broadcast_page))
const totalPages = (results) => Math.max(1, Math.ceil(results.totalCount / SEARCH_PAGE_SIZE))
const countLabel = (results) => ({
  idle: '0개',
  loading: '조회 중',
  error: '조회 실패',
  ready: `${results.totalCount.toLocaleString('ko-KR')}개`,
})[results.status]
const pageQuery = (page) => page === 1 ? null : page

function loadProductPage() {
  const q = keyword.value
  const page = productPage.value
  if (q) return loadProducts((signal) => searchProducts(q, page, signal))
  resetProducts()
}

function loadBroadcastPage() {
  if (keyword.value && !categories.length && !catalogState.categories.isLoading) loadCategories()
  return searchBroadcasts(keyword.value, broadcastPage.value)
}

watch(route, (current, previous) => {
  if (current.name !== 'search') return
  // 같은 주소로 강제 이동하면 페이지를 유지한 채 두 결과를 갱신한다.
  const searchAgain = previous?.name !== 'search'
    || keyword.value !== queryText(previous.query.q)
    || current.fullPath === previous.fullPath
  if (searchAgain || productPage.value !== readPage(previous.query.product_page)) loadProductPage()
  if (searchAgain || broadcastPage.value !== readPage(previous.query.broadcast_page)) loadBroadcastPage()
}, { immediate: true })

// 방송 목록에는 대표 상품만 있어, 켜진 방송의 상세에서 판매 상품을 모은다.
const liveIds = ref(new Set())
watch(() => catalog.live, async (lives) => {
  const details = await Promise.all(lives.map(({ routeId }) => fetchBroadcastDetail(routeId).catch(() => null)))
  liveIds.value = new Set(details.flatMap((detail) => detail?.products.map(({ id }) => id) ?? []))
}, { immediate: true })

watchEffect(() => {
  if (route.value.name !== 'search') return
  const patch = {}
  if (products.status === 'ready' && productPage.value > totalPages(products)) {
    patch.product_page = pageQuery(totalPages(products))
  }
  if (broadcasts.status === 'ready' && broadcastPage.value > totalPages(broadcasts)) {
    patch.broadcast_page = pageQuery(totalPages(broadcasts))
  }
  // 뒤로 돌아온 페이지가 줄었어도 저장된 스크롤을 계속 복원한다.
  if (Object.keys(patch).length) changeQuery(router, patch, { replace: true, restoreScroll: true })
}, { flush: 'post' })

async function goToPage(key, page, titleId) {
  const failure = await changeQuery(router, { [key]: pageQuery(page) })
  if (failure || route.value.name !== 'search' || readPage(route.value.query[key]) !== page) return
  await nextTick()
  document.getElementById(titleId)?.scrollIntoView()
}
</script>

<template>
  <section class="page container">
    <div class="page__head">
      <div><h1>{{ keyword ? `‘${keyword}’ 검색 결과` : '상품·방송 검색' }}</h1></div>
    </div>
    <section class="db-search-section" aria-labelledby="product-results-title">
      <div class="section__head section__head--sub">
        <h2 id="product-results-title">
          상품 검색 결과 <span class="search-count">{{ countLabel(products) }}</span>
        </h2>
      </div>
      <ProductGrid :products="products" :live-ids="liveIds" idle-message="검색어를 입력해 주세요." />
      <PageNav
        :page="productPage" :total-pages="totalPages(products)" label="상품 검색 결과 페이지"
        @change="goToPage('product_page', $event, 'product-results-title')"
      />
    </section>
    <section class="db-search-section" aria-labelledby="broadcast-results-title">
      <div class="section__head section__head--sub">
        <h2 id="broadcast-results-title">
          라이브·다시보기 검색 결과 <span class="search-count">{{ countLabel(broadcasts) }}</span>
        </h2>
      </div>
      <div class="grid" aria-live="polite">
        <BroadcastSkeleton v-if="broadcasts.status === 'loading'" type="replay" />
        <div v-else-if="broadcasts.status === 'error'" class="db-product-state">
          <p>{{ broadcasts.error }}</p>
          <button class="btn-more search-retry" type="button" @click="loadBroadcastPage">다시 시도</button>
        </div>
        <p v-else-if="broadcasts.status === 'ready' && !broadcasts.items.length" class="db-product-state">
          조건에 맞는 방송이 없어요.
        </p>
        <BroadcastCard v-for="item in broadcasts.items" :key="item.id" :item="item" is-search />
      </div>
      <PageNav
        :page="broadcastPage" :total-pages="totalPages(broadcasts)" label="방송 검색 결과 페이지"
        @change="goToPage('broadcast_page', $event, 'broadcast-results-title')"
      />
    </section>
  </section>
</template>

<style scoped>
h2 { flex-wrap: wrap; scroll-margin-top: var(--header-h); }
.search-count { color: var(--text-muted); font-weight: 600; }
.search-retry { margin-top: 12px; }
</style>
