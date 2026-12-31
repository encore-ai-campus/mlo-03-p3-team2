<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from '../shared/components/AppIcon.vue'
import BroadcastMedia from '../features/live/components/BroadcastMedia.vue'
import BroadcastPlayer from '../features/live/components/BroadcastPlayer.vue'
import PanelSkeleton from '../features/live/components/PanelSkeleton.vue'
import ChatMessages from '../features/chat/components/ChatMessages.vue'
import {
  broadcasts, categories, loadCategories, resolveBroadcastByRoute,
} from '../features/live/data/broadcastCatalog'
import { BROADCAST_PATHS, broadcastPath } from '../features/live/data/broadcastPath'
import AppFooter from '../shared/components/AppFooter.vue'
import LoadingSpinner from '../shared/components/LoadingSpinner.vue'
import { goBack, playerOrigin } from '../shared/routeState'
import { useBodyClass } from '../shared/hooks/useBodyClass'
import { useEventListener } from '../shared/hooks/useEventListener'

const props = defineProps({ id: { type: String, required: true } })
const route = useRoute()
const router = useRouter()
const item = ref(null)
const message = ref('')
const isOpen = computed(() => !message.value)
const preview = computed(() => {
  for (const list of Object.values(broadcasts)) {
    const match = list.find((entry) => entry.routeId === props.id)
    if (match) return match
  }
})
const isLiveLoading = computed(() => route.path.startsWith(`${BROADCAST_PATHS.live}/`))
const theme = computed(() => (item.value || preview.value)?.theme)
let isFirstBroadcast = true

const close = () => {
  const type = item.value?.type || preview.value?.type || 'live'
  const state = window.history.state ?? {}
  const from = playerOrigin(route.path, state)
  if (Number.isInteger(from) && from < state.position) goBack(router, from - state.position)
  else router.push(`/#${type}`)
}

if (!categories.length) loadCategories()

watch(() => props.id, async (id, _, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  if (item.value) isFirstBroadcast = false
  item.value = null
  message.value = ''
  try {
    const result = await resolveBroadcastByRoute(id, controller.signal)
    if (controller.signal.aborted) return
    // 이동하면 제목이 기본값으로 돌아가므로 주소를 먼저 맞춘다.
    const path = result && broadcastPath(result.type, id)
    if (path && path !== route.path && route.params.id === id) {
      await router.replace({ path, query: route.query, hash: route.hash })
    }
    if (controller.signal.aborted) return
    item.value = result
    if (result) document.title = `${result.title} | Enshora`
    else message.value = '방송을 찾을 수 없어요'
  } catch {
    if (!controller.signal.aborted) message.value = '방송을 불러오지 못했어요'
  }
}, { immediate: true })

useBodyClass('no-scroll', isOpen)
useBodyClass('player-open', isOpen)
useEventListener(() => window, 'keydown', (event) => {
  if (event.defaultPrevented || event.key !== 'Escape') return
  if (isOpen.value && !item.value) close()
})
</script>

<template>
  <div v-if="isOpen" class="player is-open" role="dialog" aria-modal="true" aria-label="라이브 플레이어">
    <div class="player__bg" :style="{ '--c1': theme?.[0], '--c2': theme?.[1] }" />
    <button class="player__close" type="button" aria-label="플레이어 닫기" @click="close">
      <AppIcon name="close" boxed />
    </button>

    <BroadcastPlayer
      v-if="item"
      :key="item.routeId"
      :item="item"
      :class="{ 'player-enter': isFirstBroadcast }"
      @close="close"
    />
    <div v-else class="player__layout player-loading">
      <div class="player__nav" aria-hidden="true" />
      <section class="stage">
        <div v-if="preview" class="stage__media">
          <BroadcastMedia :key="preview.routeId" :item="preview" cover-only priority />
          <div class="stage__shade" />
        </div>
        <LoadingSpinner is-delayed />
        <div class="stage__top">
          <div class="stage__status">
            <span class="badge-gray" role="status">방송을 불러오는 중이에요</span>
          </div>
          <h2 v-if="preview" class="stage__title">{{ preview.title }}</h2>
          <div v-else class="stage__title"><span class="skeleton-line skeleton-line--title" /></div>
        </div>
        <template v-if="isLiveLoading">
          <ChatMessages is-loading />
          <div class="stage__bottom" aria-hidden="true">
            <div class="product-pill skeleton-box" />
            <div class="chat-form skeleton-box" />
          </div>
        </template>
      </section>
      <PanelSkeleton />
    </div>
  </div>
  <template v-else>
    <main class="app">
      <div class="container page">
        <h1>{{ message }}</h1>
        <RouterLink to="/">Enshora 홈으로</RouterLink>
      </div>
    </main>
    <AppFooter />
  </template>
</template>
