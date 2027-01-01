<script setup>
import { computed, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppIcon from '../../../shared/components/AppIcon.vue'
import { useEventListener } from '../../../shared/hooks/useEventListener'
import { queryText } from '../../../shared/query'
import { recordSearch } from '../api/catalog'
import { catalogState, keywords, loadKeywords } from '../data/broadcastCatalog'

loadKeywords()

const route = useRoute()
const router = useRouter()
const input = useTemplateRef('input')
const text = ref('')
const keyword = computed(() => text.value.trim())
const isPanelOpen = ref(false)
const isExpanded = defineModel('expanded', { type: Boolean, default: false })

watch(() => route.fullPath, () => {
  text.value = route.name === 'search' ? queryText(route.query.q) : ''
  isPanelOpen.value = false
  isExpanded.value = false
}, { immediate: true })

watch(isExpanded, (value) => {
  if (value) input.value.focus()
  else isPanelOpen.value = false
}, { flush: 'post' })

function search(query) {
  const q = query.trim()
  isPanelOpen.value = false
  if (!q) return
  // 기록 요청과 검색 화면 이동은 서로 기다리지 않는다.
  void recordSearch(q).catch(() => {})
  text.value = q
  input.value.blur()
  isExpanded.value = false
  const isSame = route.name === 'search' && queryText(route.query.q) === q
  // 같은 검색어도 다시 조회할 수 있도록 이동을 강제한다.
  router.push({
    name: 'search',
    query: isSame ? route.query : { q },
    hash: isSame ? route.hash : undefined,
    replace: isSame,
    force: isSame,
  })
}

useEventListener(() => document, 'click', ({ target }) => {
  if (!target.closest('.search, .icon-btn--search')) isPanelOpen.value = false
})
useEventListener(() => document, 'keydown', ({ key }) => {
  if (key === 'Escape') isPanelOpen.value = false
})
</script>

<template>
  <form class="search" role="search" autocomplete="off" @submit.prevent="search(text)">
    <input
      ref="input"
      v-model="text"
      name="q"
      type="search"
      placeholder="상품명 또는 방송 제목"
      aria-label="상품·방송 검색어"
      maxlength="80"
      @focus="isPanelOpen = true"
      @input="isPanelOpen = true"
    />
    <button type="submit" class="search__btn" aria-label="검색">
      <AppIcon name="search" boxed />
    </button>
    <div v-if="isPanelOpen" class="search__panel">
      <template v-if="keyword">
        <p class="sp__label">상품·방송 검색</p>
        <p class="sp__empty">Enter를 누르면 ‘{{ keyword }}’ 검색 결과를 표시해요.</p>
      </template>
      <template v-else>
        <p class="sp__label">인기 검색어</p>
        <p v-if="catalogState.keywords.isLoading" class="sp__empty">불러오는 중이에요.</p>
        <p v-else-if="catalogState.keywords.error" class="sp__empty">{{ catalogState.keywords.error }}</p>
        <p v-else-if="!keywords.length" class="sp__empty">인기 검색어가 없어요.</p>
        <div v-else class="sp__kw">
          <button v-for="item in keywords" :key="item" type="button" @click="search(item)">
            {{ item }}
          </button>
        </div>
      </template>
    </div>
  </form>
</template>
