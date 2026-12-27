<script setup>
import { computed, onScopeDispose, ref, watch } from 'vue'
import AppIcon from '../shared/components/AppIcon.vue'
import { formatNumber } from '../shared/format'
import { useToast } from '../shared/hooks/useToast'
import { getProduct } from '../features/live/api/catalog'
import { relatedDemoProducts, findDemoProduct } from '../features/live/data/productDetail'
import { useRoute, useRouter } from 'vue-router'
import { useSession } from '../features/auth/hooks/useSession'
import { useShop } from '../features/live/hooks/useShop'
import ProductThumb from '../features/live/components/ProductThumb.vue'

const props = defineProps({ id: { type: String, required: true } })
const route = useRoute()
const router = useRouter()
const { user } = useSession()
const { addProductToCart, addToCart, openMemberCart, isCartMutating } = useShop()
const { showToast } = useToast()
const detail = ref(null)
const status = ref('loading')
const quantity = ref(1)
let controller

const demo = computed(() => findDemoProduct(props.id))
const product = computed(() => demo.value?.product ?? detail.value)
const productImage = computed(() => ({ img: product.value?.img ?? detail.value?.image_url }))
const isSoldOut = computed(() => demo.value && Number(product.value?.stock) <= 0)
const price = computed(() => product.value?.price ?? 0)
const related = computed(() => {
  if (demo.value) return relatedDemoProducts(props.id)
  return (detail.value?.related_products ?? []).map((item) => ({
    id: item.id,
    product: { ...item, img: item.image_url },
  }))
})
const channelName = computed(() => demo.value?.channel.name ?? detail.value?.broadcast_title ?? '')
const productDescription = computed(() => product.value?.description?.trim())

watch(() => props.id, async (id) => {
  controller?.abort()
  quantity.value = 1
  detail.value = null
  const localProduct = findDemoProduct(id)
  if (localProduct) {
    status.value = 'ready'
    document.title = `${localProduct.product.name} | Enshora 상품`
    return
  }

  if (!/^\d+$/.test(id)) {
    status.value = 'missing'
    return
  }

  controller = new AbortController()
  status.value = 'loading'
  try {
    detail.value = await getProduct(id, controller.signal)
    status.value = 'ready'
    document.title = `${detail.value.name} | Enshora 상품`
  } catch {
    if (!controller.signal.aborted) status.value = 'error'
  }
}, { immediate: true })

onScopeDispose(() => controller?.abort())

function adjustQuantity(delta) {
  quantity.value = Math.max(1, Math.min(99, quantity.value + delta))
}

async function putInCart() {
  if (!product.value || isSoldOut.value) return
  if (demo.value) {
    addToCart(demo.value.broadcast.id, demo.value.index, quantity.value)
    return
  }
  const returnTo = route.fullPath
  const result = await addProductToCart(detail.value.id, quantity.value)
  if (result === 'login' && route.fullPath === returnTo) {
    await router.push({ path: '/login', query: { returnTo } })
  }
}

function buyNow() {
  if (demo.value) addToCart(demo.value.broadcast.id, demo.value.index, quantity.value)
  showToast('데모 화면에서는 실제 결제를 진행하지 않아요.')
}
</script>

<template>
  <section class="product-detail container" aria-live="polite">
    <nav class="product-detail__breadcrumb" aria-label="현재 위치">
      <RouterLink to="/">홈</RouterLink><span aria-hidden="true">/</span>
      <RouterLink to="/search">상품 검색</RouterLink><span aria-hidden="true">/</span>
      <span>{{ product?.name ?? '상품 상세' }}</span>
    </nav>

    <div v-if="status === 'loading'" class="product-detail__message" role="status">
      상품 정보를 불러오는 중이에요.
    </div>
    <div v-else-if="status === 'error' || status === 'missing'" class="product-detail__message">
      <AppIcon name="search" boxed />
      <h1>{{ status === 'missing' ? '상품을 찾을 수 없어요' : '상품 정보를 불러오지 못했어요' }}</h1>
      <p>{{ status === 'missing' ? '주소가 올바른지 확인해 주세요.' : '잠시 후 다시 시도해 주세요.' }}</p>
      <RouterLink class="product-detail__back" to="/search">상품 검색으로 돌아가기</RouterLink>
    </div>

    <template v-else-if="product">
      <p v-if="demo" class="product-detail__demo-note">
        화면 예시 상품이에요. 가격과 재고는 실제 판매 정보가 아닙니다.
      </p>

      <div class="product-detail__layout">
        <div class="product-detail__visual">
          <ProductThumb
            :key="id"
            :product="productImage"
            :size="900"
            :alt="`${product.name} ${demo ? '예시 사진' : '상품 사진'}`"
            loading="eager"
          >
            <span class="product-fallback" aria-hidden="true">Enshora</span>
          </ProductThumb>
          <span v-if="demo && productImage.img" class="product-detail__image-caption">
            예시 이미지
          </span>
        </div>

        <div class="product-detail__info">
          <div class="product-detail__seller">
            <span class="product-detail__seller-mark">{{ demo?.channel.avatar ?? 'E' }}</span>
            <span>{{ channelName || 'Enshora 상품' }}</span>
            <span v-if="demo" class="product-detail__demo-badge">DEMO</span>
          </div>
          <h1>{{ product.name }}</h1>

          <div class="product-detail__price">
            <strong>{{ formatNumber(price) }}<small>원</small></strong>
          </div>

          <div class="product-detail__facts">
            <div>
              <span>배송</span>
              <strong>배송 정보는 주문 전 확인해 주세요</strong>
            </div>
            <div>
              <span>재고</span>
              <strong v-if="product.stock !== undefined">
                {{ isSoldOut ? '품절' : `${formatNumber(product.stock)}개 남음` }}
              </strong>
              <strong v-else>재고 정보를 제공하지 않아요</strong>
            </div>
          </div>

          <div v-if="productDescription" class="product-detail__description">
            <h2>상품 설명</h2>
            <p>{{ productDescription }}</p>
          </div>

          <section class="product-detail__reason" aria-labelledby="product-reason-title">
            <span class="product-detail__reason-icon"><AppIcon name="sparkle" /></span>
            <div>
              <h2 id="product-reason-title">방송에서 소개한 상품</h2>
              <p>{{ channelName }} 방송과 연결된 상품이에요.</p>
              <RouterLink v-if="demo" :to="`/live/${demo.broadcast.routeId}`">
                방송 정보 보기
              </RouterLink>
            </div>
          </section>

          <div class="product-detail__quantity">
            <span>수량</span>
            <div class="product-detail__stepper" aria-label="상품 수량">
              <button type="button" aria-label="수량 줄이기" :disabled="quantity <= 1" @click="adjustQuantity(-1)">
                −
              </button>
              <output aria-live="polite">{{ quantity }}</output>
              <button type="button" aria-label="수량 늘리기" @click="adjustQuantity(1)">+</button>
            </div>
            <strong>{{ formatNumber(price * quantity) }}원</strong>
          </div>

          <div class="product-detail__actions">
            <button
              class="product-detail__cart"
              type="button"
              :disabled="isSoldOut || (!demo && isCartMutating)"
              @click="putInCart"
            >장바구니 담기</button>
            <button
              class="product-detail__buy"
              type="button"
              :disabled="isSoldOut"
              @click="buyNow"
            >{{ isSoldOut ? '품절' : '바로 구매' }}</button>
          </div>
          <button v-if="!demo && user" type="button" @click="openMemberCart">
            회원 장바구니 보기
          </button>
          <p class="product-detail__checkout-note">결제는 데모 단계이며 실제 주문은 접수되지 않습니다.</p>
        </div>
      </div>

      <section v-if="related.length" class="product-detail__related" aria-labelledby="related-title">
        <div class="product-detail__section-head">
          <h2 id="related-title">같은 방송의 다른 상품</h2>
          <RouterLink v-if="demo" :to="`/live/${demo.broadcast.routeId}`">방송 보기</RouterLink>
        </div>
        <div class="product-detail__related-grid">
          <RouterLink
            v-for="item in related"
            :key="item.id"
            class="product-detail__related-card"
            :to="`/products/${item.id}`"
          >
            <span class="product-detail__related-image">
              <ProductThumb :product="item.product" :size="280">
                <span class="product-fallback" aria-hidden="true">Enshora</span>
              </ProductThumb>
            </span>
            <span class="product-detail__related-name">{{ item.product.name }}</span>
            <strong>{{ formatNumber(item.product.price) }}원</strong>
          </RouterLink>
        </div>
      </section>
    </template>

    <div v-if="status === 'ready' && product" class="product-detail__mobile-buy">
      <div><span>총 상품 금액</span><strong>{{ formatNumber(price * quantity) }}원</strong></div>
      <button
        type="button"
        :disabled="isSoldOut || (!demo && isCartMutating)"
        @click="putInCart"
      >
        {{ isSoldOut ? '품절' : '장바구니 담기' }}
      </button>
    </div>
  </section>
</template>

<style scoped>
.product-detail { padding-top: 22px; padding-bottom: 96px; }
.product-detail__breadcrumb { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; color: var(--text-3); font-size: 13px; }
.product-detail__breadcrumb a:hover { color: var(--text); }
.product-detail__breadcrumb span:last-child { color: var(--text-2); }
.product-detail__demo-note { margin-top: 24px; padding: 12px 16px; border: 1px solid #d8e5ff; border-radius: 10px; background: #f2f6ff; color: #315ca4; font-size: 13px; }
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
.product-detail__image-caption {
  position: absolute;
  right: clamp(8px, 2vw, 16px);
  bottom: clamp(8px, 2vw, 16px);
  padding: 5px 8px;
  border-radius: 6px;
  background: rgba(17, 18, 20, .72);
  color: #fff;
  font-size: 12px;
}
.product-detail__visual .product-fallback { font-size: clamp(28px, 4vw, 40px); }
.product-detail__info { min-width: 0; padding: 8px 0; overflow-wrap: anywhere; }
.product-detail__seller { display: flex; align-items: center; gap: 9px; color: var(--text-2); font-size: 14px; font-weight: 700; }
.product-detail__seller-mark { display: grid; width: 34px; height: 34px; place-items: center; border: 1px solid var(--line); border-radius: 50%; background: var(--bg-soft); font-size: 20px; }
.product-detail__demo-badge { margin-left: auto; padding: 5px 7px; border-radius: 5px; background: #ebecef; color: var(--text-2); font-size: 10px; font-weight: 800; letter-spacing: .05em; }
.product-detail__info h1 { margin-top: 22px; font-size: clamp(25px, 3vw, 34px); font-weight: 800; line-height: 1.35; letter-spacing: -.04em; }
.product-detail__price { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px 10px; margin-top: 22px; }
.product-detail__price strong { font-size: 34px; font-weight: 800; letter-spacing: -.04em; }
.product-detail__price strong small { margin-left: 3px; font-size: 19px; }
.product-detail__facts { margin-top: 26px; padding: 19px 0; border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); }
.product-detail__facts div { display: grid; grid-template-columns: 62px 1fr; gap: 10px; padding: 6px 0; font-size: 14px; }
.product-detail__facts span, .product-detail__quantity > span { color: var(--text-3); }
.product-detail__facts strong { font-weight: 500; }
.product-detail__description { padding: 20px 0 4px; }
.product-detail__description h2 { margin-bottom: 8px; font-size: 15px; }
.product-detail__description p { color: var(--text-2); font-size: 14px; line-height: 1.7; white-space: pre-wrap; }
.product-detail__reason { display: flex; gap: 13px; margin-top: 21px; padding: 16px; border: 1px solid #f1d4dc; border-radius: 12px; background: #fff8fa; }
.product-detail__reason-icon { display: grid; width: 34px; height: 34px; flex: 0 0 auto; place-items: center; border-radius: 10px; background: #ffe7ed; color: #d6174a; }
.product-detail__reason-icon :deep([data-icon]) { width: 18px; height: 18px; }
.product-detail__reason h2 { font-size: 14px; font-weight: 800; }
.product-detail__reason p { margin-top: 4px; color: var(--text-2); font-size: 13px; }
.product-detail__reason a,
.product-detail__section-head > a {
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
.product-detail__actions { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 18px; }
.product-detail__actions button { min-height: 52px; border-radius: 10px; font-size: 15px; font-weight: 800; }
.product-detail__actions button:disabled, .product-detail__mobile-buy button:disabled { background: #d7d8dc; color: #fff; cursor: default; }
.product-detail__cart { border: 1px solid var(--text); background: #fff; }
.product-detail__buy { background: #d6174a; color: #fff; }
.product-detail__checkout-note { margin-top: 10px; color: var(--text-3); font-size: 12px; text-align: center; }
.product-detail__related { max-width: 1120px; margin: 82px auto 0; padding-top: 28px; border-top: 1px solid var(--line); }
.product-detail__section-head { display: flex; align-items: end; justify-content: space-between; margin-bottom: 20px; }
.product-detail__section-head h2 { margin-top: 5px; font-size: 22px; font-weight: 800; }
.product-detail__section-head > a { margin: 0; color: var(--text-2); }
.product-detail__related-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 18px; }
.product-detail__related-card { display: flex; min-width: 0; flex-direction: column; gap: 7px; }
.product-detail__related-image { position: relative; display: grid; aspect-ratio: 1; place-items: center; overflow: hidden; border-radius: 12px; background: var(--bg-soft); }
.product-detail__related-image :deep(.pimg) { width: 100%; height: 100%; object-fit: cover; }
.product-detail__related-name { overflow: hidden; font-size: 13px; text-overflow: ellipsis; white-space: nowrap; }
.product-detail__related-card > strong { font-size: 14px; }
.product-detail__message { display: flex; min-height: 55vh; flex-direction: column; align-items: center; justify-content: center; gap: 12px; color: var(--text-2); text-align: center; }
.product-detail__message :deep([data-icon]) { width: 28px; height: 28px; color: var(--text-3); }
.product-detail__message h1 { color: var(--text); font-size: 23px; }
.product-detail__back { margin-top: 7px; padding: 11px 16px; border-radius: 8px; background: var(--text); color: #fff; font-size: 14px; font-weight: 700; }
.product-detail__mobile-buy { display: none; }

@media (max-width: 767px) {
  .product-detail { padding: 18px clamp(16px, 4vw, 24px) calc(100px + env(safe-area-inset-bottom)); }
  .product-detail__breadcrumb { gap: 7px; font-size: 12px; }
  .product-detail__demo-note { margin-top: 18px; }
  .product-detail__demo-note, .product-detail__related { max-width: 34rem; margin-inline: auto; }
  .product-detail__layout {
    grid-template-columns: minmax(0, 1fr);
    gap: 22px;
    max-width: 34rem;
    margin-top: 18px;
  }
  .product-detail__info { padding-top: 0; }
  .product-detail__info h1 { margin-top: 16px; font-size: 25px; }
  .product-detail__price { margin-top: 16px; }
  .product-detail__price strong { font-size: 30px; }
  .product-detail__actions { display: none; }
  .product-detail__checkout-note { margin-top: 14px; }
  .product-detail__related { margin-top: 48px; }
  .product-detail__related-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 15px; }
  .product-detail__mobile-buy { position: fixed; z-index: 45; right: 0; bottom: 0; left: 0; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 20px calc(12px + env(safe-area-inset-bottom)); border-top: 1px solid var(--line); background: rgba(255,255,255,.97); }
  .product-detail__mobile-buy div { display: flex; flex-direction: column; gap: 2px; }
  .product-detail__mobile-buy span { color: var(--text-3); font-size: 11px; }
  .product-detail__mobile-buy strong { font-size: 17px; font-variant-numeric: tabular-nums; }
  .product-detail__mobile-buy button { min-width: 142px; min-height: 46px; padding: 0 16px; border-radius: 9px; background: #d6174a; color: #fff; font-size: 14px; font-weight: 800; }
}
</style>
