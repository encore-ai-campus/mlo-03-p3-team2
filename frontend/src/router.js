import { createRouter, createWebHistory, START_LOCATION } from 'vue-router'
import HomePage from './pages/HomePage.vue'
import ShopLayout from './pages/ShopLayout.vue'
import { useSession } from './features/auth/hooks/useSession'
import { BROADCAST_PATHS } from './features/live/data/broadcastPath'
import { legacySearchQuery } from './shared/query'
import { consumeKeepScroll, keepsScrollRestoration } from './shared/routeState'
import { isAdminSite } from './shared/site'
import { restorePosition } from './shared/scrollPosition'

let scrollController = new AbortController()

const DEFAULT_TITLE = isAdminSite ? 'Enshora 관리자' : 'Enshora | 라이브로 만나는 쇼핑'

// 주소의 해시가 가리키는 구역을 고정된 헤더 바로 아래로 스크롤한다.
function scrollBehavior(to, from, savedPosition) {
  if (consumeKeepScroll(to)) return false
  if (savedPosition) return restorePosition(savedPosition, scrollController.signal)
  const isSmooth = to.path === from.path
    && from.matched.length > 0
    && !window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const behavior = isSmooth ? 'smooth' : 'auto'
  const el = document.getElementById(to.hash.slice(1))
  if (!el) return { top: 0, behavior }
  return { el, top: document.querySelector('.header')?.offsetHeight ?? 0, behavior }
}

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior,
  routes: isAdminSite ? [
    { path: '/', component: () => import('./pages/AdminHomePage.vue'), meta: { requiresAdmin: true } },
    { path: '/broadcasts/:routeKey', component: () => import('./pages/AdminBroadcastPage.vue'), props: true, meta: { requiresAdmin: true } },
    { path: '/shorts', component: () => import('./pages/AdminVideosPage.vue'), meta: { requiresAdmin: true, title: '숏클립 관리 | Enshora' } },
    { path: '/replays', component: () => import('./pages/AdminVideosPage.vue'), meta: { requiresAdmin: true, title: '다시보기 관리 | Enshora' } },
    { path: '/products', component: () => import('./pages/AdminProductsPage.vue'), meta: { requiresAdmin: true } },
    { path: '/pipeline', component: () => import('./pages/AdminAnalyticsPage.vue'), props: { mode: 'pipeline' }, meta: { requiresAdmin: true, title: '데이터 처리 | Enshora' } },
    { path: '/analytics', component: () => import('./pages/AdminAnalyticsPage.vue'), props: { mode: 'analytics' }, meta: { requiresAdmin: true, title: '대시보드 | Enshora' } },
    { path: '/ml', component: () => import('./pages/AdminAnalyticsPage.vue'), props: { mode: 'ml' }, meta: { requiresAdmin: true, title: 'ML | Enshora' } },
    { path: '/security', name: 'admin-security', component: () => import('./pages/AdminSecurityPage.vue'), meta: { requiresAdmin: true, title: '보안 관제 | Enshora' } },
    {
      path: '/login',
      name: 'admin-login',
      component: () => import('./pages/LoginPage.vue'),
      meta: { title: '관리자 로그인 | Enshora' },
    },
    {
      path: '/signup',
      component: () => import('./pages/SignupPage.vue'),
      meta: { title: '관리자 회원가입 | Enshora' },
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ] : [
    {
      path: '/',
      component: ShopLayout,
      children: [
        { path: '', name: 'home', component: HomePage },
        {
          path: 'omni',
          name: 'omni',
          component: () => import('./pages/OmniCollabPage.vue'),
          meta: { title: 'Enshora × OMNI 뷰티관 | Enshora' },
        },
        { path: 'search', name: 'search', component: () => import('./pages/SearchPage.vue') },
        {
          path: 'orders',
          component: () => import('./pages/OrdersPage.vue'),
          meta: { title: '결제내역 | Enshora' },
        },
        {
          path: 'products/:id',
          name: 'product-detail',
          component: () => import('./pages/ProductDetailPage.vue'),
          props: true,
        },
      ],
    },
    ...Object.values(BROADCAST_PATHS).map((path) => (
      { path: `${path}/:id`, component: () => import('./pages/LivePage.vue'), props: true }
    )),
    {
      path: '/login',
      component: () => import('./pages/LoginPage.vue'),
      meta: { title: '로그인 | Enshora' },
    },
    {
      path: '/signup',
      component: () => import('./pages/SignupPage.vue'),
      meta: { title: '회원가입 | Enshora' },
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.beforeEach(async (to, from) => {
  if (!keepsScrollRestoration(to)) {
    scrollController.abort()
    scrollController = new AbortController()
  }
  if (isAdminSite) {
    if (!to.meta.requiresAdmin || (from !== START_LOCATION && to.path === from.path)) return
    const { user, syncSession } = useSession()
    try {
      await syncSession()
    } catch {
      return { name: 'admin-login', query: { unavailable: '1' } }
    }
    if (user.value?.role !== 'admin') return { name: 'admin-login' }
    return
  }

  // 예전 검색 주소(/#/search?q=)로 저장한 링크를 지원한다.
  const q = legacySearchQuery(to.fullPath)
  if (q !== null) return { name: 'search', query: { q } }
})
router.beforeResolve((to, from) => {
  if (from === START_LOCATION || to.path !== from.path) document.title = to.meta.title ?? DEFAULT_TITLE
})

export default router
