<script setup>
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { createProgress } from './shared/navigationProgress'
import { useSession } from './features/auth/hooks/useSession'
import CartDrawer from './features/live/components/CartDrawer.vue'
import AppToast from './shared/components/AppToast.vue'
import { isAdminSite } from './shared/site'
import { readSession } from './features/auth/data/session'

const route = useRoute()
const router = useRouter()
const { logout, syncSession } = useSession()

const isNavigating = ref(false)
if (!isAdminSite) {
  const progress = createProgress((visible) => { isNavigating.value = visible })
  router.beforeEach(progress.start)
  router.afterEach(progress.finish)
  router.onError((_, to) => progress.finish(to))

  watch(() => route.path, syncSession, { immediate: true })
} else {
  watch(() => route.fullPath, (_, __, onCleanup) => {
    if (!route.meta.requiresAdmin) return
    const session = readSession()
    if (!session) return
    const timer = window.setTimeout(() => {
      logout()
      router.replace({ name: 'admin-login' })
    }, Math.max(0, session.expires_at - Date.now()))
    onCleanup(() => window.clearTimeout(timer))
  }, { immediate: true })
}
</script>

<template>
  <RouterView />
  <template v-if="!isAdminSite">
    <div v-if="isNavigating" class="navigation-progress" aria-hidden="true" />
    <CartDrawer />
    <AppToast />
  </template>
</template>
