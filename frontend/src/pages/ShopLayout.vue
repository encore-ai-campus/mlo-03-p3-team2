<script setup>
import { computed, onMounted, onUnmounted, ref, useTemplateRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useSession } from '../features/auth/hooks/useSession'
import { useShop } from '../features/live/hooks/useShop'
import { hideLive, loadLiveBroadcasts } from '../features/live/data/broadcastCatalog'
import SearchBox from '../features/live/components/SearchBox.vue'
import AppFooter from '../shared/components/AppFooter.vue'
import AppIcon from '../shared/components/AppIcon.vue'
import AppLogo from '../shared/components/AppLogo.vue'
import { queryText } from '../shared/query'
import { useEventListener } from '../shared/hooks/useEventListener'

const MENU = [
  { id: '', name: '홈' },
  { id: 'live', name: '라이브' },
  { id: 'clip', name: '숏클립' },
  { id: 'replay', name: '다시보기' },
]
const menu = computed(() => MENU.filter(({ id }) => id !== 'live' || !hideLive.value))
const HOME_SECTIONS = ['live', 'clip', 'replay'] // 홈에 표시되는 순서

const route = useRoute()
const { user, logout } = useSession()
const { memberCart, openMemberCart, preloadMemberCart } = useShop()
const cartCount = computed(() => memberCart.value?.items.length ?? 0)
watch(() => user.value?.login_id, () => {
  if (queryText(route.query.cart) !== '1') preloadMemberCart()
}, { immediate: true })

function menuTarget(id) {
  if (!id) return '/'
  const category = route.name === 'home' ? route.query.category : undefined
  return { path: '/', hash: `#${id}`, query: { category } }
}
const main = useTemplateRef('main')
const header = useTemplateRef('header')
const activeId = ref(null)
const isScrolled = ref(false)
const isSearchExpanded = ref(false)

// 헤더 바로 아래에 보이는 홈 구역의 메뉴를 강조한다.
function syncScroll() {
  isScrolled.value = window.scrollY > 4
  if (route.name !== 'home') {
    activeId.value = null
    return
  }
  if (!isScrolled.value && !route.hash) {
    activeId.value = ''
    return
  }
  const line = header.value.offsetHeight + 8
  activeId.value = HOME_SECTIONS.findLast((id) => (
    document.getElementById(id)?.getBoundingClientRect().top <= line
  )) ?? ''
}

// 해시로 처음 진입한 경우에만 위쪽 목록의 높이 변화를 보정한다.
let initialSection = route.name === 'home' ? route.hash.slice(1) : ''
let observer

function releaseSection() {
  initialSection = ''
}

onMounted(() => {
  // 홈은 주기적으로 조회하므로, 다른 화면으로 바로 들어왔을 때만 메뉴에 쓸 방송 유무를 확인한다.
  if (route.name !== 'home') loadLiveBroadcasts()
  syncScroll()
  observer = new ResizeObserver(() => {
    const section = initialSection && document.getElementById(initialSection)
    if (section) {
      const offset = section.getBoundingClientRect().top - header.value.offsetHeight
      if (Math.abs(offset) > 1) window.scrollBy(0, offset)
    }
    syncScroll()
  })
  observer.observe(main.value)
})
onUnmounted(() => observer.disconnect())
watch(() => route.fullPath, () => {
  releaseSection()
  syncScroll()
}, { flush: 'post' })
for (const event of ['wheel', 'touchmove', 'pointerdown', 'keydown']) {
  useEventListener(() => window, event, releaseSection, { passive: true })
}
useEventListener(() => window, 'scroll', syncScroll, { passive: true })
</script>

<template>
  <header
    ref="header"
    class="header"
    :class="{ 'is-scrolled': isScrolled, 'is-search': isSearchExpanded }"
  >
    <div class="header__inner container">
      <AppLogo />
      <nav class="gnb" aria-label="주요 메뉴">
        <RouterLink
          v-for="{ id, name } in menu"
          :key="id"
          :to="menuTarget(id)"
          :class="{ 'is-active': activeId === id }"
          :aria-current="activeId === id ? 'location' : undefined"
        >
          {{ name }}
        </RouterLink>
      </nav>
      <SearchBox v-model:expanded="isSearchExpanded" />
      <div class="header__util">
        <button
          class="icon-btn icon-btn--search"
          type="button"
          aria-label="검색 열기"
          @click="isSearchExpanded = !isSearchExpanded"
        >
          <AppIcon name="search" boxed />
        </button>
        <template v-if="user">
          <button
            type="button"
            class="icon-btn"
            :aria-label="cartCount ? `장바구니, 상품 ${cartCount}개` : '장바구니'"
            @click="openMemberCart"
          >
            <AppIcon name="bag" boxed />
            <span v-if="cartCount" class="icon-btn__count" aria-hidden="true">{{ cartCount > 99 ? '99+' : cartCount }}</span>
          </button>
          <RouterLink class="btn-login" to="/orders">결제내역</RouterLink>
          <button class="btn-login shop-logout" type="button" :aria-label="`${user.login_id} 로그아웃`" @click="logout">
            <span class="shop-logout__name">{{ user.login_id }}</span>
            <span class="shop-logout__action">로그아웃</span>
          </button>
        </template>
        <template v-else>
          <RouterLink class="btn-login" to="/login">로그인</RouterLink>
          <RouterLink class="btn-login" to="/signup">회원가입</RouterLink>
        </template>
      </div>
    </div>
  </header>
  <main ref="main" class="app">
    <RouterView v-slot="{ Component }">
      <Transition name="shop" @leave="(_, done) => done()">
        <div :key="route.path" :class="{ 'shop-fade': route.hash || route.name === 'product-detail' }">
          <component :is="Component" />
        </div>
      </Transition>
    </RouterView>
  </main>
  <AppFooter />
</template>

<style scoped>

.shop-logout { display: inline-grid; place-items: center; white-space: nowrap; }
.shop-logout > span { grid-area: 1 / 1; transition: opacity .15s ease; }
.shop-logout__action { opacity: 0; }
.shop-logout:hover .shop-logout__name,
.shop-logout:focus-visible .shop-logout__name { opacity: 0; }
.shop-logout:hover .shop-logout__action,
.shop-logout:focus-visible .shop-logout__action { opacity: 1; }
@media (hover: none) {
  .shop-logout__name { opacity: 0; }
  .shop-logout__action { opacity: 1; }
}
@media (prefers-reduced-motion: reduce) { .shop-logout > span { transition: none; } }
</style>
