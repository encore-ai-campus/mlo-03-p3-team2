<script setup>
import { computed, onMounted, onUnmounted, ref, useTemplateRef } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../../../shared/components/AppIcon.vue'
import { formatCompact } from '../../../shared/format'
import { broadcasts, channelOf } from '../data/broadcastCatalog'
import BroadcastMedia from './BroadcastMedia.vue'
import ChannelAvatar from './ChannelAvatar.vue'
import ProductMini from './ProductMini.vue'
import ViewersBadge from './ViewersBadge.vue'

const DEFAULT_CARD_WIDTH = 290
const OFFSETS = [0, 0.86, 1.58, 2.2, 2.75]
const SCALES = [1, 0.86, 0.74, 0.64, 0.56]

const router = useRouter()
const items = broadcasts.live.filter(({ featured }) => featured)
const index = ref(0)
const turn = ref(0) // 이동할 때마다 타이머 애니메이션을 다시 시작한다.
const cardWidth = ref(DEFAULT_CARD_WIDTH)
const copy = useTemplateRef('copy')
const cards = useTemplateRef('cards')
const current = computed(() => items[index.value])
let observer

function go(next) {
  index.value = (next + items.length) % items.length
  turn.value += 1
  copy.value?.animate?.(
    [{ opacity: 0, transform: 'translateY(10px)' }, { opacity: 1, transform: 'none' }],
    { duration: 450, easing: 'ease-out' },
  )
}

const open = () => router.push(`/live/${current.value.routeId}`)
const select = (cardIndex) => (cardIndex === index.value ? open() : go(cardIndex))

const cardLayouts = computed(() => items.map((_, cardIndex) => {
  const count = items.length
  const offset = (cardIndex - index.value + count) % count
  // 지나간 카드는 왼쪽으로 사라진다.
  const isPast = offset === count - 1 && count > 2
  const isVisible = !isPast && offset <= 3
  const position = Math.min(offset, 4)
  const x = cardWidth.value * (isPast ? -0.35 : OFFSETS[position])
  const scale = isPast ? 0.92 : SCALES[position]
  return {
    isActive: offset === 0,
    isVisible,
    style: {
      transform: `translate3d(${x}px, -50%, 0) scale(${scale})`,
      opacity: isVisible ? 1 : 0,
      zIndex: 10 - offset,
      filter: offset === 0 ? 'none' : `brightness(${1 - Math.min(offset, 3) * 0.1})`,
      pointerEvents: isVisible ? undefined : 'none',
    },
  }
}))

onMounted(() => {
  const [firstCard] = cards.value
  observer = new ResizeObserver(() => {
    cardWidth.value = firstCard.offsetWidth || DEFAULT_CARD_WIDTH
  })
  observer.observe(firstCard)
})
onUnmounted(() => observer.disconnect())
</script>

<template>
  <section class="hero" :style="{ '--c1': current.theme[0], '--c2': current.theme[1] }">
    <div class="hero__bg" />
    <div class="hero__inner container">
      <div class="hero__copy">
        <p class="hero__eyebrow"><span class="live-dot" />지금 가장 핫한 라이브</p>
        <div ref="copy">
          <h1 class="hero__title">{{ current.title }}</h1>
          <p class="hero__ch">
            <ChannelAvatar :channel="channelOf(current)" /><b>{{ channelOf(current).name }}</b>
            <span class="sep" />
            <span><AppIcon name="eye" /><b>{{ formatCompact(current.viewers) }}</b>명 시청 중</span>
          </p>
          <div class="hero__prod">
            <ProductMini :key="current.id" :product="current.products[0]" />
          </div>
        </div>
        <button class="btn-primary" type="button" @click="open">
          <AppIcon name="play" />라이브 보러가기
        </button>
        <div class="hero__ctrl">
          <button type="button" aria-label="이전 라이브" @click="go(index - 1)">
            <AppIcon name="chevL" />
          </button>
          <span class="hero__count"><b>{{ index + 1 }}</b> / {{ items.length }}</span>
          <button type="button" aria-label="다음 라이브" @click="go(index + 1)">
            <AppIcon name="chevR" />
          </button>
          <span class="hero__timer"><i :key="turn" @animationend="go(index + 1)" /></span>
        </div>
      </div>
      <div class="hero__stage">
        <div
          v-for="(item, cardIndex) in items"
          :key="item.id"
          ref="cards"
          class="hcard"
          :class="{ 'is-active': cardLayouts[cardIndex].isActive }"
          :style="cardLayouts[cardIndex].style"
          :aria-hidden="!cardLayouts[cardIndex].isVisible"
          :aria-label="item.title"
          tabindex="0"
          role="button"
          @click="select(cardIndex)"
          @keydown.enter.prevent="select(cardIndex)"
          @keydown.space.prevent="select(cardIndex)"
        >
          <BroadcastMedia :item="item" :size="600" />
          <div class="hcard__top">
            <span class="badge-live">LIVE</span><ViewersBadge :viewers="item.viewers" />
          </div>
          <span class="hcard__play"><AppIcon name="play" /></span>
        </div>
      </div>
    </div>
  </section>
</template>
