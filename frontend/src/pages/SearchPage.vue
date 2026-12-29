<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { searchProducts } from '../features/live/api/catalog'
import ProductGrid from '../features/live/components/ProductGrid.vue'
import { broadcastPath } from '../features/live/data/broadcastPath'
import { useBroadcastSearch } from '../features/live/hooks/useBroadcastSearch'
import { useProducts } from '../features/live/hooks/useProducts'
import { queryText } from '../shared/query'

const route = useRoute()
const keyword = ref('')
const { products, loadProducts, resetProducts } = useProducts()
const { results, search, loadMore } = useBroadcastSearch()
const countLabel = computed(() => ({
  idle: '0개',
  loading: '조회 중',
  error: '조회 실패',
  ready: `${products.totalCount.toLocaleString('ko-KR')}개`,
})[products.status])

// 같은 검색어로 다시 검색해도 새 query 객체가 전달되어 결과를 다시 불러온다.
watch(() => route.query, (query) => {
  if (route.name !== 'search') return
  keyword.value = queryText(query.q)
  search(keyword.value)
  if (keyword.value) loadProducts((signal) => searchProducts(keyword.value, signal))
  else resetProducts()
}, { immediate: true })
</script>

<template>
  <section class="page container">
    <div class="page__head">
      <div><h1>{{ keyword ? `‘${keyword}’ 검색 결과` : '상품·방송 검색' }}</h1></div>
    </div>
    <section class="db-search-section" aria-labelledby="product-results-title">
      <div class="section__head section__head--sub">
        <div>
          <h2 id="product-results-title">
            상품 검색 결과 <span class="search-count">{{ countLabel }}</span>
          </h2>
          <p>Enshora 상품 DB에서 찾은 결과</p>
        </div>
      </div>
      <ProductGrid :products="products" idle-message="검색어를 입력해 주세요." />
    </section>
    <section class="db-search-section" aria-labelledby="broadcast-results-title">
      <div class="section__head section__head--sub">
        <h2 id="broadcast-results-title">라이브·다시보기 검색 결과</h2>
      </div>
      <div class="db-product-grid" aria-live="polite">
        <p v-if="results.message" class="db-product-state">{{ results.message }}</p>
        <component
          v-for="video in results.items"
          :is="video.route_key || video.broadcast_key ? 'RouterLink' : 'article'"
          :key="video.id"
          :to="broadcastPath(video.playback_type, video.route_key || video.broadcast_key)"
          class="db-product-card"
        >
          <span class="db-product-card__label">
            {{ video.playback_type === 'live' ? '라이브' : '다시보기' }}
          </span>
          <h3>{{ video.video_title }}</h3>
          <p v-if="video.broadcast_title !== video.video_title">{{ video.broadcast_title }}</p>
        </component>
      </div>
      <button
        v-show="results.hasMore"
        class="btn-more"
        type="button"
        :disabled="results.isLoading"
        @click="loadMore"
      >
        방송 더 보기
      </button>
    </section>
  </section>
</template>

<style scoped>
.search-count {
  color: var(--text-3);
  font-weight: 600;
}
</style>
