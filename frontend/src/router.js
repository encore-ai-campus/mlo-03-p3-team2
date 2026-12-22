import { createRouter, createWebHistory } from 'vue-router'
import LoginView from './pages/LoginView.vue'
import SignupView from './pages/SignupView.vue'
import LiveOnPage from './pages/LiveOnPage.vue'
import LiveBroadcastPage from './pages/LiveBroadcastPage.vue'
import BroadcastCatalog from './features/live/components/BroadcastCatalog.vue'
import { broadcasts } from './features/live/data/broadcasts'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'home', component: LiveOnPage },
    { path: '/shows', name: 'shows', component: BroadcastCatalog },
    {
      path: '/live/:id([1-9]\\d*)',
      name: 'live',
      component: LiveBroadcastPage,
      props: true,
    },
    {
      path: '/live/:key',
      redirect: ({ params, query, hash }) => {
        const broadcast = broadcasts.find((entry) => entry.id === params.key)
        return broadcast
          ? { name: 'live', params: { id: broadcast.routeId }, query, hash }
          : { name: 'home' }
      },
    },
    {
      path: '/studio',
      component: () => import('./pages/StudioListPage.vue'),
    },
    {
      path: '/studio/:id',
      component: () => import('./features/live/components/DevBroadcastView.vue'),
      props: ({ params }) => ({ broadcastId: params.id }),
    },
    ...(import.meta.env.DEV ? [{
      path: '/dev-broadcast',
      component: () => import('./features/live/components/DevBroadcastView.vue'),
    }] : []),
    { path: '/login', name: 'login', component: LoginView },
    { path: '/signup', name: 'signup', component: SignupView },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

export default router
