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
        이 사이트는 Vue로 만든 라이브 커머스 학습용 데모입니다. 방송·상품·가격 정보는 모두 가상의
        데이터입니다.
      </p>
    </div>
  </footer>
</template>
