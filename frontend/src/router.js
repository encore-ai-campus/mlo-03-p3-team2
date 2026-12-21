import { createRouter, createWebHistory } from 'vue-router'
import LoginView from './pages/LoginView.vue'
import SignupView from './pages/SignupView.vue'
import LiveOnHome from './pages/LiveOnHome.vue'
import BroadcastCatalog from './features/live/components/BroadcastCatalog.vue'
import LiveShopView from './features/live/components/LiveShopView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'home', component: LiveOnHome },
    { path: '/shows', name: 'shows', component: BroadcastCatalog },
    { path: '/live/:id', name: 'live', component: LiveShopView },
    ...(import.meta.env.DEV ? [{
      path: '/dev-broadcast',
      component: () => import('./features/live/components/DevBroadcastView.vue'),
    }] : []),
    { path: '/login', name: 'login', component: LoginView },
    { path: '/signup', name: 'signup', component: SignupView },
    { path: '/:pathMatch(.*)*', redirect: '/shows' },
  ],
})

export default router
