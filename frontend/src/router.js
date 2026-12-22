import { createRouter, createWebHistory } from 'vue-router'
import HomePage from './pages/HomePage.vue'
import ShopLayout from './pages/ShopLayout.vue'
import { legacySearchQuery } from './shared/query'

const DEFAULT_TITLE = 'Enshora | 라이브로 만나는 쇼핑'

// 주소의 해시가 가리키는 구역을 고정된 헤더 바로 아래로 스크롤한다.
function scrollBehavior(to, from, savedPosition) {
  if (savedPosition) return savedPosition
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
  routes: [
    {
      path: '/',
      component: ShopLayout,
      children: [
        { path: '', name: 'home', component: HomePage },
        { path: 'search', name: 'search', component: () => import('./pages/SearchPage.vue') },
      ],
    },
    { path: '/live/:id', component: () => import('./pages/LivePage.vue'), props: true },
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
    {
      path: '/studio',
      component: () => import('./features/live/components/StudioList.vue'),
      meta: { title: '스튜디오 | Enshora' },
    },
    {
      path: '/studio/:id',
      component: () => import('./features/live/components/BroadcastStudio.vue'),
      props: ({ params }) => ({ broadcastId: params.id }),
      meta: { title: '스튜디오 | Enshora' },
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

// 예전 검색 주소(/#/search?q=)로 저장한 링크를 지원한다.
router.beforeEach((to) => {
  const q = legacySearchQuery(to.fullPath)
  if (q !== null) return { name: 'search', query: { q } }
})
router.beforeResolve((to) => { document.title = to.meta.title ?? DEFAULT_TITLE })

export default router
