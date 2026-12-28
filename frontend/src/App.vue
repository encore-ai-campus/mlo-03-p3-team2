<script setup>
import { watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSession } from './features/auth/hooks/useSession'
import CartDrawer from './features/live/components/CartDrawer.vue'
import { useBroadcastTicker } from './features/live/hooks/useBroadcastTicker'
import AppToast from './shared/components/AppToast.vue'
import { isAdminSite } from './shared/site'
import { readSession } from './features/auth/data/session'

const route = useRoute()
const router = useRouter()
const { logout, syncSession } = useSession()

if (!isAdminSite) {
  useBroadcastTicker()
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
    <CartDrawer />
    <AppToast />
  </template>
</template>
