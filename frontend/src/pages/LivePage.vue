<script setup>
import { computed, watch } from 'vue'
import BroadcastPlayer from '../features/live/components/BroadcastPlayer.vue'
import { findBroadcastByRoute, loadTempShorts } from '../features/live/data/broadcastCatalog'
import AppFooter from '../shared/components/AppFooter.vue'
import { useBodyClass } from '../shared/hooks/useBodyClass'

const props = defineProps({ id: { type: String, required: true } })
const item = computed(() => findBroadcastByRoute(props.id))

loadTempShorts()
useBodyClass('no-scroll', item)
useBodyClass('player-open', item)

watch(item, (value) => {
  if (value) document.title = `${value.title} | Enshora`
}, { immediate: true })
</script>

<template>
  <!-- key가 바뀌면 이전 방송의 채팅, 영상, 타이머를 모두 정리하고 새로 연결한다. -->
  <BroadcastPlayer v-if="item" :key="item.routeId" :item="item" />
  <template v-else>
    <main class="app">
      <div class="container page">
        <h1>방송을 찾을 수 없어요</h1>
        <RouterLink to="/">Enshora 홈으로</RouterLink>
      </div>
    </main>
    <AppFooter />
  </template>
</template>
