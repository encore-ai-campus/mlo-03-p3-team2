<script setup>
import AppLogo from './AppLogo.vue'
</script>

<template>
  <footer class="footer">
    <div class="container">
      <div class="footer__top">
        <AppLogo small />
        <ul class="footer__links">
          <li><RouterLink to="/">이용약관</RouterLink></li>
          <li><RouterLink to="/"><b>개인정보처리방침</b></RouterLink></li>
          <li><RouterLink to="/">판매자 센터</RouterLink></li>
          <li><RouterLink to="/">고객센터</RouterLink></li>
        </ul>
      </div>
      <p>Enshora · 라이브 쇼핑</p>
      <p class="footer__note">
        Enshora는 실시간 방송에서 상품을 만나고 구매할 수 있는 라이브 커머스 서비스입니다.
      </p>
    </div>
  </footer>
</template>
