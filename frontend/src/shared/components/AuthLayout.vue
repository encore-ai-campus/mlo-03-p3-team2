<script setup>
defineProps({
  eyebrow: { type: String, required: true },
  title: { type: String, required: true },
  description: { type: String, required: true },
  switchText: { type: String, required: true },
  switchLabel: { type: String, required: true },
  switchTo: { type: [String, Object], required: true },
  purchaseProduct: { type: String, default: '' },
})
</script>

<template>
  <main class="auth-shell">
    <aside class="story-panel" aria-label="Enshora 쇼핑라이브 소개">
      <div class="story-topline">
        <RouterLink class="brand brand-light" to="/shows" aria-label="Enshora 방송 목록">
          <span class="brand-mark" aria-hidden="true">e</span>
          <span>enshora</span>
        </RouterLink>
        <span class="demo-chip">서비스 미리보기</span>
      </div>

      <section class="story-copy">
        <p class="story-kicker"><span class="sparkle" aria-hidden="true">✳</span> 오늘의 라이브, 오늘의 한 끼</p>
        <h2>라이브의 즐거움부터<br />냉장고 속 한 끼까지</h2>
        <p class="story-description">실시간 방송과 우리 집 재료를 연결해<br />더 알맞은 상품과 레시피를 발견해요.</p>
      </section>

      <article class="live-card" aria-label="샘플 쇼핑라이브 카드">
        <div class="live-scene">
          <div class="scene-toolbar">
            <span class="live-badge"><span class="live-dot"></span> LIVE</span>
            <span class="viewer-pill"><span aria-hidden="true">◉</span> 1,284</span>
          </div>
          <div class="produce-art" aria-hidden="true">
            <span class="produce leaf">🥬</span>
            <span class="produce tomato">🍅</span>
            <span class="produce pasta">🍝</span>
          </div>
          <div class="scene-caption">
            <span class="scene-tag">오늘 저녁 추천</span>
            <strong>토마토 한 바구니로<br />간편한 파스타 만들기</strong>
          </div>
          <div class="scene-progress"><span></span></div>
        </div>
        <div class="live-card-footer">
          <div>
            <p class="live-host">산지직송 마켓 <span>· 샘플 방송</span></p>
            <p class="live-product">완숙 토마토 2kg</p>
          </div>
          <span class="live-price">18,900원</span>
        </div>
        <div class="chat-preview">
          <span class="chat-avatar">온</span>
          <p><strong>오늘의한끼</strong> 색이 정말 신선해 보여요!</p>
          <span class="chat-heart" aria-label="좋아요">♥</span>
        </div>
      </article>

      <div class="story-footnote">
        <span class="footnote-icon" aria-hidden="true">✦</span>
        <span>냉장고 속 재료와 어울리는 라이브 상품을 찾아드려요.</span>
      </div>
    </aside>

    <section class="form-panel">
      <RouterLink class="brand brand-mobile" to="/shows" aria-label="Enshora 방송 목록">
        <span class="brand-mark" aria-hidden="true">e</span>
        <span>enshora</span>
      </RouterLink>

      <div class="form-content">
        <header class="form-heading">
          <p class="eyebrow">{{ eyebrow }}</p>
          <h1>{{ title }}</h1>
          <p class="form-description">{{ description }}</p>
        </header>

        <aside v-if="purchaseProduct" class="purchase-context" aria-label="구매하려는 상품">
          <span>선택한 상품</span>
          <strong>{{ purchaseProduct }}</strong>
          <p>상품 구매 화면 시연을 위해 로그인 또는 회원가입을 안내하고 있어요.</p>
        </aside>

        <slot />

        <p class="account-switch">
          {{ switchText }}
          <RouterLink :to="switchTo">{{ switchLabel }}</RouterLink>
        </p>

        <div class="privacy-note">
          <span class="lock-icon" aria-hidden="true">▣</span>
          <span>화면 시연용입니다. 입력한 계정 정보는 저장하거나 전송하지 않아요.</span>
        </div>
      </div>

      <footer class="form-footer">
        <span>© 2026 Enshora</span>
        <span>쇼핑라이브와 냉장고를 잇다</span>
      </footer>
    </section>
  </main>
</template>
