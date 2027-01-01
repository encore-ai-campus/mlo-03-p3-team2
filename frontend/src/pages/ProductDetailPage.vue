<script setup>
import { omniUrl } from '../shared/omni.js'
import { computed, onScopeDispose, ref, watch } from 'vue'
import AppIcon from '../shared/components/AppIcon.vue'
import LoadingSpinner from '../shared/components/LoadingSpinner.vue'
import { formatNumber } from '../shared/format'
import { getProduct, recordProductView } from '../features/live/api/catalog'
import { useRoute, useRouter } from 'vue-router'
import { useShop } from '../features/live/hooks/useShop'
import ProductPrice from '../features/live/components/ProductPrice.vue'
import ProductThumb from '../features/live/components/ProductThumb.vue'

const props = defineProps({ id: { type: String, required: true } })
const route = useRoute()
const router = useRouter()
const { addProductToCart, isCartMutating } = useShop()
const detail = ref(null)
const status = ref('loading')
const quantity = ref(1)
let controller

const isSoldOut = computed(() => detail.value?.stock_qty <= 0)
const price = computed(() => detail.value?.sale_price ?? detail.value?.price ?? 0)
const related = computed(() => detail.value?.related_products ?? [])
const productDescription = computed(() => detail.value?.description?.trim())
const sourceBroadcastId = computed(() => {
  const value = route.query.broadcast_id
  return typeof value === 'string' && /^[1-9]\d*$/.test(value) ? value : undefined
})

watch([() => props.id, sourceBroadcastId], async ([id, broadcastId]) => {
  controller?.abort()
  quantity.value = 1
  detail.value = null
  if (!/^\d+$/.test(id)) {
    status.value = 'missing'
    return
  }

  controller = new AbortController()
  const { signal } = controller
  status.value = 'loading'
  try {
    const product = await getProduct(id, signal)
    if (signal.aborted) return
    detail.value = product
    status.value = 'ready'
    document.title = `${detail.value.name} | Enshora 상품`
    if (broadcastId) {
      void recordProductView(product.id, broadcastId, signal).catch(() => {})
    }
  } catch {
    if (!signal.aborted) status.value = 'error'
  }
}, { immediate: true })

onScopeDispose(() => controller?.abort())

function adjustQuantity(delta) {
  quantity.value = Math.max(1, Math.min(99, detail.value.stock_qty, quantity.value + delta))
}

async function putInCart() {
  if (!detail.value || isSoldOut.value) return
  if (omniUrl(detail.value)) return window.location.assign(omniUrl(detail.value))
  const returnTo = route.fullPath
  const result = await addProductToCart(detail.value.id, quantity.value, sourceBroadcastId.value)
  if (result === 'login' && route.fullPath === returnTo) {
    await router.push({ path: '/login', query: { returnTo } })
  }
}
</script>

<template>
  <section class="product-detail container" aria-live="polite">
    <nav class="product-detail__breadcrumb" aria-label="현재 위치">
      <RouterLink to="/">홈</RouterLink><span aria-hidden="true">/</span>
      <template v-if="detail?.category_name">
        <RouterLink v-if="omniUrl(detail)" to="/omni">× OMNI</RouterLink>
        <span v-else>{{ detail.category_name }}</span><span aria-hidden="true">/</span>
      </template>
      <span>{{ detail?.name ?? '상품 상세' }}</span>
    </nav>

    <div v-if="status === 'loading'" class="product-detail__layout">
      <span class="loading-status" role="status">상품 정보를 불러오는 중이에요.</span>
      <div class="product-detail__visual skeleton-box" aria-hidden="true"><LoadingSpinner /></div>
      <div class="product-detail__info" aria-hidden="true">
        <h1><span class="skeleton-line">&nbsp;</span></h1>
        <div class="product-detail__price"><span class="skeleton-line product-detail__price-line">&nbsp;</span></div>
        <div class="product-detail__facts">
          <div v-for="n in 2" :key="n"><span class="skeleton-line">&nbsp;</span><strong class="skeleton-line">&nbsp;</strong></div>
        </div>
      </div>
    </div>
    <div v-else-if="status === 'error' || status === 'missing'" class="product-detail__message">
      <AppIcon name="search" boxed />
      <h1>{{ status === 'missing' ? '상품을 찾을 수 없어요' : '상품 정보를 불러오지 못했어요' }}</h1>
      <p>{{ status === 'missing' ? '주소가 올바른지 확인해 주세요.' : '잠시 후 다시 시도해 주세요.' }}</p>
      <RouterLink class="product-detail__back" to="/search">상품 검색으로 돌아가기</RouterLink>
    </div>

    <template v-else-if="detail">
      <div class="product-detail__layout">
        <div class="product-detail__visual">
          <ProductThumb
            :key="id"
            :product="detail"
            :size="900"
            :alt="`${detail.name} 상품 사진`"
            loading="eager"
          >
            <span class="product-fallback" aria-hidden="true">Enshora</span>
          </ProductThumb>
        </div>

        <div class="product-detail__info">
          <h1>{{ detail.name }}</h1>

          <div class="product-detail__price">
            <ProductPrice :product="detail" />
          </div>

          <div class="product-detail__facts">
            <div>
              <span>배송</span>
              <strong>{{ detail.is_free_shipping ? '무료배송' : '배송비는 장바구니에서 확인해 주세요' }}</strong>
            </div>
            <div>
              <span>재고</span>
              <strong v-if="detail.stock_qty !== undefined">
                {{ isSoldOut ? '품절' : `${formatNumber(detail.stock_qty)}개 남음` }}
              </strong>
              <strong v-else>재고 정보를 제공하지 않아요</strong>
            </div>
          </div>

          <div v-if="productDescription" class="product-detail__description">
            <h2>상품 설명</h2>
            <p>{{ productDescription }}</p>
          </div>

          <section
            v-if="detail.broadcast_key"
            class="product-detail__reason"
            :class="{ 'product-detail__reason--omni': Boolean(omniUrl(detail)) }"
            aria-labelledby="product-reason-title"
          >
            <span class="product-detail__reason-icon"><AppIcon name="sparkle" /></span>
            <div>
              <h2 id="product-reason-title">방송에서 소개한 상품</h2>
              <p v-if="detail.broadcast_title">{{ detail.broadcast_title }}</p>
              <RouterLink :to="`/live/${detail.broadcast_key}`">
                방송 정보 보기
              </RouterLink>
            </div>
          </section>

          <div v-if="!omniUrl(detail)" class="product-detail__quantity">
            <span>수량</span>
            <div class="product-detail__stepper" aria-label="상품 수량">
              <button type="button" aria-label="수량 줄이기" :disabled="quantity <= 1" @click="adjustQuantity(-1)">
                −
              </button>
              <output aria-live="polite">{{ quantity }}</output>
              <button type="button" aria-label="수량 늘리기" :disabled="quantity >= Math.min(99, detail.stock_qty)" @click="adjustQuantity(1)">+</button>
            </div>
            <strong>{{ formatNumber(price * quantity) }}원</strong>
          </div>

          <div class="product-detail__actions">
            <button
              class="product-detail__cart"
              :class="{ 'product-detail__cart--omni': Boolean(omniUrl(detail)) }"
              type="button"
              :disabled="isSoldOut || isCartMutating"
              @click="putInCart"
            >{{ isSoldOut ? '품절' : omniUrl(detail) ? 'OMNI에서 구매하기' : '장바구니 담기' }}</button>
          </div>
          <p v-if="!omniUrl(detail)" class="product-detail__checkout-note">
            장바구니에서 주문을 접수할 수 있어요.
          </p>
        </div>
      </div>

      <section v-if="related.length" class="product-detail__related" aria-labelledby="related-title">
        <div class="product-detail__section-head">
          <h2 id="related-title">비슷한 상품</h2>
        </div>
        <div class="product-detail__related-grid">
          <RouterLink
            v-for="item in related"
            :key="item.id"
            class="product-detail__related-card"
            :to="`/products/${item.id}`"
          >
            <span class="product-detail__related-image">
              <ProductThumb :product="item" :size="280">
                <span class="product-fallback" aria-hidden="true">Enshora</span>
              </ProductThumb>
            </span>
            <span class="product-detail__related-name">{{ item.name }}</span>
            <ProductPrice class="product-detail__related-price" :product="item" :show-original="false" />
          </RouterLink>
        </div>
      </section>
    </template>

    <div v-if="status === 'ready' && detail" class="product-detail__mobile-buy">
      <div><span>총 상품 금액</span><strong>{{ formatNumber(price * quantity) }}원</strong></div>
      <button
        type="button"
        :class="{ 'is-omni': Boolean(omniUrl(detail)) }"
        :disabled="isSoldOut || isCartMutating"
        @click="putInCart"
      >
        {{ isSoldOut ? '품절' : omniUrl(detail) ? 'OMNI에서 구매하기' : '장바구니 담기' }}
      </button>
    </div>
  </section>
</template>

<style scoped>
.product-detail { padding-top: 22px; padding-bottom: 96px; }
.product-detail__breadcrumb { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; color: var(--text-muted); font-size: 13px; }
.product-detail__breadcrumb a:hover { color: var(--text); }
.product-detail__breadcrumb span:last-child { color: var(--text-2); }
.product-detail__layout {
  display: grid;
  grid-template-columns: minmax(0, 1.08fr) minmax(0, .92fr);
  align-items: start;
  gap: clamp(24px, 5vw, 72px);
  max-width: 1120px;
  margin: 28px auto 0;
}
.product-detail__visual {
  position: relative;
  display: grid;
  width: 100%;
  aspect-ratio: 1;
  place-items: center;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: clamp(14px, 2vw, 22px);
  background: var(--bg-soft);
}
.product-detail__visual :deep(.pimg) {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
}
.product-detail__visual .product-fallback { font-size: clamp(28px, 4vw, 40px); }
.product-detail__info { min-width: 0; padding: 8px 0; overflow-wrap: anywhere; }
.product-detail__info h1 { margin-top: 22px; font-size: clamp(25px, 3vw, 34px); font-weight: 800; line-height: 1.35; letter-spacing: -.04em; }
.product-detail__price { margin-top: 20px; font-size: 34px; letter-spacing: -.04em; }
.product-detail__price-line { width: 60%; }
.product-detail__price :deep(.price) { column-gap: 8px; }
.product-detail__price :deep(del) { font-size: 18px; letter-spacing: -.01em; }
.product-detail__facts { margin-top: 26px; padding: 19px 0; border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); }
.product-detail__facts div { display: grid; grid-template-columns: 62px 1fr; gap: 10px; padding: 6px 0; font-size: 14px; }
.product-detail__facts span, .product-detail__quantity > span { color: var(--text-muted); }
.product-detail__facts strong { font-weight: 500; }
.product-detail__description { padding: 20px 0 4px; }
.product-detail__description h2 { margin-bottom: 8px; font-size: 15px; }
.product-detail__description p { color: var(--text-2); font-size: 14px; line-height: 1.7; white-space: pre-wrap; }
.product-detail__reason { display: flex; gap: 13px; margin-top: 21px; padding: 16px; border: 1px solid #f1d4dc; border-radius: 12px; background: #fff8fa; }
.product-detail__reason-icon { display: grid; width: 34px; height: 34px; flex: 0 0 auto; place-items: center; border-radius: 10px; background: #ffe7ed; color: #d6174a; }
.product-detail__reason--omni { border-color: #b8e3d1; background: #edf8f3; }
.product-detail__reason--omni .product-detail__reason-icon { background: #d6f3e6; color: #008568; }
.product-detail__reason--omni a { color: #007958; }
.product-detail__reason-icon :deep([data-icon]) { width: 18px; height: 18px; }
.product-detail__reason h2 { font-size: 14px; font-weight: 800; }
.product-detail__reason p { margin-top: 4px; color: var(--text-2); font-size: 13px; }
.product-detail__reason a {
  display: inline-block;
  margin-top: 9px;
  color: #b5123f;
  font-size: 13px;
  font-weight: 700;
  text-decoration: underline;
  text-underline-offset: 3px;
}
.product-detail__quantity { display: flex; align-items: center; gap: 18px; margin-top: 22px; }
.product-detail__stepper { display: inline-flex; align-items: center; height: 40px; border: 1px solid var(--line); border-radius: 8px; }
.product-detail__stepper button { width: 40px; height: 40px; font-size: 20px; }
.product-detail__stepper button:disabled { color: var(--text-3); cursor: default; }
.product-detail__stepper output { min-width: 34px; text-align: center; font-variant-numeric: tabular-nums; }
.product-detail__quantity > strong { margin-left: auto; font-size: 17px; font-variant-numeric: tabular-nums; }
.product-detail__actions { display: grid; margin-top: 18px; }
.product-detail__actions button { min-height: 52px; border-radius: 10px; font-size: 15px; font-weight: 800; }
.product-detail__actions button:disabled, .product-detail__mobile-buy button:disabled { background: #d7d8dc; color: #fff; cursor: default; }
.product-detail__cart { border: 1px solid var(--text); background: #fff; }
.product-detail__cart--omni {
  border-color: #008566;
  background: #008566;
  color: #fff;
  transition: background .15s ease, border-color .15s ease;
}
.product-detail__cart--omni:hover:not(:disabled) {
  border-color: #006f55;
  background: #006f55;
}
.product-detail__checkout-note { margin-top: 10px; color: var(--text-muted); font-size: 12px; text-align: center; }
.product-detail__related { max-width: 1120px; margin: 82px auto 0; padding-top: 28px; border-top: 1px solid var(--line); }
.product-detail__section-head { display: flex; align-items: end; justify-content: space-between; margin-bottom: 20px; }
.product-detail__section-head h2 { margin-top: 5px; font-size: 22px; font-weight: 800; }
.product-detail__related-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 24px 16px; }
.product-detail__related-card { display: flex; min-width: 0; flex-direction: column; gap: 7px; }
.product-detail__related-image { position: relative; display: grid; aspect-ratio: 1; place-items: center; overflow: hidden; border-radius: 12px; background: var(--bg-soft); }
.product-detail__related-image :deep(.pimg) { width: 100%; height: 100%; object-fit: cover; }
.product-detail__related-name { overflow: hidden; font-size: 13px; text-overflow: ellipsis; white-space: nowrap; }
.product-detail__related-price { font-size: 14px; }
.product-detail__message { display: flex; min-height: 55vh; flex-direction: column; align-items: center; justify-content: center; gap: 12px; color: var(--text-2); text-align: center; }
.product-detail__message :deep([data-icon]) { width: 28px; height: 28px; color: var(--text-3); }
.product-detail__message h1 { color: var(--text); font-size: 23px; }
.product-detail__back { margin-top: 7px; padding: 11px 16px; border-radius: 8px; background: var(--text); color: #fff; font-size: 14px; font-weight: 700; }
.product-detail__mobile-buy { display: none; }

@media (max-width: 767px) {
  .product-detail { padding: 18px clamp(16px, 4vw, 24px) calc(100px + env(safe-area-inset-bottom)); }
  .product-detail__breadcrumb { gap: 7px; font-size: 12px; }
  .product-detail__related { max-width: 34rem; margin-inline: auto; }
  .product-detail__layout {
    grid-template-columns: minmax(0, 1fr);
    gap: 22px;
    max-width: 34rem;
    margin-top: 18px;
  }
  .product-detail__info { padding-top: 0; }
  .product-detail__info h1 { margin-top: 16px; font-size: 25px; }
  .product-detail__price { margin-top: 16px; font-size: 28px; }
  .product-detail__price :deep(del) { font-size: 16px; }
  .product-detail__actions { display: none; }
  .product-detail__checkout-note { margin-top: 14px; }
  .product-detail__related { margin-top: 48px; }
  .product-detail__related-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px 10px; }
  .product-detail__mobile-buy { position: fixed; z-index: 45; right: 0; bottom: 0; left: 0; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 20px calc(12px + env(safe-area-inset-bottom)); border-top: 1px solid var(--line); background: rgba(255,255,255,.97); }
  .product-detail__mobile-buy div { display: flex; flex-direction: column; gap: 2px; }
  .product-detail__mobile-buy span { color: var(--text-muted); font-size: 12px; }
  .product-detail__mobile-buy strong { font-size: 17px; font-variant-numeric: tabular-nums; }
  .product-detail__mobile-buy button { min-width: 142px; min-height: 46px; padding: 0 16px; border-radius: 9px; background: #d6174a; color: #fff; font-size: 14px; font-weight: 800; }
  .product-detail__mobile-buy button.is-omni { background: #008566; }
}
</style>
