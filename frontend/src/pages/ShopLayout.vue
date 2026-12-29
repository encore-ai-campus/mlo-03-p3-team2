<script setup>
import { onMounted, ref, useTemplateRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useSession } from '../features/auth/hooks/useSession'
import { useShop } from '../features/live/hooks/useShop'
import SearchBox from '../features/live/components/SearchBox.vue'
import AppFooter from '../shared/components/AppFooter.vue'
import AppIcon from '../shared/components/AppIcon.vue'
import AppLogo from '../shared/components/AppLogo.vue'
import { useEventListener } from '../shared/hooks/useEventListener'

const MENU = [
  { id: '', name: '홈' },
  { id: 'live', name: '라이브' },
  { id: 'clip', name: '숏클립' },
  { id: 'replay', name: '다시보기' },
]
const HOME_SECTIONS = ['live', 'clip', 'replay'] // 홈에 표시되는 순서

const route = useRoute()
const { user, logout } = useSession()
const { openMemberCart } = useShop()
const header = useTemplateRef('header')
const activeId = ref(null)
const isScrolled = ref(false)
const isSearchExpanded = ref(false)

// 헤더 바로 아래에 보이는 홈 구역의 메뉴를 강조한다.
function syncScroll() {
  isScrolled.value = window.scrollY > 4
  if (route.name !== 'home') {
    activeId.value = null
    return
  }
  const line = header.value.offsetHeight + 8
  activeId.value = HOME_SECTIONS.findLast((id) => (
    document.getElementById(id)?.getBoundingClientRect().top <= line
  )) ?? ''
}

onMounted(syncScroll)
watch(() => route.fullPath, syncScroll, { flush: 'post' })
useEventListener(() => window, 'scroll', syncScroll, { passive: true })
</script>

<template>
  <header
    ref="header"
    class="header"
    :class="{ 'is-scrolled': isScrolled, 'is-search': isSearchExpanded }"
  >
    <div class="header__inner container">
      <AppLogo />
      <nav class="gnb" aria-label="주요 메뉴">
        <RouterLink
          v-for="{ id, name } in MENU"
          :key="id"
          :to="id ? `/#${id}` : '/'"
          :class="{ 'is-active': activeId === id }"
          :aria-current="activeId === id ? 'location' : undefined"
        >
          {{ name }}
        </RouterLink>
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
        <template v-if="user">
          <button type="button" class="icon-btn" aria-label="장바구니" @click="openMemberCart">
            <AppIcon name="bag" boxed />
          </button>
          <RouterLink class="btn-login" to="/orders">주문 내역</RouterLink>
          <button class="btn-login" type="button" @click="logout">{{ user.login_id }}</button>
        </template>
        <template v-else>
          <RouterLink class="btn-login" to="/login">로그인</RouterLink>
          <RouterLink class="btn-login" to="/signup">회원가입</RouterLink>
        </template>
      </div>
    </div>
  </header>
  <main class="app"><RouterView /></main>
  <AppFooter />
</template>
