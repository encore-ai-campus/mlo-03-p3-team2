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
      <symbol id="i-pause" viewBox="0 0 24 24"><path d="M9 5v14m6-14v14" stroke-width="2.8" /></symbol>
      <symbol id="i-right" viewBox="0 0 24 24"><path d="M4.5 12h14m-5.5-5.5 5.5 5.5-5.5 5.5" /></symbol>
      <symbol id="i-left" viewBox="0 0 24 24"><path d="M19.5 12h-14m5.5-5.5L5.5 12l5.5 5.5" /></symbol>
      <symbol id="i-chevron" viewBox="0 0 24 24"><path d="m6 9 6 6 6-6" /></symbol>
      <symbol id="i-up" viewBox="0 0 24 24"><path d="m6 15 6-6 6 6" /></symbol>
      <symbol id="i-close" viewBox="0 0 24 24"><path d="m6 6 12 12M6 18 18 6" /></symbol>
      <symbol id="i-bag" viewBox="0 0 24 24"><path d="M5 8h14l1 13H4L5 8Z" /><path d="M9 9V6a3 3 0 0 1 6 0v3" /></symbol>
      <symbol id="i-eye" viewBox="0 0 24 24"><path d="M2 12s3.7-6 10-6 10 6 10 6-3.7 6-10 6S2 12 2 12Z" /><circle cx="12" cy="12" r="2.4" /></symbol>
      <symbol id="i-heart" viewBox="0 0 24 24"><path d="M20.5 8.9c0 4.4-8.5 9.7-8.5 9.7S3.5 13.3 3.5 8.9A4.3 4.3 0 0 1 12 7.5a4.3 4.3 0 0 1 8.5 1.4Z" /></symbol>
      <symbol id="i-chat" viewBox="0 0 24 24"><path d="M5 4.5h14A2 2 0 0 1 21 6.5v9a2 2 0 0 1-2 2H9l-5.8 3v-14A2 2 0 0 1 5 4.5Z" /><path d="M7.5 9h9m-9 4h6" /></symbol>
      <symbol id="i-fridge" viewBox="0 0 24 24"><rect x="5.5" y="3" width="13" height="18" rx="2" /><path d="M5.5 10h13M9 6v1m0 6v3m-1.5 5v1m9-1v1" /></symbol>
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
      <slot />
    </main>

    <footer class="site-footer">
      <div class="container footer-inner">
        <span class="footer-name">Enshora.</span>
        <p>영상과 채팅, 상품 정보는 화면 시연용입니다.</p>
      </div>
    </footer>
  </div>
</template>
