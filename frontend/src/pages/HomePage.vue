<script setup>
import { computed, onMounted, ref, toRaw } from 'vue'
import { fetchProducts } from '../features/live/api/catalog'
import BroadcastCard from '../features/live/components/BroadcastCard.vue'
import CouponCard from '../features/live/components/CouponCard.vue'
import HeroCarousel from '../features/live/components/HeroCarousel.vue'
import ProductGrid from '../features/live/components/ProductGrid.vue'
import ScheduleCard from '../features/live/components/ScheduleCard.vue'
import ScrollRow from '../features/live/components/ScrollRow.vue'
import { broadcasts, CATEGORIES, COUPONS } from '../features/live/data/broadcastCatalog'
import { useProducts } from '../features/live/hooks/useProducts'
import AppIcon from '../shared/components/AppIcon.vue'
import EmptyState from '../shared/components/EmptyState.vue'
import SectionHead from '../shared/components/SectionHead.vue'

const REPLAY_PAGE_SIZE = 10
const { products, loadProducts } = useProducts()
const category = ref('all')
const replayLimit = ref(REPLAY_PAGE_SIZE)

const byCategory = (items) => (
  items.filter((item) => category.value === 'all' || item.category === category.value)
)
// 시청자 수가 갱신될 때마다 카드 순서가 바뀌지 않도록 원본 값으로 정렬한다.
const lives = computed(() => (
  byCategory(broadcasts.live).sort((a, b) => toRaw(b).viewers - toRaw(a).viewers)
))
const replays = computed(() => byCategory(broadcasts.replay))

function selectCategory(id) {
  category.value = id
  replayLimit.value = REPLAY_PAGE_SIZE
}

onMounted(() => loadProducts(fetchProducts))
</script>

<template>
  <HeroCarousel />
  <section class="section container">
    <SectionHead title="Enshora 상품" description="백엔드 DB에서 불러온 상품" />
    <ProductGrid :products="products" />
  </section>
  <section class="section container">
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
  <section class="section container">
    <SectionHead
      title="라이브 혜택"
      description="라이브에서만 쓸 수 있는 쿠폰을 먼저 받아두세요"
    />
    <div class="coupons">
      <CouponCard v-for="coupon in COUPONS" :key="coupon.id" :coupon="coupon" />
    </div>
  </section>
  <section class="section section--soft">
    <div class="container">
      <SectionHead
        title="라이브 예고"
        description="알림을 신청하면 방송 시작 전에 알려드려요"
      />
      <ScrollRow :arrow-top="103">
        <ScheduleCard v-for="item in broadcasts.upcoming.slice(0, 8)" :key="item.id" :item="item" />
      </ScrollRow>
    </div>
  </section>
  <section class="section container">
    <SectionHead title="숏클립" description="짧게 보고 바로 쇼핑하세요" />
    <ScrollRow :arrow-top="160">
      <BroadcastCard v-for="item in broadcasts.clip" :key="item.id" :item="item" />
    </ScrollRow>
  </section>
  <section class="section container">
    <SectionHead title="다시보기" description="놓친 라이브도 혜택 그대로" />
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
