<script setup>
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import BroadcastPlayer from '../features/live/components/BroadcastPlayer.vue'
import {
  categories, loadCategories, resolveBroadcastByRoute,
} from '../features/live/data/broadcastCatalog'
import { broadcastPath } from '../features/live/data/broadcastPath'
import AppFooter from '../shared/components/AppFooter.vue'
import { useBodyClass } from '../shared/hooks/useBodyClass'

const props = defineProps({ id: { type: String, required: true } })
const router = useRouter()
const item = ref(null)
const message = ref('')
if (!categories.length) loadCategories()

watch(() => props.id, async (id, _, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  item.value = null
  message.value = '방송을 불러오는 중이에요'
  try {
    const result = await resolveBroadcastByRoute(id, controller.signal)
    if (controller.signal.aborted) return
    // 이동하면 제목이 기본값으로 돌아가므로 주소를 먼저 맞춘다.
    if (result) await router.replace(broadcastPath(result.type, id))
    if (controller.signal.aborted) return
    item.value = result
    if (result) document.title = `${result.title} | Enshora`
    else message.value = '방송을 찾을 수 없어요'
  } catch {
    if (!controller.signal.aborted) message.value = '방송을 불러오지 못했어요'
  }
}, { immediate: true })

useBodyClass('no-scroll', item)
useBodyClass('player-open', item)
</script>

<template>
  <!-- key가 바뀌면 이전 방송의 채팅, 영상, 타이머를 모두 정리하고 새로 연결한다. -->
  <BroadcastPlayer v-if="item" :key="item.routeId" :item="item" />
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
