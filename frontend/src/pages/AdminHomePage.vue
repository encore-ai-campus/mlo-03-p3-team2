<script setup>
import { useRouter } from 'vue-router'
import { useSession } from '../features/auth/hooks/useSession'
import AppLogo from '../shared/components/AppLogo.vue'

const router = useRouter()
const { user, logout } = useSession()

function signOut() {
  logout()
  router.replace('/login')
}
</script>

<template>
  <header class="header">
    <div class="header__inner container auth-header-inner">
      <AppLogo />
      <button class="btn-login" type="button" @click="signOut">로그아웃</button>
    </div>
  </header>

  <main class="auth-page">
    <section v-if="user" class="auth-card" aria-labelledby="admin-title">
      <h1 id="admin-title">관리자 계정</h1>
      <p class="auth-intro">{{ user.login_id }} 님으로 로그인했어요.</p>
      <p class="auth-switch"><RouterLink to="/studio">라이브 송출하기</RouterLink></p>
      <p class="auth-switch"><RouterLink to="/signup">관리자 회원가입</RouterLink></p>
    </section>
  </main>
</template>
