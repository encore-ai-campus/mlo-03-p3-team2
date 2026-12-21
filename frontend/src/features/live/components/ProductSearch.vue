<script setup>
import { onBeforeUnmount, ref } from 'vue'
import { searchProducts } from '../api/products'
import { broadcasts } from '../data/broadcasts'
import { formatPrice } from '../data/liveShop'

const input = ref('')
const keyword = ref('')
const items = ref([])
const nextAfterId = ref(null)
const isLoading = ref(false)
const error = ref('')
let activeRequest

async function loadResults(afterId = null) {
  activeRequest?.abort()
  const request = new AbortController()
  activeRequest = request
  isLoading.value = true
  error.value = ''

  try {
    const page = await searchProducts(keyword.value, { afterId, signal: request.signal })
    if (request.signal.aborted) return

    items.value = afterId === null ? page.items : [...items.value, ...page.items]
    nextAfterId.value = page.next_after_id
  } catch {
    if (!request.signal.aborted) {
      error.value = '상품을 불러오지 못했어요. 잠시 후 다시 검색해 주세요.'
    }
  } finally {
    if (activeRequest === request) {
      activeRequest = undefined
      isLoading.value = false
    }
  }
}

function resetResults() {
  activeRequest?.abort()
  activeRequest = undefined
  isLoading.value = false
  items.value = []
  nextAfterId.value = null
  error.value = ''
}

function submitSearch() {
  keyword.value = input.value.trim()
  resetResults()
  if (keyword.value) loadResults()
}

function clearSearch() {
  input.value = ''
  submitSearch()
}

function productRoute(item) {
  const broadcast = broadcasts.find((entry) => entry.id === item.broadcast_key)
  return broadcast
    ? { name: 'live', params: { id: broadcast.routeId }, query: { product: item.product_key } }
    : { name: 'shows' }
}

onBeforeUnmount(() => activeRequest?.abort())
</script>

<template>
  <section class="product-search" aria-labelledby="product-search-title">
    <form class="product-search-form" role="search" @submit.prevent="submitSearch">
      <label id="product-search-title" for="product-search">상품명 검색</label>
      <input
        id="product-search"
        v-model="input"
        type="search"
        placeholder="예: 토마토, 버섯"
        maxlength="80"
      />
      <button class="button button--coral" type="submit">검색</button>
      <button v-if="keyword" class="button button--outline" type="button" @click="clearSearch">
        초기화
      </button>
    </form>

    <p v-if="error" role="alert">{{ error }}</p>
    <p v-else-if="isLoading" role="status">상품을 검색하고 있어요.</p>
    <p v-else-if="keyword && !items.length" role="status">“{{ keyword }}”에 해당하는 상품이 없어요.</p>
    <p v-else-if="items.length" role="status">“{{ keyword }}” 검색 결과 {{ items.length }}개 표시 중</p>

    <ul v-if="items.length" class="product-search-results">
      <li v-for="item in items" :key="item.id">
        <RouterLink :to="productRoute(item)">
          <strong>{{ item.name }}</strong>
          <span>{{ formatPrice(item.price) }}</span>
        </RouterLink>
      </li>
    </ul>

    <button
      v-if="nextAfterId !== null"
      class="button button--outline"
      type="button"
      :disabled="isLoading"
      @click="loadResults(nextAfterId)"
    >
      상품 더 보기
    </button>
  </section>
</template>

<style scoped>
.product-search {
  margin-block: var(--s8);
  padding: var(--s5);
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius);
}

.product-search-form {
  display: flex;
  flex-wrap: wrap;
  gap: var(--s2);
}

.product-search-form label {
  flex-basis: 100%;
  font-weight: 700;
}

.product-search-form input {
  flex: 1 1 12rem;
  min-width: 0;
  min-height: var(--touch);
  padding-inline: var(--s3);
  color: var(--ink);
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  font: inherit;
}

.product-search p {
  margin-block-start: var(--s3);
}

.product-search-results {
  margin-block: var(--s3);
  padding: 0;
  list-style: none;
}

.product-search-results a {
  display: flex;
  justify-content: space-between;
  gap: var(--s2);
  padding-block: var(--s3);
  border-block-end: 1px solid var(--line);
}

.product-search-results span {
  white-space: nowrap;
}
</style>
