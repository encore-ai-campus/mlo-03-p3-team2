<script setup>
import { computed, onUnmounted, ref, useTemplateRef } from 'vue'
import { useRouter } from 'vue-router'
import ChatForm from '../../chat/components/ChatForm.vue'
import ChatMessages from '../../chat/components/ChatMessages.vue'
import { useChatMessages } from '../../chat/hooks/useChatMessages'
import AppIcon from '../../../shared/components/AppIcon.vue'
import { formatCompact, formatDuration, formatNumber } from '../../../shared/format'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { useToast } from '../../../shared/hooks/useToast'
import { broadcasts, channelOf, loadMoreTempShorts } from '../data/broadcastCatalog'
import { playerSound } from '../data/playerSound'
import { useDemoProgress } from '../hooks/useDemoProgress'
import { useLikes } from '../hooks/useLikes'
import { useReplayVideo } from '../hooks/useReplayVideo'
import { useShop } from '../hooks/useShop'
import { useStageSwipe } from '../hooks/useStageSwipe'
import BroadcastMedia from './BroadcastMedia.vue'
import BroadcastPanel from './BroadcastPanel.vue'
import ChannelAvatar from './ChannelAvatar.vue'
import LiveStream from './LiveStream.vue'
import LoopStream from './LoopStream.vue'
import ProductThumb from './ProductThumb.vue'
import StageProgress from './StageProgress.vue'

const DESKTOP_QUERY = '(min-width: 1024px)'
const TOUCH_QUERY = '(hover: none)'
const SEEK_SECONDS = 10
const BADGES = {
  replay: { label: '다시보기', style: 'badge-gray' },
  clip: { label: '숏클립', style: 'badge-gray' },
}
const CHAT_PLACEHOLDERS = {
  replay: '다시보기에서는 채팅을 할 수 없어요',
  clip: '숏클립에서는 채팅을 할 수 없어요',
}

// 방송이 바뀌면 부모가 key로 새로 만들므로 item은 이 컴포넌트가 살아 있는 동안 바뀌지 않는다.
const props = defineProps({ item: { type: Object, required: true } })
const { item } = props
const { type } = item
const isLive = type === 'live'

const router = useRouter()
const { showToast } = useToast()
const { isCartOpen } = useShop()
const channel = computed(() => channelOf(item))
const mainProduct = computed(() => item.products[0])
const siblings = broadcasts[type]
const index = siblings.findIndex(({ id }) => id === item.id)

const close = () => router.push('/')

let isUnmounted = false
onUnmounted(() => { isUnmounted = true })

function go(delta) {
  const next = siblings[index + delta]
  if (next) router.push(`/live/${next.routeId}`)
  else if (type === 'clip' && delta > 0) advanceClip()
  else showToast(delta < 0 ? '첫 번째 방송이에요' : '마지막 방송이에요')
}

// 채팅과 스튜디오 영상은 라이브 방송에서만 연결한다.
const { chat, sendMessage } = isLive ? useChatMessages(item.routeId) : {}
const stream = useTemplateRef('stream')
const viewer = ref({ status: '방송 연결 중', isLive: false, isMuted: playerSound.isMuted })

let isAdvancingClip = false
async function advanceClip() {
  if (isAdvancingClip) return true
  isAdvancingClip = true
  if (index < siblings.length - 1) {
    go(1)
    return true
  }
  const added = await loadMoreTempShorts(10)
  if (!isUnmounted) {
    if (added.length) router.push(`/live/${added[0].routeId}`)
    else if (siblings[0]) router.push(`/live/${siblings[0].routeId}`)
  }
  return true
}

const media = useTemplateRef('media')
const { replay, listeners, ...replayVideo } = useReplayVideo(item, () => media.value?.video, {
  onEnded: advanceClip,
})
const hasDemoProgress = computed(() => (type === 'clip' || type === 'replay') && !replay.isAvailable)
const demo = useDemoProgress(item, {
  isEnabled: () => hasDemoProgress.value,
  onClipEnd: advanceClip,
})
const progress = computed(() => (
  hasDemoProgress.value
    ? { position: demo.position.value, duration: item.sec }
    : { position: replay.position, duration: replay.duration }
))
const seek = (position) => (hasDemoProgress.value ? demo.seek(position) : replayVideo.seek(position))

const badge = computed(() => (
  isLive
    ? { label: viewer.value.status, style: viewer.value.isLive ? 'badge-live' : 'badge-gray' }
    : BADGES[type]
))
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
  if (replay.hasError) return { label: '안내', text: '다시보기 영상을 불러오지 못했어요.' }
  const hasNotice = item.notice && isLive
  return hasNotice ? { label: '공지', text: item.notice } : null
})

const { likes, hearts, like: addLike, removeHeart } = useLikes(item)
const likeButton = useTemplateRef('likeButton')
function like() {
  addLike()
  pop(likeButton.value)
}
function handleDoubleClick({ target }) {
  if (!target.closest('button, input, form, .stage__chat')) like()
}

const panel = useTemplateRef('panel')
const tab = ref('products')
const isSheetOpen = ref(false)
function togglePanel() {
  if (window.matchMedia(DESKTOP_QUERY).matches) {
    tab.value = 'products'
    panel.value.flash()
    return
  }
  isSheetOpen.value = !isSheetOpen.value
  if (isSheetOpen.value) tab.value = 'products'
}
useEventListener(() => window.matchMedia(DESKTOP_QUERY), 'change', () => {
  isSheetOpen.value = false
})

async function share() {
  const url = `${window.location.origin}/live/${item.routeId}`
  try {
    await navigator.clipboard.writeText(url)
    showToast('방송 링크를 복사했어요. 친구에게 공유해 보세요!')
  } catch {
    showToast(url)
  }
}

const { handleWheel, handleTouchStart, handleTouchEnd } = useStageSwipe(go)

function handleEscape() {
  if (isSheetOpen.value) isSheetOpen.value = false
  else close()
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
  <div class="player is-open" role="dialog" aria-modal="true" aria-label="라이브 플레이어">
    <div class="player__bg" :style="{ '--c1': item.theme[0], '--c2': item.theme[1] }" />
    <button class="player__close" type="button" aria-label="플레이어 닫기" @click="close">
      <AppIcon name="close" boxed />
    </button>

    <div class="player__layout">
      <div class="player__nav">
        <button type="button" aria-label="이전 방송" :disabled="index === 0" @click="go(-1)">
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
            v-else-if="isLive"
            ref="stream"
            :broadcast-key="item.routeId"
            @change="viewer = $event"
          />
        </div>
        <div class="stage__shade" />
        <div v-if="replay.isAvailable" class="stage__dim" />

        <div class="stage__top">
          <div class="stage__channel">
            <span><ChannelAvatar :channel="channel" large /></span>
            <div class="stage__channel-text">
              <strong>{{ channel.name }}</strong>
            </div>
          </div>
          <div class="stage__status">
            <span :class="badge.style">{{ badge.label }}</span>
            <span v-if="type === 'replay'" class="stage__meta">
              조회 {{ formatCompact(item.views) }} · {{ item.aired }} 방송 ·
              {{ formatDuration(progress.position) }} / {{ formatDuration(progress.duration) }}
            </span>
            <span v-else-if="type === 'clip'" class="stage__meta">
              <AppIcon name="play" />재생 {{ formatCompact(item.views) }}
            </span>
          </div>
          <StageProgress
            v-if="type === 'replay' || type === 'clip'"
            v-bind="progress"
            @seek="seek"
          />
          <h2 class="stage__title">{{ item.title }}</h2>
          <p v-if="notice" class="stage__notice">
            <b>{{ notice.label }}</b><span>{{ notice.text }}</span>
          </p>
        </div>

        <ChatMessages :messages="chat?.messages" />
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
            type="button"
            aria-label="좋아요"
            @click="like"
          >
            <span class="act__icon"><AppIcon name="heart" boxed /></span>
            <span>{{ formatCompact(likes) }}</span>
          </button>
        </div>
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

        <div class="stage__bottom">
          <button v-if="mainProduct" class="product-pill" type="button" @click="togglePanel">
            <span class="product-pill__thumb">
              <ProductThumb :product="mainProduct" :size="120" />
            </span>
            <span class="product-pill__info">
              <span class="product-pill__name">{{ mainProduct.name }}</span>
              <span class="product-pill__price">
                <b>{{ formatNumber(mainProduct.price) }}원</b>
              </span>
            </span>
            <span class="product-pill__more">
              {{ item.products.length > 1 ? `상품 ${item.products.length}개` : '구매하기' }}
              <AppIcon name="chevR" />
            </span>
          </button>
          <ChatForm
            :placeholder="chat?.status ?? CHAT_PLACEHOLDERS[type]"
            :can-send="chat?.canSend"
            :send="sendMessage"
          />
        </div>
      </section>

      <div class="sheet-dim" :class="{ 'is-open': isSheetOpen }" @click="isSheetOpen = false" />
      <BroadcastPanel
        ref="panel"
        v-model:tab="tab"
        :item="item"
        :is-open="isSheetOpen"
        @close="isSheetOpen = false"
      />
    </div>
  </div>
</template>
