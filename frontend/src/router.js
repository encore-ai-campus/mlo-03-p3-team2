import { createRouter, createWebHistory } from 'vue-router'
import LoginView from './pages/LoginView.vue'
import SignupView from './pages/SignupView.vue'
import BroadcastCatalog from './features/live/components/BroadcastCatalog.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', redirect: '/shows' },
    { path: '/shows', name: 'shows', component: BroadcastCatalog },
    { path: '/login', name: 'login', component: LoginView },
    { path: '/signup', name: 'signup', component: SignupView },
    { path: '/:pathMatch(.*)*', redirect: '/shows' },
  ],
})

export default router
