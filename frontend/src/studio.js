import { createApp } from 'vue'
import { createRouter, createWebHashHistory, RouterView } from 'vue-router'
import BroadcastStudio from './features/live/components/BroadcastStudio.vue'
import StudioList from './features/live/components/StudioList.vue'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/studio', component: StudioList },
    {
      path: '/studio/:id',
      component: BroadcastStudio,
      props: ({ params }) => ({ broadcastId: params.id }),
    },
    { path: '/:pathMatch(.*)*', redirect: '/studio' },
  ],
})

createApp(RouterView).use(router).mount('#app')
