<script setup>
import { currentUser, isRestoringSession, signOut } from '../state/session.js'
</script>

<template>
  <span v-if="isRestoringSession" role="status">로그인 확인 중…</span>
  <template v-else-if="currentUser">
    <span class="account-name" role="status">{{ currentUser.login_id }}님</span>
    <button class="button button--coral" type="button" @click="signOut">로그아웃</button>
  </template>
  <template v-else>
    <RouterLink class="header-login" to="/login">로그인</RouterLink>
    <RouterLink class="button button--coral" to="/signup">회원가입</RouterLink>
  </template>
</template>

<style scoped>
.account-name {
  max-width: 12ch;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
