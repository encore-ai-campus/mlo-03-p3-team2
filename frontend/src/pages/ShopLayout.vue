<script setup>
import { ref } from 'vue'
import { useSession } from '../features/auth/hooks/useSession'
import SearchBox from '../features/live/components/SearchBox.vue'
import AppFooter from '../shared/components/AppFooter.vue'
import AppIcon from '../shared/components/AppIcon.vue'
import AppLogo from '../shared/components/AppLogo.vue'
import { useEventListener } from '../shared/hooks/useEventListener'

const { user, logout } = useSession()
const isScrolled = ref(window.scrollY > 4)
const isSearchExpanded = ref(false)

useEventListener(() => window, 'scroll', () => {
  isScrolled.value = window.scrollY > 4
}, { passive: true })
</script>

<template>
  <header class="header" :class="{ 'is-scrolled': isScrolled, 'is-search': isSearchExpanded }">
    <div class="header__inner container">
      <AppLogo />
      <nav class="gnb" aria-label="주요 메뉴">
        <RouterLink to="/" exact-active-class="is-active">홈</RouterLink>
      </nav>
      <SearchBox v-model:expanded="isSearchExpanded" />
      <div class="header__util">
        <button
          class="icon-btn icon-btn--search"
          type="button"
          aria-label="검색 열기"
          @click="isSearchExpanded = !isSearchExpanded"
        >
          <AppIcon name="search" boxed />
        </button>
        <button v-if="user" class="btn-login" type="button" @click="logout">
          {{ user.login_id }}
        </button>
        <RouterLink v-else class="btn-login" to="/login">로그인</RouterLink>
        <RouterLink class="btn-login" to="/signup">회원가입</RouterLink>
      </div>
    </div>
  </header>
  <main class="app"><RouterView /></main>
  <AppFooter />
</template>
