<script setup>
import { watch } from 'vue'
import { useRoute } from 'vue-router'
import { useSession } from './features/auth/hooks/useSession'
import CartDrawer from './features/live/components/CartDrawer.vue'
import { useBroadcastTicker } from './features/live/hooks/useBroadcastTicker'
import AppToast from './shared/components/AppToast.vue'
import { isAdminSite } from './shared/site'

const route = useRoute()
const { syncSession } = useSession()

if (!isAdminSite) {
  useBroadcastTicker()
  watch(() => route.path, syncSession, { immediate: true })
}
</script>

<template>
  <RouterView />
  <template v-if="!isAdminSite">
    <CartDrawer />
    <AppToast />
  </template>
</template>
