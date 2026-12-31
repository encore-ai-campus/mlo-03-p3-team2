<script setup>
import { onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../../../shared/components/AppIcon.vue'
import LoadingSpinner from '../../../shared/components/LoadingSpinner.vue'
import { formatCompact, formatDuration } from '../../../shared/format'
import { categoryName } from '../data/broadcastCatalog'
import { broadcastPath } from '../data/broadcastPath'
import BroadcastMedia from './BroadcastMedia.vue'
import LiveBadge from './LiveBadge.vue'
import LivePreview from './LivePreview.vue'
import ProductMini from './ProductMini.vue'

const props = defineProps({
  item: { type: Object, required: true },
  isSearch: Boolean,
})
const router = useRouter()
const open = () => router.push(broadcastPath(props.item.routeType || props.item.type, props.item.routeId))

// 마우스가 스쳐 지나갈 때마다 영상을 연결하지 않도록 잠시 머물렀을 때만 재생한다.
const PREVIEW_DELAY_MS = 200
const isPreviewing = ref(false)
const isBuffering = ref(false)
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
    :class="[`card--${item.type}`, { 'card--search': isSearch }]"
    tabindex="0"
    :aria-label="item.title"
    @click="open"
    @pointerenter="startPreview"
    @pointerleave="stopPreview"
    @keydown.enter.self.prevent="open"
    @keydown.space.self.prevent="open"
  >
    <div class="card__thumb">
      <BroadcastMedia :item="item" :cover-only="isSearch" @buffering="isBuffering = $event" />
      <LoadingSpinner v-if="isBuffering" is-delayed />
      <LivePreview v-if="isPreviewing" :item="item" />
      <div v-if="item.type === 'live'" class="card__badges">
        <LiveBadge :viewers="item.viewers" />
      </div>
      <div v-else-if="item.type === 'scheduled'" class="card__badges">
        <span class="badge-dim">방송 예정</span>
      </div>
      <template v-else>
        <div v-if="item.type === 'replay'" class="card__badges">
          <span class="badge-dim">다시보기</span>
        </div>
        <span class="card__views"><AppIcon name="play" />{{ formatCompact(item.views) }}</span>
        <span v-if="!isSearch || item.sec > 0" class="card__dur">{{ formatDuration(item.sec) }}</span>
      </template>
    </div>
    <div v-if="item.type === 'clip'" class="card__body">
      <h3 class="card__title">{{ item.title }}</h3>
      <p v-if="item.description" class="card__sub">{{ item.description }}</p>
    </div>
    <div v-else class="card__body">
      <h3 class="card__title">{{ item.title }}</h3>
      <p v-if="item.type === 'replay' && (!isSearch || item.aired)" class="card__sub">{{ item.aired }} 방송</p>
      <p v-else-if="isSearch && item.type !== 'replay'" class="card__sub">{{ categoryName(item.category) }}</p>
      <ProductMini v-if="item.products.length" :product="item.products[0]" />
    </div>
  </article>
</template>

<style scoped>
.card--search .card__thumb { border-radius: 12px; }
.card--search .card__title { min-height: 0; font-size: 15px; font-weight: 600; }
.card--search .card__sub {
  color: var(--text-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.card--search :deep(.pmini) { padding: 0; background: none; }
.card--search :deep(.pmini__thumb) {
  width: 44px;
  height: 44px;
  border: 1px solid var(--line);
  border-radius: 6px;
}
.card--search :deep(.pmini__name) { color: var(--text-muted); }
.card--search :deep(.pmini__price) { font-size: 15px; }
</style>
