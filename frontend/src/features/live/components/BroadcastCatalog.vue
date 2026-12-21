<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { broadcasts } from '../data/broadcasts'
import ProductSearch from './ProductSearch.vue'
import ShopShell from './ShopShell.vue'
import '../styles/live-shop.css'

const router = useRouter()
const filter = ref('all')
const filters = [
  { id: 'all', label: '전체' },
  { id: 'live', label: '라이브' },
  { id: 'replay', label: '다시보기' },
]

const visibleBroadcasts = computed(() => (
  filter.value === 'all'
    ? broadcasts
    : broadcasts.filter((broadcast) => broadcast.kind === filter.value)
))

function openLive() {
  router.push({ name: 'live', params: { id: broadcasts[0].routeId } })
}
</script>

<template>
  <ShopShell>
      <section class="hero inverse" aria-labelledby="hero-title">
        <div class="hero-copy">
          <div class="hero-kicker od-row">
            <span class="status status--live">LIVE</span>
            <span>시장 한 바퀴</span>
          </div>
          <h1 id="hero-title">
            <span>오늘의 장보기,</span>
            <span>라이브로<span class="hero-period">.</span></span>
          </h1>
          <p>제철 토마토 고르는 법부터 오늘 저녁에 해 먹을 요리까지, 장을 보며 함께 이야기해요.</p>
          <button class="button button--coral" type="button" @click="openLive">
            <svg class="od-icon" aria-hidden="true"><use href="#i-play" /></svg>
            라이브 보기
          </button>
        </div>
        <figure class="hero-media">
          <img
            :src="broadcasts[0].image"
            width="1440"
            height="960"
            fetchpriority="high"
            :alt="broadcasts[0].imageAlt"
          />
          <figcaption class="hero-caption">오늘 시장에서 만난 방울토마토</figcaption>
        </figure>
      </section>

      <section id="broadcasts" class="catalog-section" aria-labelledby="catalog-title">
        <ProductSearch />
        <div class="catalog-heading">
          <div>
            <h2 id="catalog-title">방송 둘러보기</h2>
            <p class="catalog-count" role="status">{{ visibleBroadcasts.length }}개 방송</p>
          </div>
          <div class="filters" role="group" aria-label="방송 유형">
            <button
              v-for="item in filters"
              :key="item.id"
              class="filter"
              type="button"
              :aria-pressed="filter === item.id"
              @click="filter = item.id"
            >
              {{ item.label }}
            </button>
          </div>
        </div>

        <div v-if="visibleBroadcasts.length" class="broadcast-grid od-grid">
          <article
            v-for="broadcast in visibleBroadcasts"
            :key="broadcast.id"
            class="broadcast-card od-tile"
          >
            <div class="card-media">
              <img
                class="od-media od-media-cover"
                :src="broadcast.image"
                width="1440"
                height="960"
                loading="lazy"
                :alt="broadcast.imageAlt"
              />
              <span class="status" :class="{
                'status--live': broadcast.kind === 'live',
                'status--past': broadcast.id === 'kitchen',
              }">
                {{ broadcast.status }}
              </span>
              <span v-if="broadcast.runtime" class="runtime">{{ broadcast.runtime }}</span>
            </div>
            <div class="card-body">
              <p class="entry-category">{{ broadcast.category }}</p>
              <h3>
                <RouterLink class="card-link" :to="{ name: 'live', params: { id: broadcast.routeId } }">
                  {{ broadcast.title }}
                </RouterLink>
              </h3>
              <p class="card-summary">{{ broadcast.summary }}</p>
              <span class="card-arrow" aria-hidden="true">
                <svg class="od-icon"><use href="#i-right" /></svg>
              </span>
            </div>
          </article>
        </div>

        <p v-else class="catalog-empty">이 유형의 방송이 없어요. 전체 방송을 둘러보세요.</p>
      </section>
  </ShopShell>
</template>
