<script setup>
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { createProgress } from './shared/navigationProgress'
import AdminReloginPanel from './features/auth/components/AdminReloginPanel.vue'
import { expireSession, needsLogin } from './features/auth/hooks/useAdminSession'
import { useSession } from './features/auth/hooks/useSession'
import CartDrawer from './features/live/components/CartDrawer.vue'
import { isSending } from './features/live/hooks/useSending'
import AppToast from './shared/components/AppToast.vue'
import { isAdminSite } from './shared/site'
import { readSession } from './features/auth/data/session'

const route = useRoute()
const router = useRouter()
const { syncSession } = useSession()

const isNavigating = ref(false)
if (!isAdminSite) {
  const progress = createProgress((visible) => { isNavigating.value = visible })
  router.beforeEach(progress.start)
  router.afterEach(progress.finish)
  router.onError((_, to) => progress.finish(to))

  watch(() => route.path, syncSession, { immediate: true })
} else {
  watch([() => route.path, needsLogin], (_, __, onCleanup) => {
    if (!route.meta.requiresAdmin) {
      needsLogin.value = false
      return
    }
    if (needsLogin.value) return
    const session = readSession()
    if (!session) return
    const delay = Math.max(0, session.expires_at - Date.now())
    const timer = window.setTimeout(() => expireSession(router), delay)
    onCleanup(() => window.clearTimeout(timer))
  }, { immediate: true })

  watch(isSending, (sending) => {
    if (!sending && needsLogin.value && route.meta.requiresAdmin) {
      router.replace({ name: 'admin-login' })
    }
  })
}
</script>

<template>
  <RouterView />
  <template v-if="!isAdminSite">
    <div v-if="isNavigating" class="navigation-progress" aria-hidden="true" />
    <CartDrawer />
    <AppToast />
  </template>
  <AdminReloginPanel v-else-if="needsLogin && route.meta.requiresAdmin" />
</template>
