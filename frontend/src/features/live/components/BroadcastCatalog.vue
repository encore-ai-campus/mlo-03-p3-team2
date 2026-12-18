<script setup>
import { computed, ref } from 'vue'
import { broadcasts } from '../data/broadcasts'
import '../styles/live-shop.css'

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

function scrollToBroadcasts() {
  document.getElementById('broadcasts')?.scrollIntoView({ behavior: 'smooth' })
}
</script>

<template>
  <div class="shop-page">
    <svg class="icon-bank" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">
      <symbol id="mark" viewBox="0 0 32 32">
        <rect width="32" height="32" rx="8" fill="#fb7b63" />
        <path d="M8.5 21.4c6.8.8 12.1-2.9 14.1-9.7-6.9-.8-12.2 2.9-14.1 9.7Z" fill="#18241e" />
        <path d="M10 23.8 23.3 9" stroke="#18241e" stroke-width="1.6" stroke-linecap="round" />
        <path d="M10.9 15.6a3.1 3.1 0 0 1 2.2-5.2" fill="none" stroke="#18241e" stroke-width="1.6" stroke-linecap="round" />
      </symbol>
      <symbol id="i-play" viewBox="0 0 24 24"><path fill="currentColor" stroke="none" d="M7 4.9a1 1 0 0 1 1.5-.86l11 7.1a1 1 0 0 1 0 1.72l-11 7.1A1 1 0 0 1 7 19.1Z" /></symbol>
      <symbol id="i-right" viewBox="0 0 24 24"><path d="M4.5 12h14m-5.5-5.5 5.5 5.5-5.5 5.5" /></symbol>
    </svg>

    <a class="skip-link" href="#main">본문 바로가기</a>

    <header class="site-header">
      <div class="container header-inner">
        <div class="header-brand">
          <RouterLink class="brand" to="/shows" aria-label="Enshora 방송 목록">
            <svg class="brand-mark" aria-hidden="true"><use href="#mark" /></svg>
            <span>Enshora.</span>
          </RouterLink>
          <span class="header-location">라이브 쇼핑</span>
        </div>
        <nav class="header-auth" aria-label="계정 메뉴">
          <RouterLink class="header-login" to="/login">로그인</RouterLink>
          <RouterLink class="button button--coral" to="/signup">회원가입</RouterLink>
        </nav>
      </div>
    </header>

    <main class="container" id="main" tabindex="-1">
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
          <button class="button button--coral" type="button" @click="scrollToBroadcasts">
            <svg class="od-icon" aria-hidden="true"><use href="#i-play" /></svg>
            방송 둘러보기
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
              <h3>{{ broadcast.title }}</h3>
              <p class="card-summary">{{ broadcast.summary }}</p>
              <span class="card-arrow" aria-hidden="true">
                <svg class="od-icon"><use href="#i-right" /></svg>
              </span>
            </div>
          </article>
        </div>

        <p v-else class="catalog-empty">이 유형의 방송이 없어요. 전체 방송을 둘러보세요.</p>
      </section>
    </main>

    <footer class="site-footer">
      <div class="container footer-inner">
        <span class="footer-name">Enshora.</span>
        <p>방송과 상품 정보는 시연용입니다.</p>
      </div>
    </footer>
  </div>
</template>
