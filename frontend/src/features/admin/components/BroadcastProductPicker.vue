<script setup>
import { computed, onScopeDispose, ref, watch } from 'vue'
import { linkProduct } from '../api/console.js'
import { readSession } from '../../auth/data/session.js'
import { useSession } from '../../auth/hooks/useSession'
import { searchProducts } from '../../live/api/catalog.js'
import ProductThumb from '../../live/components/ProductThumb.vue'
import { formatNumber } from '../../../shared/format.js'

const props = defineProps({
  routeKey: { type: String, required: true },
  products: { type: Array, required: true },
})
const emit = defineEmits(['added'])
const { syncSession } = useSession()
const isOpen = ref(false)
const keyword = ref('')
const items = ref([])
const total = ref(0)
const page = ref(0)
const searching = ref(false)
const searchError = ref('')
const addingId = ref(null)
const addedIds = ref([])
watch(() => props.products, (products, previous) => {
  addedIds.value = []
  if (products.length < previous.length) success.value = ''
})
const linkedIds = computed(() => new Set([...props.products.map(product => product.id), ...addedIds.value]))
const addError = ref('')
const success = ref('')
const addController = new AbortController()
let searchController
let submittedKeyword

onScopeDispose(() => {
  searchController?.abort()
  addController.abort()
})

async function search(nextPage) {
  if (nextPage === 1) {
    if (!keyword.value.trim()) return
    submittedKeyword = keyword.value.trim()
    items.value = []
    total.value = 0
    page.value = 0
    addError.value = ''
    success.value = ''
  }
  searchController?.abort()
  searchController = new AbortController()
  const { signal } = searchController
  searching.value = true
  searchError.value = ''
  try {
    const result = await searchProducts(submittedKeyword, nextPage, signal)
    if (signal.aborted) return
    items.value.push(...result.items)
    total.value = result.total_count
    page.value = nextPage
  } catch (cause) {
    if (!signal.aborted) searchError.value = cause.message
  } finally {
    if (!signal.aborted) searching.value = false
  }
}

async function add(product) {
  const { signal } = addController
  addingId.value = product.id
  addError.value = ''
  success.value = ''
  try {
    await syncSession()
    signal.throwIfAborted()
    await linkProduct(props.routeKey, product.id, readSession()?.access_token, signal)
    if (signal.aborted) return
    addedIds.value.push(product.id)
    success.value = `'${product.name}' 상품을 추가했습니다.`
    emit('added')
  } catch (cause) {
    if (!signal.aborted) addError.value = cause.message
  } finally {
    addingId.value = null
  }
}
</script>

<template>
  <div class="picker">
    <button v-if="!isOpen" type="button" @click="isOpen = true">상품 추가</button>
    <template v-else>
      <form @submit.prevent="search(1)">
        <label for="product-search">상품명으로 검색</label>
        <button type="button" @click="isOpen = false">닫기</button>
        <input id="product-search" v-model="keyword" type="search" placeholder="상품명을 입력하세요" />
        <button type="submit">검색</button>
      </form>
      <p v-if="searching" role="status">상품을 검색하는 중입니다.</p>
      <p v-else-if="searchError" role="alert">{{ searchError }}</p>
      <p v-else-if="page && !items.length">검색 결과가 없습니다.</p>
      <p v-if="addError" role="alert">{{ addError }}</p>
      <p v-if="success" role="status">{{ success }}</p>
      <div v-if="items.length" class="results">
        <article v-for="product in items" :key="product.id">
          <div class="thumb"><ProductThumb :product="product" :size="96" /></div>
          <div>
            <strong>{{ product.name }}</strong>
            <b>{{ formatNumber(product.sale_price) }}원</b>
            <span>재고 {{ formatNumber(product.stock_qty) }}개</span>
          </div>
          <button
            type="button"
            :aria-label="`${product.name} ${linkedIds.has(product.id) ? '추가됨' : '추가'}`"
            :disabled="linkedIds.has(product.id) || addingId !== null"
            @click="add(product)"
          >
            {{ linkedIds.has(product.id) ? '추가됨' : addingId === product.id ? '추가 중' : '추가' }}
          </button>
        </article>
      </div>
      <button v-if="items.length < total" type="button" :disabled="searching" @click="search(page + 1)">더 보기</button>
    </template>
  </div>
</template>

<style scoped>
.picker { display: grid; gap: 12px; margin-top: 12px; font-size: 12px; overflow-wrap: anywhere; }
form, article { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 8px; }
label, button { font-weight: 700; }
input, button { min-width: 0; min-height: 36px; padding: 0 10px; border: 1px solid var(--line-strong); border-radius: 9px; font-size: inherit; }
button:hover:not(:disabled) { background: var(--brand-tint); color: var(--brand-strong); }
button[type="submit"] { background: var(--brand-strong); border-color: var(--brand-strong); color: #fff; }
button:disabled { background: var(--bg-soft); color: var(--text-muted); cursor: not-allowed; }
[role="alert"] { color: var(--danger); }
.results { max-height: min(420px, 50dvh); overflow: auto; }
article { grid-template-columns: 44px minmax(0, 1fr) auto; padding: 12px 0; border-top: 1px solid var(--line); }
.thumb { display: grid; place-items: center; height: 44px; overflow: hidden; border-radius: 8px; background: var(--bg-soft); }
.thumb :deep(.pimg) { width: 44px; height: 44px; object-fit: cover; }
b { display: block; margin: 4px 0; font-size: 13px; }
span { color: var(--text-muted); }
</style>
