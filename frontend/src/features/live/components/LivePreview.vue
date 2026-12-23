<script setup>
import LiveStream from './LiveStream.vue'
import LoopStream from './LoopStream.vue'

// 카드 위에서 지금 방송 중인 장면을 소리 없이 보여 준다. 영상이 없는 목업은 표지를 그대로 둔다.
defineProps({ item: { type: Object, required: true } })
</script>

<template>
  <LoopStream v-if="item.loopVideo" :src="item.loopVideo" is-preview />
  <LiveStream v-else-if="item.isStudio" :broadcast-key="item.routeId" is-preview />
</template>
