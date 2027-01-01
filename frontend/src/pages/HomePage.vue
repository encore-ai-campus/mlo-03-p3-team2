<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BroadcastCard from '../features/live/components/BroadcastCard.vue'
import BroadcastSkeleton from '../features/live/components/BroadcastSkeleton.vue'
import HeroCarousel from '../features/live/components/HeroCarousel.vue'
import ScrollRow from '../features/live/components/ScrollRow.vue'
import {
  broadcasts, categories, catalogState, hideLive, loadCategories, loadClips, loadMoreClips,
  loadReplays, loadMoreReplays,
} from '../features/live/data/broadcastCatalog'
import { useLiveBroadcasts } from '../features/live/hooks/useLiveBroadcasts'
import AppIcon from '../shared/components/AppIcon.vue'
import EmptyState from '../shared/components/EmptyState.vue'
import SectionHead from '../shared/components/SectionHead.vue'
import { queryText } from '../shared/query'
import { changeQuery } from '../shared/routeState'

const route = useRoute()
const router = useRouter()
const categoriesReady = categories.length ? undefined : loadCategories()
if (broadcasts.replay.length <= 10) loadReplays()
useLiveBroadcasts()

const categoryCode = computed(() => queryText(route.query.category))
const category = computed({
  get: () => categories.find(item => item.code === categoryCode.value)?.code ?? 'all',
  set: (code) => changeQuery(router, { category: code === 'all' ? null : code }),
})
const categoryArt = import.meta.glob('../assets/categories/*.png', { eager: true, import: 'default' })
const artFor = (code) => categoryArt[`../assets/categories/${code}.png`]
const failedArt = ref([])
const categoryRow = ref(null)

// 직접 진입과 뒤로 가기에도 세로 위치를 유지하며 선택 항목을 보여준다.
watch([category, categoryRow, () => categories.length], () => {
  const row = categoryRow.value?.track
  const selected = row?.querySelector('.is-active')
  if (!selected || row.scrollWidth <= row.clientWidth) return
  const offset = selected.getBoundingClientRect().left - row.getBoundingClientRect().left
  if (offset < 0 || offset + selected.offsetWidth > row.clientWidth) {
    row.scrollLeft += offset - (row.clientWidth - selected.offsetWidth) / 2
  }
}, { flush: 'post' })

const isAll = computed(() => category.value === 'all')
watch(categoryCode, async (code, _, onCleanup) => {
  let isCurrent = true
  onCleanup(() => { isCurrent = false })
  if (code && code !== 'all') await categoriesReady
  if (!isCurrent || route.name !== 'home') return
  loadClips(isAll.value ? undefined : categories.find(item => item.code === category.value)?.id)
}, { immediate: true })
const byCategory = (items) => items.filter((item) => (
  isAll.value || item.category === category.value
))
const lives = computed(() => byCategory(broadcasts.live).sort((a, b) => (
  Number(b.isStudio) - Number(a.isStudio) || b.views - a.views
)))
const replays = computed(() => byCategory(broadcasts.replay))

function handleClipsEnd() {
  if (catalogState.clip.nextAfterId != null && !catalogState.clip.isLoading) {
    loadMoreClips()
  }
}
</script>

<template>
  <HeroCarousel />
  <section :id="hideLive ? null : 'live'" class="section container home-live" :class="{ 'is-hidden': hideLive }">
    <Transition name="slide">
      <div v-if="!hideLive" class="live-slide">
        <div>
          <SectionHead title="지금 라이브 중"><span class="live-dot" /></SectionHead>
        </div>
      </div>
    </Transition>
    <p v-if="catalogState.categories.error" role="alert">{{ catalogState.categories.error }}</p>
    <ScrollRow ref="categoryRow" class="chips" :arrow-top="36" role="group" aria-label="카테고리">
      <button
        v-for="{ code, icon, name } in categories"
        :key="code"
        class="chip"
        :class="{ 'is-active': category === code }"
        type="button"
        :aria-pressed="category === code"
        @click="category = code"
      >
        <span class="chip__art" aria-hidden="true">
          <span v-if="code === 'all'" class="chip__all">ALL</span>
          <img
            v-else-if="artFor(code) && !failedArt.includes(code)"
            :src="artFor(code)"
            alt=""
            @error="failedArt.push(code)"
          />
          <span v-else>{{ icon }}</span>
        </span>
        {{ name }}
      </button>
      <template v-if="!categories.length && !catalogState.categories.error">
        <span v-for="index in 11" :key="index" class="chip" aria-hidden="true">
          <span class="chip__art skeleton-box" />
          <span class="skeleton-line" />
        </span>
      </template>
    </ScrollRow>
    <Transition name="slide">
      <div v-if="!hideLive" class="live-slide">
        <div>
          <p v-if="catalogState.live.error" role="alert">{{ catalogState.live.error }}</p>
          <div v-else-if="(catalogState.live.isStarting && lives.length) || !catalogState.live.isReady" class="row__track">
            <BroadcastSkeleton type="live" />
          </div>
          <EmptyState v-else-if="!lives.length" icon="📺" title="지금 진행 중인 라이브가 없어요"
            :description="isAll ? '새 방송이 시작되면 여기에서 볼 수 있어요.' : '다른 카테고리도 확인해 보세요.'" />
          <Transition name="live-cards">
            <ScrollRow v-if="!catalogState.live.isStarting && lives.length" :arrow-top="202" :reset-key="category">
              <BroadcastCard v-for="item in lives" :key="item.id" :item="item" />
            </ScrollRow>
          </Transition>
        </div>
      </div>
    </Transition>
  </section>
  <section id="clip" class="section container">
    <SectionHead title="숏클립" description="짧게 보고 바로 쇼핑하세요" />
    <p v-if="catalogState.clip.error" role="alert">{{ catalogState.clip.error }}</p>
    <div v-else-if="catalogState.clip.isLoading && !broadcasts.clip.length" class="row__track">
      <BroadcastSkeleton type="clip" />
    </div>
    <EmptyState v-else-if="!broadcasts.clip.length" icon="📺" title="등록된 숏클립이 없어요" :description="isAll ? '새 영상이 등록되면 여기에서 볼 수 있어요.' : '다른 카테고리도 확인해 보세요.'" />
    <ScrollRow v-if="broadcasts.clip.length" :arrow-top="160" :reset-key="category" @reach-end="handleClipsEnd">
      <BroadcastCard v-for="item in broadcasts.clip" :key="item.id" :item="item" />
    </ScrollRow>
  </section>
  <section id="replay" class="section container">
    <SectionHead title="다시보기" description="놓친 라이브를 다시 만나보세요" />
    <p v-if="catalogState.replay.error" role="alert">{{ catalogState.replay.error }}</p>
    <div v-else-if="catalogState.replay.isLoading && !broadcasts.replay.length" class="grid">
      <BroadcastSkeleton type="replay" />
    </div>
    <EmptyState v-else-if="!replays.length" icon="📺" title="등록된 다시보기가 없어요" :description="isAll ? '라이브가 끝나면 여기에서 다시 볼 수 있어요.' : '다른 카테고리도 확인해 보세요.'" />
    <div v-if="replays.length" class="grid">
      <BroadcastCard v-for="item in replays" :key="item.id" :item="item" />
    </div>
    <div v-if="catalogState.replay.nextAfterId > 0" class="more-wrap">
      <button
        class="btn-more" type="button"
        :disabled="catalogState.replay.isLoading" @click="loadMoreReplays"
      >더보기<AppIcon name="chevD" /></button>
    </div>
  </section>
</template>
