import { createRouter, createWebHistory } from 'vue-router'
import HomePage from './pages/HomePage.vue'
import ShopLayout from './pages/ShopLayout.vue'

const DEFAULT_TITLE = 'Enshora | 라이브로 만나는 쇼핑'

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: (to, from, savedPosition) => savedPosition ?? { top: 0 },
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
  const legacySearch = to.path === '/' && to.hash.match(/^#\/?search(?:\?(.*))?$/)
  if (legacySearch) {
    return { name: 'search', query: { q: new URLSearchParams(legacySearch[1]).get('q') ?? '' } }
  }
})
router.beforeResolve((to) => { document.title = to.meta.title ?? DEFAULT_TITLE })

export default router
