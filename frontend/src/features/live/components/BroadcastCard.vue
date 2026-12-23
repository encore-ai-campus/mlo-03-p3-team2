<script setup>
import { onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../../../shared/components/AppIcon.vue'
import { formatCompact, formatDuration } from '../../../shared/format'
import { channelOf } from '../data/broadcastCatalog'
import BroadcastMedia from './BroadcastMedia.vue'
import ChannelLine from './ChannelLine.vue'
import LivePreview from './LivePreview.vue'
import ProductMini from './ProductMini.vue'
import ViewersBadge from './ViewersBadge.vue'

const props = defineProps({ item: { type: Object, required: true } }) // live, replay, clip
const router = useRouter()
const open = () => router.push(`/live/${props.item.routeId}`)

// 마우스가 스쳐 지나갈 때마다 영상을 연결하지 않도록 잠시 머물렀을 때만 재생한다.
const PREVIEW_DELAY_MS = 200
const isPreviewing = ref(false)
let previewTimer

function startPreview({ pointerType }) {
  if (props.item.type !== 'live' || pointerType !== 'mouse') return
  previewTimer = setTimeout(() => { isPreviewing.value = true }, PREVIEW_DELAY_MS)
}

function stopPreview() {
  clearTimeout(previewTimer)
  isPreviewing.value = false
}

onUnmounted(stopPreview)
</script>

<template>
  <article
    class="card"
    :class="`card--${item.type}`"
    tabindex="0"
    :aria-label="item.title"
    @click="open"
    @pointerenter="startPreview"
    @pointerleave="stopPreview"
    @keydown.enter.self.prevent="open"
    @keydown.space.self.prevent="open"
  >
    <div class="card__thumb">
      <BroadcastMedia :item="item" />
      <LivePreview v-if="isPreviewing" :item="item" />
      <template v-if="item.type === 'live'">
        <div class="card__badges">
          <span class="badge-live">LIVE</span><ViewersBadge :viewers="item.viewers" />
        </div>
      </template>
      <template v-else>
        <div v-if="item.type === 'replay'" class="card__badges">
          <span class="badge-dim">다시보기</span>
        </div>
        <span class="card__views"><AppIcon name="play" />{{ formatCompact(item.views) }}</span>
        <span class="card__dur">{{ formatDuration(item.sec) }}</span>
      </template>
    </div>
    <div v-if="item.type === 'clip'" class="card__body">
      <h3 class="card__title">{{ item.title }}</h3>
      <p v-if="item.description" class="card__sub">{{ item.description }}</p>
      <ChannelLine :channel="channelOf(item)" />
    </div>
    <div v-else class="card__body">
      <ChannelLine :channel="channelOf(item)" />
      <h3 class="card__title">{{ item.title }}</h3>
      <p v-if="item.type === 'replay'" class="card__sub">{{ item.aired }} 방송</p>
      <ProductMini v-if="item.products.length" :product="item.products[0]" />
    </div>
  </article>
</template>
