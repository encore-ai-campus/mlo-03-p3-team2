<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AuthForm from '../features/auth/components/AuthForm.vue'
import { LOGIN_ID_FIELD } from '../features/auth/data/validation'
import { useSession } from '../features/auth/hooks/useSession'
import { queryText } from '../shared/query'
import { queryLocation } from '../shared/routeState'
import { isAdminSite } from '../shared/site'

const route = useRoute()
const router = useRouter()
const { login } = useSession()
const shouldReopenCart = computed(() => !isAdminSite && queryText(route.query.cart) === '1')
const notice = computed(() => {
  if ('registered' in route.query) return '회원가입이 완료됐어요. 로그인해 주세요.'
  if (shouldReopenCart.value) return '장바구니를 확인하려면 로그인해 주세요.'
  if (route.query.returnTo === '/orders' && !isAdminSite) return '결제내역을 보려면 로그인해 주세요.'
  return returnPath() ? '상품을 담으려면 로그인해 주세요.' : ''
})
const errorNotice = computed(() => isAdminSite && route.query.unavailable === '1'
  ? '관리자 권한을 확인할 수 없습니다. 잠시 후 다시 로그인해 주세요.'
  : '')
const intro = isAdminSite
  ? '관리자 계정의 아이디와 비밀번호를 입력해 주세요.'
  : '로그인하고 오늘의 라이브를 만나보세요.'
const fields = [
  LOGIN_ID_FIELD,
  {
    name: 'password',
    label: '비밀번호',
    type: 'password',
    autocomplete: 'current-password',
    minlength: 1,
    maxlength: 128,
    placeholder: '비밀번호를 입력해 주세요',
    hint: '가입할 때 설정한 비밀번호를 입력해 주세요.',
  },
]

function returnPath() {
  const path = route.query.returnTo
  if (isAdminSite || typeof path !== 'string') return null
  if (path === '/orders' || /^\/products\/\d+(?:[?#]|$)/.test(path)) return path
  if (/^\/live\/[\w-]+(?:[?#]|$)/.test(path)) return path
  if (shouldReopenCart.value && /^\/(?:search)?(?:[?#]|$)/.test(path)) return path
  return null
}

async function submit(values, signal) {
  await login(values, signal)
  const reopenCart = shouldReopenCart.value
  const target = returnPath() ?? '/'
  if (reopenCart) {
    await router.replace(queryLocation(router.resolve(target), { cart: '1' }))
  } else if (!isAdminSite && window.history.state?.back === target) {
    router.back()
  } else {
    await router.replace(target)
  }
}
</script>

<template>
  <AuthForm
    :kicker="isAdminSite ? 'ENSHORA 운영' : 'ENSHORA LIVE COMMERCE'"
    :title="isAdminSite ? '관리자 로그인' : '다시 만났어요'"
    :intro="intro"
    submit-label="로그인"
    pending-label="로그인 중…"
    :fields="fields"
    :notice="notice"
    :error-notice="errorNotice"
    :submit="submit"
  >
    <RouterLink v-if="isAdminSite" to="/signup">관리자 회원가입</RouterLink>
    <template v-else>
      아직 회원이 아니신가요? <RouterLink to="/signup">회원가입</RouterLink>
    </template>
  </AuthForm>
</template>
