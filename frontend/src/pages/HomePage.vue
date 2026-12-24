<script setup>
import { computed, ref, toRaw } from 'vue'
import BroadcastCard from '../features/live/components/BroadcastCard.vue'
import HeroCarousel from '../features/live/components/HeroCarousel.vue'
import ScrollRow from '../features/live/components/ScrollRow.vue'
import {
  broadcasts, CATEGORIES, loadTempShorts, tempShortsState,
} from '../features/live/data/broadcastCatalog'
import { useLiveBroadcasts } from '../features/live/hooks/useLiveBroadcasts'
import AppIcon from '../shared/components/AppIcon.vue'
import EmptyState from '../shared/components/EmptyState.vue'
import SectionHead from '../shared/components/SectionHead.vue'

loadTempShorts()
useLiveBroadcasts()

const REPLAY_PAGE_SIZE = 10
const category = ref('all')
const replayLimit = ref(REPLAY_PAGE_SIZE)

const byCategory = (items) => (
  items.filter((item) => category.value === 'all' || item.category === category.value)
)
// 스튜디오에서 켠 라이브, 상시 라이브, 목업 순서로 보여 준다.
const rank = (item) => (item.isStudio ? 0 : item.loopVideo ? 1 : 2)
// 시청자 수가 갱신될 때마다 카드 순서가 바뀌지 않도록 원본 값으로 정렬한다.
const lives = computed(() => (
  byCategory(broadcasts.live).sort((a, b) => (
    rank(a) - rank(b) || (a.isStudio ? 0 : toRaw(b).viewers - toRaw(a).viewers)
  ))
))
const replays = computed(() => byCategory(broadcasts.replay))

function selectCategory(id) {
  category.value = id
  replayLimit.value = REPLAY_PAGE_SIZE
}
</script>

<template>
  <HeroCarousel />
  <section id="live" class="section container">
    <SectionHead title="지금 라이브 중"><span class="live-dot" /></SectionHead>
    <div class="chips" role="tablist" aria-label="카테고리">
      <button
        v-for="{ id, icon, name } in CATEGORIES"
        :key="id"
        class="chip"
        :class="{ 'is-active': category === id }"
        type="button"
        role="tab"
        :aria-selected="category === id"
        @click="selectCategory(id)"
      >
        <span>{{ icon }}</span>{{ name }}
      </button>
    </div>
    <ScrollRow :arrow-top="202" :reset-key="category">
      <BroadcastCard v-for="item in lives" :key="item.id" :item="item" />
      <EmptyState
        v-if="!lives.length"
        icon="📺"
        title="지금 이 카테고리의 라이브가 없어요"
        description="다른 카테고리를 선택해 보세요"
      />
    </ScrollRow>
  </section>
  <section id="clip" class="section container">
    <SectionHead title="숏클립" description="짧게 보고 바로 쇼핑하세요" />
    <ScrollRow :arrow-top="160">
      <template v-if="tempShortsState.isLoading && !tempShortsState.isLoaded">
        <article
          v-for="n in broadcasts.clip.length"
          :key="`clip-sk-${n}`"
          class="card card--clip card--skeleton"
          aria-hidden="true"
        >
          <div class="card__thumb skeleton-box" />
          <div class="card__body">
            <div class="skeleton-line skeleton-line--title" />
            <div class="skeleton-line skeleton-line--sub" />
            <div class="skeleton-line skeleton-line--ch" />
          </div>
        </article>
      </template>
      <template v-else>
        <BroadcastCard v-for="item in broadcasts.clip" :key="item.id" :item="item" />
      </template>
    </ScrollRow>
  </section>
  <section id="replay" class="section container">
    <SectionHead title="다시보기" description="놓친 라이브를 다시 만나보세요" />
    <div class="grid">
      <BroadcastCard v-for="item in replays.slice(0, replayLimit)" :key="item.id" :item="item" />
      <EmptyState
        v-if="!replays.length"
        icon="📺"
        title="조건에 맞는 방송이 없어요"
        description="다른 카테고리를 선택해 보세요"
      />
    </div>
    <div class="more-wrap">
      <button
        v-show="replays.length > replayLimit"
        class="btn-more"
        type="button"
        @click="replayLimit += REPLAY_PAGE_SIZE"
      >
        더보기<AppIcon name="chevD" />
      </button>
    </div>
  </section>
</template>
