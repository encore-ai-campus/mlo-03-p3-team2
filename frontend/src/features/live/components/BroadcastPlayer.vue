<script setup>
import { computed, onUnmounted, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ChatForm from '../../chat/components/ChatForm.vue'
import ChatMessages from '../../chat/components/ChatMessages.vue'
import { useChatMessages } from '../../chat/hooks/useChatMessages'
import { useReplayChat } from '../../chat/hooks/useReplayChat'
import AppIcon from '../../../shared/components/AppIcon.vue'
import LoadingSpinner from '../../../shared/components/LoadingSpinner.vue'
import { formatCompact, formatDuration } from '../../../shared/format'
import { queryText } from '../../../shared/query'
import { changeQuery, closeOverlay, playerOrigin } from '../../../shared/routeState'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { useToast } from '../../../shared/hooks/useToast'
import { fetchBroadcastDetail } from '../api/liveBroadcasts'
import { broadcasts, catalogState, loadMoreClips, normalizeLive } from '../data/broadcastCatalog'
import { broadcastPath } from '../data/broadcastPath'
import { playerSound } from '../data/playerSound'
import { useLikes } from '../hooks/useLikes'
import { useReplayVideo } from '../hooks/useReplayVideo'
import { useShop } from '../hooks/useShop'
import { useStageSwipe } from '../hooks/useStageSwipe'
import BroadcastMedia from './BroadcastMedia.vue'
import BroadcastPanel from './BroadcastPanel.vue'
import LiveBadge from './LiveBadge.vue'
import LiveStream from './LiveStream.vue'
import LoopStream from './LoopStream.vue'
import ProductPrice from './ProductPrice.vue'
import ProductThumb from './ProductThumb.vue'
import StageProgress from './StageProgress.vue'

const DESKTOP_QUERY = '(min-width: 768px)'
const TOUCH_QUERY = '(hover: none)'
const SEEK_SECONDS = 10
const BADGES = {
  replay: { label: '다시보기', style: 'badge-gray' },
  clip: { label: '숏클립', style: 'badge-gray' },
}

// 방송이 바뀌면 부모가 key로 새로 만들므로 이 컴포넌트가 살아 있는 동안 다른 방송으로 바뀌지 않는다.
const props = defineProps({ item: { type: Object, required: true } })
const { item } = props
const { type } = item
const isLive = type === 'live'

const router = useRouter()
const route = useRoute()
const playerPath = route.path
const { showToast } = useToast()
const { isCartOpen } = useShop()
const mainProduct = computed(() => item.products[0])
const siblings = computed(() => broadcasts[type])
const index = computed(() => siblings.value.findIndex((entry) => entry.routeId === item.routeId))

const emit = defineEmits(['close'])

let isUnmounted = false
onUnmounted(() => { isUnmounted = true })

function moveTo(next, replace = false) {
  if (route.path !== playerPath) return
  const state = { playerFrom: playerOrigin(route.path, window.history.state ?? {}), overlayFrom: null }
  router[replace ? 'replace' : 'push']({ path: broadcastPath(type, next.routeId), state })
}

function go(delta) {
  const next = siblings.value[index.value + delta]
  if (next) moveTo(next)
  else if (type === 'clip' && delta > 0) advanceClip()
  else showToast(delta < 0 ? '첫 번째 방송이에요' : '마지막 방송이에요')
}

let productRequest
async function refreshProducts() {
  productRequest?.abort()
  productRequest = new AbortController()
  const { signal } = productRequest
  const detail = await fetchBroadcastDetail(item.routeId, signal).catch(() => null)
  if (detail && !signal.aborted) item.products = normalizeLive(detail).products
}
onUnmounted(() => productRequest?.abort())

// 실시간 채팅은 라이브 방송에서만 연결한다.
const { chat, sendMessage } = isLive
  ? useChatMessages(item.routeId, (body) => { item.notice = body ?? '' }, refreshProducts)
  : {}
const stream = useTemplateRef('stream')
const isOnAir = item.isStudio || item.isLoop
const viewer = ref({
  status: isOnAir ? '방송 연결 중' : item.isEnded ? '방송 종료' : '방송 대기 중',
  isLive: false,
  isBuffering: isOnAir,
  isMuted: playerSound.isMuted,
})

let isAdvancingClip = false
async function advanceClip(replace = false) {
  if (isAdvancingClip) return
  isAdvancingClip = true
  if (index.value >= siblings.value.length - 1) await loadMoreClips()
  isAdvancingClip = false
  if (isUnmounted || route.path !== playerPath) return
  if (catalogState.clip.error) return showToast(catalogState.clip.error)
  const next = siblings.value[index.value + 1] || siblings.value[0]
  if (next && next.routeId !== item.routeId) moveTo(next, replace)
  else showToast('마지막 숏클립이에요')
}

const media = useTemplateRef('media')
const { replay, listeners, seek, ...replayVideo } = useReplayVideo(item, () => media.value?.video, {
  onEnded: () => advanceClip(true),
})
const replayMessages = type === 'replay'
  ? useReplayChat(item.routeId, () => replay.position)
  : undefined

const badge = computed(() => (
  isLive
    ? { label: viewer.value.status, style: viewer.value.isLive ? 'badge-live' : 'badge-gray' }
    : BADGES[type]
))
const isBuffering = computed(() => (isLive ? viewer.value.isBuffering : replay.isBuffering))
const hasAudioButton = computed(() => (isLive ? viewer.value.isLive : replay.isAvailable))
const isMuted = computed(() => (isLive ? viewer.value.isMuted : replay.isMuted))
const toggleAudio = () => (isLive ? stream.value.toggleAudio() : replayVideo.toggleAudio())

// 애니메이션을 처음부터 다시 시작한다.
function pop(element) {
  element.classList.remove('is-pop')
  void element.offsetWidth
  element.classList.add('is-pop')
}

// 마우스가 없는 기기에서는 영상을 눌러 재생 버튼을 켜고 끈다.
const isPlaybackShown = ref(false)
function handleStageClick({ target }) {
  if (!window.matchMedia(TOUCH_QUERY).matches) return
  if (!target.closest('button, input, form, .stage__progress')) {
    isPlaybackShown.value = !isPlaybackShown.value
  }
}
const playbackButton = useTemplateRef('playbackButton')
function togglePlayback() {
  pop(playbackButton.value)
  if (replay.isPaused) isPlaybackShown.value = false
  replayVideo.togglePlay()
}

const notice = computed(() => {
  if (replay.hasError) return { label: '안내', text: '영상을 불러오지 못했어요.' }
  return item.notice ? { label: '공지', text: item.notice } : null
})

const { likes, isLiked, hearts, like: addLike, removeHeart } = useLikes(item)
const likeButton = useTemplateRef('likeButton')
function like() {
  addLike()
  pop(likeButton.value)
}
function handleDoubleClick({ target }) {
  if (!target.closest('button, input, form, .stage__chat')) like()
}

const tab = computed({
  get: () => queryText(route.query.tab) === 'notice' ? 'notice' : 'products',
  set: (value) => {
    if (route.path === playerPath) changeQuery(router, { tab: value === 'notice' ? 'notice' : null })
  },
})
const isSheetOpen = computed(() => queryText(route.query.sheet) === '1')
function closeSheet() {
  if (route.path === playerPath && isSheetOpen.value) closeOverlay(router, ['sheet', 'tab'])
}

function togglePanel() {
  if (isSheetOpen.value) closeSheet()
  else changeQuery(router, { sheet: '1', tab: null }, { overlay: true })
}
let shouldCloseSheet = false
function closeSheetOnDesktop() {
  if (!shouldCloseSheet || queryText(route.query.cart) === '1') return
  shouldCloseSheet = false
  closeSheet()
}
useEventListener(() => window.matchMedia(DESKTOP_QUERY), 'change', (event) => {
  // 장바구니 위에서 크기가 바뀌면 먼저 장바구니가 닫힐 때까지 기다린다.
  shouldCloseSheet = event.matches && isSheetOpen.value
  closeSheetOnDesktop()
})
watch(() => queryText(route.query.cart), closeSheetOnDesktop, { flush: 'post' })

async function share() {
  const url = `${window.location.origin}${broadcastPath(type, item.routeId)}`
  try {
    await navigator.clipboard.writeText(url)
    showToast('방송 링크를 복사했어요. 친구에게 공유해 보세요!')
  } catch {
    showToast(url)
  }
}

const { handleWheel, handleTouchStart, handleTouchEnd } = useStageSwipe(go)

function handleEscape() {
  if (isSheetOpen.value) closeSheet()
  else emit('close')
}

useEventListener(() => document, 'keydown', (event) => {
  // 장바구니가 열려 있거나 방금 닫은 입력은 플레이어에서 처리하지 않는다.
  if (isCartOpen.value || event.defaultPrevented) return
  if (event.key === 'Escape') {
    handleEscape()
    return
  }
  if (event.target.matches('input, textarea')) return

  const seekBy = (seconds) => seek(replay.position + seconds)
  const actions = {
    ArrowDown: () => go(1),
    ArrowUp: () => go(-1),
    ...(replay.isAvailable && {
      ArrowRight: () => seekBy(SEEK_SECONDS),
      ArrowLeft: () => seekBy(-SEEK_SECONDS),
    }),
    ...(replay.isAvailable && !event.target.closest('button, a') && {
      ' ': replayVideo.togglePlay,
    }),
  }
  const action = actions[event.key]
  if (action) {
    event.preventDefault()
    action()
  } else if (event.key.toLowerCase() === 'l') {
    like()
  }
})
</script>

<template>
    <div class="player__layout">
      <div class="player__nav">
        <button type="button" aria-label="이전 방송" :disabled="index <= 0" @click="go(-1)">
          <AppIcon name="chevU" boxed />
        </button>
        <button
          type="button"
          aria-label="다음 방송"
          :disabled="type !== 'clip' && index >= siblings.length - 1"
          @click="go(1)"
        >
          <AppIcon name="chevD" boxed />
        </button>
      </div>

      <section
        class="stage"
        :class="{ 'is-playback-shown': isPlaybackShown }"
        :data-type="type"
        @click="handleStageClick"
        @wheel="handleWheel"
        @touchstart.passive="handleTouchStart"
        @touchend="handleTouchEnd"
        @dblclick="handleDoubleClick"
      >
        <div class="stage__media">
          <BroadcastMedia
            ref="media"
            :item="item"
            :size="720"
            :cover-only="replay.hasError"
            is-player
            v-on="listeners"
          />
          <LoopStream
            v-if="item.loopVideo"
            ref="stream"
            :src="item.loopVideo"
            @change="viewer = $event"
          />
          <LiveStream
            v-else-if="item.isStudio"
            ref="stream"
            :route-key="item.routeId"
            @change="viewer = $event"
          />
        </div>
        <div class="stage__shade" />
        <div v-if="replay.isAvailable" class="stage__dim" />
        <LoadingSpinner v-if="isBuffering" is-delayed />

        <div class="stage__top">
          <div class="stage__status">
            <LiveBadge v-if="viewer.isLive" :viewers="chat.viewers" />
            <span v-else :class="badge.style">{{ badge.label }}</span>
            <span v-if="type === 'replay'" class="stage__meta">
              조회 {{ formatCompact(item.views) }} · {{ item.aired }} 방송 ·
              {{ formatDuration(replay.position) }} / {{ formatDuration(replay.duration) }}
            </span>
            <span v-else-if="type === 'clip'" class="stage__meta">
              <AppIcon name="play" />재생 {{ formatCompact(item.views) }}
            </span>
          </div>
          <StageProgress
            v-if="replay.isAvailable && replay.duration > 0"
            :position="replay.position"
            :duration="replay.duration"
            @seek="seek"
          />
          <h2 class="stage__title">{{ item.title }}</h2>
          <p v-if="notice" class="stage__notice">
            <b>{{ notice.label }}</b><span>{{ notice.text }}</span>
          </p>
        </div>

        <div class="stage__bottom">
          <div class="stage__feed">
            <ChatMessages
              :messages="isLive ? chat.messages : replayMessages"
              :is-loading="isLive && chat.isLoading"
            />
            <div class="stage__actions">
              <button class="act" type="button" aria-label="공유하기" @click="share">
                <span class="act__icon"><AppIcon name="share" boxed /></span>
              </button>
              <button
                v-if="hasAudioButton"
                class="act"
                type="button"
                :aria-label="isMuted ? '소리 켜기' : '소리 끄기'"
                @click="toggleAudio"
              >
                <span class="act__icon">
                  <AppIcon :name="isMuted ? 'volumeOff' : 'volumeOn'" boxed />
                </span>
              </button>
              <button
                ref="likeButton"
                class="act act--like"
                :class="{ 'is-liked': isLiked }"
                :aria-pressed="isLiked"
                type="button"
                aria-label="좋아요"
                @click="like"
              >
                <span class="act__icon"><AppIcon name="heart" boxed /></span>
                <span v-if="likes !== null">{{ likes }}</span>
              </button>
              <div class="hearts" aria-hidden="true">
                <span
                  v-for="heart in hearts"
                  :key="heart.id"
                  class="heart-fly"
                  :class="{ 'is-mine': heart.isMine }"
                  :style="heart.style"
                  @animationend="removeHeart(heart.id)"
                >{{ heart.emoji }}</span>
              </div>
            </div>
          </div>
          <button v-if="item.products.length > 0" class="product-pill" type="button" @click="togglePanel">
            <span class="product-pill__thumb">
              <ProductThumb :product="mainProduct" :size="120" />
            </span>
            <span class="product-pill__info">
              <span class="product-pill__name">{{ mainProduct.name }}</span>
              <span class="product-pill__price">
                <ProductPrice :product="mainProduct" :show-original="false" />
              </span>
            </span>
            <span class="product-pill__more">
              상품 {{ item.products.length }}개
              <AppIcon name="chevR" />
            </span>
          </button>
          <ChatForm
            v-if="isLive"
            :placeholder="chat?.status"
            :can-send="chat?.canSend"
            :send="sendMessage"
          />
        </div>
        <button
          v-if="replay.isAvailable"
          ref="playbackButton"
          class="stage__playback"
          type="button"
          :aria-label="replay.isPaused ? '재생' : '일시정지'"
          @click="togglePlayback"
        >
          <AppIcon :name="replay.isPaused ? 'play' : 'pause'" />
        </button>
      </section>

      <div class="sheet-dim" :class="{ 'is-open': isSheetOpen }" @click="closeSheet" />
      <BroadcastPanel
        v-model:tab="tab"
        :item="item"
        :is-open="isSheetOpen"
        @close="closeSheet"
      />
    </div>
</template>
