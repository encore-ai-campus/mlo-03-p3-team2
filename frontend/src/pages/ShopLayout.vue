<script setup>
import { computed, onMounted, onUnmounted, ref, useTemplateRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useSession } from '../features/auth/hooks/useSession'
import { useShop } from '../features/live/hooks/useShop'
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
          v-for="{ id, name } in MENU"
          :key="id"
          :to="menuTarget(id)"
          :class="{ 'is-active': activeId === id }"
          :aria-current="activeId === id ? 'location' : undefined"
        >
          {{ name }}
        </RouterLink>
        <RouterLink
          to="/omni"
          class="gnb-collab"
          :class="{ 'is-active': route.name === 'omni' }"
          :aria-current="route.name === 'omni' ? 'page' : undefined"
          aria-label="Enshora × OMNI 뷰티관"
        >
          <span class="gnb-collab__x" aria-hidden="true">×</span>
          <span>OMNI</span>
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
.gnb-collab {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 12px;
  border-radius: 999px;
  border: 1px solid #b8e3d1;
  background: #edf8f3;
  color: #008568;
  font-weight: 800;
  letter-spacing: 0.02em;
  line-height: 1.3;
  white-space: nowrap;
  transition: transform .15s ease, box-shadow .15s ease, background .15s ease, color .15s ease;
}
.gnb-collab__x {
  color: #00af83;
  font-weight: 900;
}
.gnb-collab:hover {
  transform: translateY(-1px);
  color: #075c46;
  border-color: #008568;
  box-shadow: 0 4px 12px rgba(0, 133, 104, 0.16);
}
.gnb-collab.is-active {
  border-color: #008568;
  background: #008568;
  color: #fff;
  box-shadow: 0 4px 14px rgba(0, 133, 104, 0.26);
}
.gnb-collab.is-active:hover {
  color: #fff;
}
.gnb-collab.is-active .gnb-collab__x {
  color: #b8f0d4;
}
.gnb-collab.is-active::after {
  background: #008568;
}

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
