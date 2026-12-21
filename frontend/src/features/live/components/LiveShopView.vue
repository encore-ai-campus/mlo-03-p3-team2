<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { formatPrice, formatTime, products, shows } from '../data/liveShop'
import LiveVideoPlayer from './LiveVideoPlayer.vue'
import ShopShell from './ShopShell.vue'
import '../styles/live-shop.css'

const route = useRoute()
const router = useRouter()
const currentShow = computed(() => shows.find((show) => show.id === route.params.id))
const liked = ref(false)
const shopOpen = ref(false)
const selectedProductId = ref(null)
const shopHeading = ref(null)
const shopOpener = ref(null)
const authDialog = ref(null)
const buyButton = ref(null)

const activeProducts = computed(() => (
  currentShow.value?.products.map((id) => ({ id, ...products[id] })) ?? []
))
const pinnedProduct = computed(() => activeProducts.value[0] ?? null)
const selectedProduct = computed(() => products[selectedProductId.value] ?? null)
const authQuery = computed(() => ({
  product: selectedProductId.value ?? pinnedProduct.value?.id,
  returnTo: currentShow.value ? `/live/${currentShow.value.id}` : '/shows',
}))

watch(() => route.params.id, async (id) => {
  shopOpen.value = false
  selectedProductId.value = null
  liked.value = false
  if (!shows.some((show) => show.id === id)) {
    await router.replace({ name: 'shows' })
  }
}, { immediate: true })

async function openShop(opener, productId = null) {
  shopOpener.value = opener
  selectedProductId.value = productId
  shopOpen.value = true
  await nextTick()
  shopHeading.value?.focus({ preventScroll: true })
}

watch(
  [() => route.params.id, () => route.query.product],
  ([, productId]) => {
    if (typeof productId === 'string' && currentShow.value?.products.includes(productId)) {
      openShop(null, productId)
    }
  },
  { immediate: true, flush: 'post' },
)

async function closeShop(restoreFocus = true) {
  const opener = shopOpener.value
  shopOpen.value = false
  selectedProductId.value = null
  shopOpener.value = null
  if (restoreFocus) {
    await nextTick()
    opener?.focus({ preventScroll: true })
  }
}

async function showProduct(productId) {
  selectedProductId.value = productId
  await nextTick()
  shopHeading.value?.focus({ preventScroll: true })
  const scroll = document.querySelector('.shop-sheet .sheet-scroll')
  if (scroll) scroll.scrollTop = 0
}

async function returnToProducts() {
  selectedProductId.value = null
  await nextTick()
  shopHeading.value?.focus({ preventScroll: true })
}

async function openPurchaseDialog() {
  if (!selectedProduct.value || authDialog.value?.open) return
  authDialog.value?.showModal()
  await nextTick()
  authDialog.value?.querySelector('h2')?.focus({ preventScroll: true })
}

function closePurchaseDialog() {
  if (authDialog.value?.open) authDialog.value.close()
  nextTick(() => buyButton.value?.focus({ preventScroll: true }))
}
</script>

<template>
  <ShopShell>
    <RouterLink class="button back-button" :to="{ name: 'shows' }">
      <svg class="od-icon" aria-hidden="true"><use href="#i-left" /></svg>
      방송 목록
    </RouterLink>

    <template v-if="currentShow">
      <div class="watch-heading">
        <div class="watch-title-group">
          <p class="entry-category">{{ currentShow.category }}</p>
          <h1>{{ currentShow.title }}</h1>
          <p class="watch-description">{{ currentShow.description }}</p>
        </div>
        <button
          class="button button--outline like-button"
          type="button"
          :aria-pressed="liked"
          @click="liked = !liked"
        >
          <svg class="od-icon" aria-hidden="true"><use href="#i-heart" /></svg>
          <span>좋아요</span>
          <span class="like-count">{{ (currentShow.likes ?? 0) + Number(liked) }}</span>
        </button>
      </div>

      <div class="watch-grid">
        <section class="player inverse" aria-label="방송 화면과 상품">
          <LiveVideoPlayer v-if="currentShow.id === 'market'" :poster="currentShow.photo" />
          <template v-else>
            <div class="player-stage">
              <img class="player-still" :src="currentShow.photo" :alt="currentShow.photoAlt" />
              <div class="player-meta">
                <span class="status" :class="{ 'status--live': currentShow.live, 'status--past': currentShow.id === 'kitchen' }">
                  {{ currentShow.status }}
                </span>
                <span v-if="currentShow.live" class="player-audience od-nowrap">
                  <svg class="od-icon" aria-hidden="true"><use href="#i-eye" /></svg>
                  예시 시청 {{ currentShow.viewers.toLocaleString('ko-KR') }}명
                </span>
              </div>
              <span class="player-placeholder" aria-hidden="true">
                <svg class="od-icon"><use href="#i-play" /></svg>
              </span>
              <p class="media-notice">화면 목업 · 영상 연결은 후속 작업 예정</p>
            </div>

            <div class="transport" aria-label="영상 재생 컨트롤 목업">
              <button class="icon-button" type="button" aria-label="영상 연결 예정" disabled>
                <svg class="od-icon" aria-hidden="true"><use href="#i-play" /></svg>
              </button>
              <span class="media-note">{{ currentShow.live ? '실시간 영상 연결 예정' : `다시보기 · ${formatTime(0)}부터` }}</span>
              <span v-if="!currentShow.live" class="replay-label">하이라이트는 화면 예시입니다</span>
            </div>
          </template>

          <div class="shop-dock" :inert="shopOpen">
            <button
              class="shop-trigger"
              type="button"
              :aria-expanded="shopOpen"
              aria-controls="shop-sheet"
              @click="openShop($event.currentTarget)"
            >
              <svg class="od-icon" aria-hidden="true"><use href="#i-bag" /></svg>
              <span class="od-nowrap">방송 상품</span>
              <span class="shop-count">{{ activeProducts.length }}</span>
              <svg class="od-icon" aria-hidden="true"><use href="#i-up" /></svg>
            </button>
            <button
              class="pin-product"
              type="button"
              :aria-expanded="shopOpen"
              aria-controls="shop-sheet"
              @click="openShop($event.currentTarget, pinnedProduct?.id)"
            >
              <span class="pin-tag">고정 상품</span>
              <span class="od-truncate">{{ pinnedProduct?.name }}</span>
              <svg class="od-icon" aria-hidden="true"><use href="#i-right" /></svg>
            </button>
            <div class="product-peek" aria-hidden="true">
              <p class="peek-title">방송 상품 미리보기</p>
              <div v-for="product in activeProducts" :key="product.id" class="peek-row">
                <span class="product-thumb"><img :src="product.photo" alt="" /></span>
                <span class="od-field"><strong>{{ product.name }}</strong><small>{{ formatPrice(product.price) }}</small></span>
              </div>
            </div>
          </div>

          <section
            id="shop-sheet"
            class="shop-sheet"
            :class="{ 'is-open': shopOpen }"
            :aria-hidden="!shopOpen"
            :inert="!shopOpen"
            aria-labelledby="sheet-heading"
          >
            <header class="sheet-header">
              <button v-if="selectedProduct" class="icon-button" type="button" aria-label="상품 목록으로" @click="returnToProducts">
                <svg class="od-icon" aria-hidden="true"><use href="#i-left" /></svg>
              </button>
              <h2 id="sheet-heading" ref="shopHeading" tabindex="-1">{{ selectedProduct ? '상품 상세' : '방송 상품' }}</h2>
              <button class="icon-button" type="button" aria-label="상품 패널 닫기" @click="closeShop()">
                <svg class="od-icon" aria-hidden="true"><use href="#i-close" /></svg>
              </button>
            </header>

            <div class="sheet-scroll">
              <ul v-if="!selectedProduct" class="product-list">
                <li v-for="(product, index) in activeProducts" :key="product.id">
                  <button type="button" @click="showProduct(product.id)">
                    <span class="product-thumb"><img :src="product.photo" alt="" /></span>
                    <span class="od-field">
                      <span v-if="index === 0" class="list-pin">방송 고정 상품</span>
                      <span class="product-mini-name">{{ product.name }}</span>
                      <span class="product-mini-price">{{ formatPrice(product.price) }}</span>
                    </span>
                    <svg class="od-icon" aria-hidden="true"><use href="#i-right" /></svg>
                  </button>
                </li>
              </ul>

              <div v-else class="sheet-detail">
                <figure class="detail-photo">
                  <img :src="selectedProduct.photo" :alt="selectedProduct.photoAlt" />
                  <figcaption>상품 이미지 예시</figcaption>
                </figure>
                <div class="detail-copy">
                  <h3>{{ selectedProduct.name }}</h3>
                  <p class="detail-description">{{ selectedProduct.description }}</p>
                  <dl class="detail-specs">
                    <div v-for="([label, value]) in Object.entries(selectedProduct.specs)" :key="label">
                      <dt>{{ label }}</dt><dd>{{ value }}</dd>
                    </div>
                  </dl>
                </div>
              </div>
            </div>

            <footer v-if="selectedProduct" class="sheet-footer">
              <p>{{ formatPrice(selectedProduct.price) }}</p>
              <button ref="buyButton" class="button button--coral" type="button" @click="openPurchaseDialog">구매 흐름 보기</button>
            </footer>
          </section>
        </section>

        <section class="chat-panel" aria-labelledby="chat-title">
          <header class="chat-header">
            <span class="chat-mark"><svg class="od-icon" aria-hidden="true"><use href="#i-chat" /></svg></span>
            <div class="od-field">
              <h2 id="chat-title">{{ currentShow.live ? '라이브 채팅' : '다시보기 채팅' }}</h2>
              <p>화면 시연용 예시 메시지</p>
            </div>
          </header>
          <div class="chat-scroll" tabindex="0" role="region" aria-label="예시 채팅 메시지">
            <ol class="chat-log">
              <li v-for="(entry, index) in currentShow.chat" :key="`${entry.name}-${index}`" class="chat-line">
                <div class="chat-who">
                  <strong>{{ entry.name }}</strong>
                  <span v-if="entry.type" class="chat-type" :class="{ 'chat-type--question': entry.type === '질문' }">{{ entry.type }}</span>
                  <time v-if="entry.at !== undefined">{{ formatTime(entry.at) }}</time>
                </div>
                <p>{{ entry.text }}</p>
              </li>
            </ol>
          </div>
          <div class="chat-compose">
            <label for="chat-input">채팅 입력 · 후속 작업 예정</label>
            <div class="chat-input-row">
              <input id="chat-input" type="text" placeholder="채팅 연결 후 사용할 수 있어요" disabled />
              <button class="button button--ink" type="button" disabled>보내기</button>
            </div>
            <p class="chat-readonly">채팅 전송과 실시간 연결은 아직 제공하지 않아요.</p>
          </div>
        </section>
      </div>

      <section v-if="!currentShow.live" class="highlights" aria-labelledby="highlights-title">
        <h2 id="highlights-title">하이라이트 구간 예시</h2>
        <ul class="highlight-list od-grid">
          <li v-for="highlight in currentShow.highlights" :key="highlight.at">
            <button class="highlight-button" type="button" disabled>
              <span class="highlight-time">{{ formatTime(highlight.at) }}</span>
              <span>{{ highlight.label }}</span>
            </button>
          </li>
        </ul>
      </section>

      <aside class="fridge" aria-labelledby="fridge-title">
        <div class="fridge-main">
          <span class="fridge-mark"><svg class="od-icon" aria-hidden="true"><use href="#i-fridge" /></svg></span>
          <div class="od-field">
            <h2 id="fridge-title">냉장고 재료로 요리하기</h2>
            <p>예시 보관 재료 · {{ currentShow.fridge.inventory }}</p>
          </div>
        </div>
        <details class="fridge-details">
          <summary>추천 이유 <svg class="od-icon" aria-hidden="true"><use href="#i-chevron" /></svg></summary>
          <p class="fridge-note">{{ currentShow.fridge.note }}</p>
        </details>
      </aside>
    </template>

    <dialog ref="authDialog" class="auth-dialog" aria-labelledby="auth-heading" @click.self="closePurchaseDialog">
      <div v-if="selectedProduct" class="auth-content">
        <div class="auth-top">
          <p class="auth-kicker">Enshora 계정</p>
          <button class="icon-button" type="button" aria-label="계정 안내 닫기" @click="closePurchaseDialog">
            <svg class="od-icon" aria-hidden="true"><use href="#i-close" /></svg>
          </button>
        </div>
        <h2 id="auth-heading" tabindex="-1">구매하려면 로그인해 주세요</h2>
        <p class="auth-note">선택한 상품을 확인하고 계정 화면으로 이동할 수 있어요.</p>
        <figure class="auth-product">
          <span class="product-thumb"><img :src="selectedProduct.photo" alt="" /></span>
          <figcaption class="od-field"><small>선택한 상품</small><strong>{{ selectedProduct.name }}</strong><span class="auth-price">{{ formatPrice(selectedProduct.price) }}</span></figcaption>
        </figure>
        <div class="auth-modes" role="group" aria-label="계정 메뉴">
          <RouterLink class="button button--outline auth-mode" :to="{ name: 'login', query: authQuery }">로그인</RouterLink>
          <RouterLink class="button button--outline auth-mode" :to="{ name: 'signup', query: authQuery }">회원가입</RouterLink>
        </div>
        <p class="auth-disclaimer">실제 구매는 연결되지 않은 화면 목업입니다.</p>
      </div>
    </dialog>
  </ShopShell>
</template>
