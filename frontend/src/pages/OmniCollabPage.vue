<script setup>
import { computed, onScopeDispose, ref } from 'vue'
import BroadcastCard from '../features/live/components/BroadcastCard.vue'
import BroadcastSkeleton from '../features/live/components/BroadcastSkeleton.vue'
import ProductPrice from '../features/live/components/ProductPrice.vue'
import ProductThumb from '../features/live/components/ProductThumb.vue'
import { fetchBroadcastDetail } from '../features/live/api/liveBroadcasts'
import {
  broadcasts, categories, catalogState, loadCategories, loadReplays, normalizeLive,
} from '../features/live/data/broadcastCatalog'
import { useLiveBroadcasts } from '../features/live/hooks/useLiveBroadcasts'
import EmptyState from '../shared/components/EmptyState.vue'
import SectionHead from '../shared/components/SectionHead.vue'
import { formatNumber } from '../shared/format'
import { omniUrl } from '../shared/omni.js'

if (!categories.length) loadCategories()
if (!broadcasts.replay.length) loadReplays()
useLiveBroadcasts()

const liveDetail = ref(null)
const detailController = new AbortController()
fetchBroadcastDetail('omni-beauty-live', detailController.signal)
  .then((data) => {
    if (data && !detailController.signal.aborted) liveDetail.value = normalizeLive(data)
  })
  .catch(() => {})
onScopeDispose(() => detailController.abort())

const omniLives = computed(() => {
  const fromList = broadcasts.live.filter((item) =>
    item.category === 'omni-beauty' || item.routeId === 'omni-beauty-live'
  )
  if (fromList.length) return fromList
  return liveDetail.value ? [liveDetail.value] : []
})
const omniProducts = computed(() => liveDetail.value?.products ?? omniLives.value[0]?.products ?? [])
const liveDbId = computed(() => liveDetail.value?.dbId ?? omniLives.value[0]?.dbId ?? 9001)
const omniReplays = computed(() => broadcasts.replay
  .filter((item) => item.category === 'omni-beauty' || item.broadcastId === 9001
    || item.broadcastRouteKey === 'omni-beauty-live' || item.routeId.startsWith('omni-beauty-'))
  .map((item) => {
    const [cream, lip] = omniProducts.value
    const product = item.routeId.includes('lip') && lip ? lip : cream
    return { ...item, products: product ? [product] : [] }
  })
)
const streamCards = computed(() => [...omniLives.value, ...omniReplays.value])

function buy(product) {
  const url = omniUrl(product)
  if (url) window.location.assign(url)
}
</script>

<template>
  <div class="omni-shell">
    <div class="container omni">
      <header class="omni-hero">
        <div>
          <h1>Enshora × OMNI 뷰티관<i class="omni-dot" aria-hidden="true" /></h1>
          <p>엔쇼라 라이브와 다시보기에서 OMNI K-뷰티 실시간 재고 상품을 바로 만나보세요.</p>
        </div>
        <RouterLink to="/live/omni-beauty-live">LIVE 바로 시청하기</RouterLink>
      </header>

      <section class="streams">
        <SectionHead title="라이브 · 다시보기" description="방송을 눌러 실시간 라이브 또는 다시보기로 입장하세요">
          <span class="live-dot" />
        </SectionHead>
        <div v-if="streamCards.length" class="omni-streams">
          <BroadcastCard v-for="item in streamCards" :key="item.id" :item="item" />
        </div>
        <div v-else-if="catalogState.live.isLoading || catalogState.replay.isLoading" class="omni-streams">
          <BroadcastSkeleton type="replay" />
        </div>
        <EmptyState
          v-else
          icon="📺"
          title="등록된 콜라보 방송이 없어요"
          description="새 방송이 시작되면 여기에서 볼 수 있어요."
        />
      </section>

      <section v-if="omniProducts.length" class="products">
        <SectionHead
          title="OMNI 실시간 재고 상품"
          description="Enshora에서 실시간 재고를 확인하고 OMNI에서 바로 결제하세요"
        />
        <div class="product-grid">
          <article v-for="product in omniProducts" :key="product.id" class="omni-product">
            <RouterLink :to="{ path: `/products/${product.id}`, query: { broadcast_id: liveDbId } }">
              <div class="product-image">
                <ProductThumb :product="product" :size="480" />
                <span class="stock" :class="{ sold: product.stock <= 0 }">
                  {{ product.stock <= 0 ? '품절' : `${formatNumber(product.stock)}개 남음` }}
                </span>
              </div>
              <h3>{{ product.name }}</h3>
            </RouterLink>
            <div class="price"><ProductPrice :product="product" /></div>
            <button type="button" :disabled="product.stock <= 0" @click="buy(product)">
              {{ product.stock <= 0 ? '품절' : 'OMNI에서 구매하기' }}
            </button>
          </article>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.omni-shell {
  --brand: #008568;
  --brand-strong: #007958;
  --brand-2: #00af83;
  --live: #008568;
  min-height: calc(100vh - var(--header-h, 64px));
  background: linear-gradient(180deg, #edf8f3 0%, #f6fcf9 230px, #ffffff 420px);
}
.omni { padding-top: 14px; padding-bottom: 56px; }
.omni-hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 24px;
  background: linear-gradient(135deg, #075c46 0%, #008568 100%);
  border: 1px solid #064e3d;
  border-radius: 18px;
  color: #ffffff;
  box-shadow: 0 10px 26px rgba(6, 78, 61, 0.16);
}
.omni-hero h1 {
  display: inline-flex;
  align-items: baseline;
  gap: 5px;
  margin: 0 0 6px;
  font-size: clamp(22px, 2.5vw, 28px);
  font-weight: 900;
  line-height: 1.2;
  letter-spacing: -.04em;
  color: #ffffff;
}
.omni-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #00df9a;
}
.omni-hero p { margin: 0; font-size: 13.5px; color: #dcf2e7; word-break: keep-all; }
.omni-hero a {
  padding: 11px 18px;
  border-radius: 11px;
  background: #b8f0d4;
  border: 1px solid #96e4be;
  color: #075c46;
  font-size: 14px;
  font-weight: 800;
  white-space: nowrap;
  transition: background .15s ease, transform .15s ease;
}
.omni-hero a:hover { background: #d6f7e6; transform: translateY(-1px); }

.streams { padding-top: 20px; }
.streams :deep(.sec-head__title),
.products :deep(.sec-head__title) { color: #112b25; }
.streams :deep(.sec-head__desc),
.products :deep(.sec-head__desc) { color: #45665b; }
.live-dot {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #00af83;
  box-shadow: 0 0 0 4px rgba(0, 175, 131, 0.22);
}
.omni-streams {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}
.omni-streams :deep(.card) {
  width: auto;
  padding: 10px;
  border: 1.5px solid #d7eee3;
  border-radius: 18px;
  background: #ffffff;
  transition: border-color .18s ease, box-shadow .18s ease, transform .18s ease;
}
.omni-streams :deep(.card:hover) {
  border-color: #008568;
  box-shadow: 0 10px 24px rgba(0, 133, 104, 0.14);
  transform: translateY(-2px);
}
.omni-streams :deep(.card__thumb) { aspect-ratio: 10 / 11; border-radius: 12px; }
.omni-streams :deep(.badge-live) { background: #008568; }
.omni-streams :deep(.card__body) { padding-top: 10px; }
.omni-streams :deep(.card__title) { color: #112b25; }
.omni-streams :deep(.pmini) {
  margin-top: 8px;
  padding: 7px 9px;
  border-radius: 10px;
  background: #edf8f3;
}
.omni-streams :deep(.pmini__name) { color: #14241f; }
.omni-streams :deep(.price b) { color: #095944; }

.products {
  margin-top: 30px;
  padding: 24px;
  border-radius: 20px;
  border: 1px solid #d7eee3;
  border-top: 3px solid #008568;
  background: #f4fbf8;
}
.product-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; }
.omni-product {
  display: flex;
  flex-direction: column;
  padding: 12px;
  border: 1px solid #d7eee3;
  border-radius: 16px;
  background: #ffffff;
  transition: border-color .15s ease, box-shadow .15s ease;
}
.omni-product:hover {
  border-color: #008568;
  box-shadow: 0 8px 20px rgba(0, 133, 104, 0.1);
}
.product-image { position: relative; overflow: hidden; aspect-ratio: 1; border-radius: 10px; background: #f8fbfa; }
.product-image :deep(img) { width: 100%; height: 100%; object-fit: cover; }
.stock {
  position: absolute;
  top: 10px;
  left: 10px;
  padding: 4px 10px;
  border-radius: 999px;
  background: #edf8f3;
  border: 1px solid #b8e3d1;
  color: #007958;
  font-size: 12px;
  font-weight: 700;
}
.stock.sold { background: #f1f3f5; border-color: #dee2e6; color: #696969; }
.omni-product h3 { margin: 12px 0 6px; font-size: 15.5px; color: #14241f; word-break: keep-all; }
.price { margin: auto 0 12px; }
.omni-product button {
  width: 100%;
  padding: 12px 16px;
  border-radius: 10px;
  background: #008568;
  color: #ffffff;
  font-size: 14px;
  font-weight: 700;
  white-space: nowrap;
  transition: background .15s ease;
}
.omni-product button:hover:not(:disabled) { background: #006f55; }
.omni-product button:disabled { background: #9aa5a0; cursor: not-allowed; }

@media (max-width: 960px) {
  .omni-streams { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 767px) {
  .omni-hero { flex-direction: column; align-items: flex-start; padding: 16px; }
  .products { padding: 16px; }
  .product-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  .omni-product { padding: 8px; }
  .omni-product h3 { font-size: 14px; }
  .omni-product button { padding-inline: 4px; }
}
@media (max-width: 640px) {
  .omni-streams { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px 10px; }
}
</style>
