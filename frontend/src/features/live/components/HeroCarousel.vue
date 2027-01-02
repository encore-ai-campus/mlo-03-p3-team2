<script setup>
import { computed, nextTick, onUnmounted, ref, useTemplateRef, watch } from 'vue'
import { useRouter } from 'vue-router'
import AppIcon from '../../../shared/components/AppIcon.vue'
import LoadingSpinner from '../../../shared/components/LoadingSpinner.vue'
import { formatDuration } from '../../../shared/format'
import { bannerItems, broadcasts, catalogState, loadReplayProduct, replayProducts } from '../data/broadcastCatalog'
import { broadcastPath } from '../data/broadcastPath'
import BroadcastMedia from './BroadcastMedia.vue'
import LiveBadge from './LiveBadge.vue'
import LivePreview from './LivePreview.vue'
import ProductMini from './ProductMini.vue'

const DEFAULT_CARD_WIDTH = 290
const OFFSETS = [0, 0.86, 1.58, 2.2, 2.75]
const SCALES = [1, 0.86, 0.74, 0.64, 0.56]

const router = useRouter()
const items = computed(bannerItems)
const isLoading = computed(() => (
  !broadcasts.live.length && (
    (!catalogState.live.isReady && !catalogState.live.error)
    || (catalogState.replay.isLoading && !broadcasts.replay.length)
  )
))
const readyCovers = ref(new Set())
const firstId = ref(items.value[0]?.id)
const index = ref(0)
const turn = ref(0) // 이동할 때마다 타이머 애니메이션을 다시 시작한다.
const cardWidth = ref(DEFAULT_CARD_WIDTH)
const copy = useTemplateRef('copy')
const stage = useTemplateRef('stage')
const cards = useTemplateRef('cards')
const hero = useTemplateRef('hero')
const isOnScreen = ref(false) // 배너가 보일 때만 맨 앞 라이브를 재생한다.
const current = computed(() => items.value[index.value])
const isReplay = computed(() => current.value?.type === 'replay')
const label = computed(() => isReplay.value ? '다시보기' : '라이브')
const liveCount = computed(() => items.value.filter(({ type }) => type !== 'replay').length)
// 라이브가 있으면 라이브끼리만 자동으로 넘기고, 다시보기는 직접 넘길 때만 앞으로 온다.
const isAutoPlay = computed(() => !liveCount.value || (!isReplay.value && liveCount.value > 1))
const product = computed(() => isReplay.value
  ? replayProducts.get(current.value.routeId) : current.value?.products[0])

watch(items, (list) => {
  list.filter(({ type }) => type === 'replay').forEach(loadReplayProduct)
}, { immediate: true })

let observer
let screenObserver

function go(next) {
  if (catalogState.live.isStarting) return
  index.value = (next + items.value.length) % items.value.length
  turn.value += 1
  fadeCopy()
}

function fadeCopy(hasNewCard = false) {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
  copy.value?.animate?.(
    [{ opacity: 0, transform: 'translateY(10px)' }, { opacity: 1, transform: 'none' }],
    { duration: 450, easing: 'ease-out' },
  )
  if (hasNewCard) stage.value?.firstElementChild?.animate([{ opacity: 0 }, { opacity: 1 }], 450)
}

const open = () => router.push(broadcastPath(current.value.type, current.value.routeId))
const select = (cardIndex) => (cardIndex === index.value ? open() : go(cardIndex))

const cardLayouts = computed(() => items.value.map((_, cardIndex) => {
  const count = items.value.length
  const offset = (cardIndex - index.value + count) % count
  // 한 화면에 4장까지 보이고, 5장일 때만 지나간 카드가 왼쪽으로 사라진다.
  const isPast = offset === count - 1 && count > 4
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

function observeCard() {
  observer?.disconnect()
  const firstCard = cards.value?.[0]
  if (!firstCard) return
  observer = new ResizeObserver(() => {
    cardWidth.value = firstCard.offsetWidth || DEFAULT_CARD_WIDTH
  })
  observer.observe(firstCard)
}

watch(hero, (element) => {
  screenObserver?.disconnect()
  if (!element) return
  screenObserver = new IntersectionObserver(([entry]) => {
    isOnScreen.value = entry.isIntersecting
  })
  screenObserver.observe(element)
  observeCard()
})
// 새 라이브가 켜지면 첫 카드로 보여 주고, 그 외에는 보고 있던 카드를 유지한다.
watch(() => items.value.map(({ id }) => id), (ids, oldIds) => {
  firstId.value ??= ids[0]
  if (ids.join() === oldIds.join()) return
  const hasNewLive = !oldIds.includes(ids[0])
  const currentId = oldIds[index.value]
  index.value = hasNewLive ? 0 : Math.max(0, ids.indexOf(currentId))
  if (hasNewLive) turn.value += 1
  if (currentId && ids[index.value] !== currentId) nextTick(() => fadeCopy(hasNewLive))
})
watch(items, observeCard, { flush: 'post' })
onUnmounted(() => {
  observer?.disconnect()
  screenObserver?.disconnect()
})
</script>

<template>
  <section v-if="isLoading" class="hero" aria-hidden="true">
    <div class="hero__inner container">
      <div class="hero__copy">
        <div class="hero__eyebrow skeleton-line skeleton-line--sub" />
        <div class="hero__title skeleton-line" />
        <div class="hero__prod"><div class="skeleton-line" /></div>
        <div class="btn-primary skeleton-line" />
        <div class="hero__ctrl skeleton-line" />
      </div>
      <div class="hero__stage"><div class="hcard skeleton-box"><LoadingSpinner /></div></div>
    </div>
  </section>
  <section v-else-if="current" ref="hero" class="hero" :style="{ '--c1': current.theme[0], '--c2': current.theme[1] }">
    <div class="hero__bg" />
    <div class="hero__inner container" :inert="catalogState.live.isStarting">
      <div class="hero__copy">
        <p v-if="isReplay" class="hero__eyebrow hero__replay"><AppIcon name="play" />놓친 라이브 다시보기</p>
        <p v-else class="hero__eyebrow"><span class="live-dot" />지금 진행 중인 라이브</p>
        <div ref="copy">
          <h1 class="hero__title">{{ current.title }}</h1>
          <p v-if="isReplay" class="hero__aired">{{ current.aired }} 방송 · {{ formatDuration(current.sec) }}</p>
          <div class="hero__prod">
            <ProductMini v-if="product" :key="current.id" :product="product" />
          </div>
        </div>
        <button class="btn-primary" type="button" @click="open">
          <AppIcon name="play" />{{ label }} 보러가기
        </button>
        <div class="hero__ctrl">
          <button type="button" aria-label="이전 방송" @click="go(index - 1)">
            <AppIcon name="chevL" />
          </button>
          <span class="hero__count"><b>{{ index + 1 }}</b> / {{ items.length }}</span>
          <button type="button" aria-label="다음 방송" @click="go(index + 1)">
            <AppIcon name="chevR" />
          </button>
          <span v-if="isAutoPlay" class="hero__timer"><i :key="turn" @animationend="go((index + 1) % (liveCount || items.length))" /></span>
        </div>
      </div>
      <div ref="stage" class="hero__stage">
        <div
          v-for="(item, cardIndex) in items"
          :key="item.id"
          ref="cards"
          class="hcard"
          :class="{ 'is-active': cardLayouts[cardIndex].isActive }"
          :style="cardLayouts[cardIndex].style"
          :aria-hidden="!cardLayouts[cardIndex].isVisible"
          :aria-label="item.title"
          :tabindex="cardLayouts[cardIndex].isVisible ? 0 : -1"
          role="button"
          @click="select(cardIndex)"
          @keydown.enter.prevent="select(cardIndex)"
          @keydown.space.prevent="select(cardIndex)"
        >
          <BroadcastMedia
            :item="item"
            :size="600"
            cover-only
            :priority="item.id === firstId && cardLayouts[cardIndex].isActive"
            @cover-ready="readyCovers.add(item.id)"
          />
          <LivePreview
            v-if="!isReplay && isOnScreen && item.id === current.id && (!item.cover || readyCovers.has(item.id))"
            :item="item"
          />
          <div class="hcard__top">
            <span v-if="item.type === 'replay'" class="badge-dim">다시보기</span>
            <LiveBadge v-else :viewers="item.viewers" />
          </div>
          <span class="hcard__play"><AppIcon name="play" /></span>
        </div>
      </div>
    </div>
    <Transition name="hero-fade" appear>
      <div v-if="catalogState.live.isStarting" class="hero__starting" role="status">
        <LoadingSpinner />라이브가 시작돼요
      </div>
    </Transition>
  </section>
</template>
