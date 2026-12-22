<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AuthForm from '../features/auth/components/AuthForm.vue'
import { LOGIN_ID_FIELD } from '../features/auth/data/validation'
import { useSession } from '../features/auth/hooks/useSession'
import { isAdminSite } from '../shared/site'

const route = useRoute()
const router = useRouter()
const { login } = useSession()
const notice = computed(() => 'registered' in route.query
  ? '회원가입이 완료됐어요. 로그인해 주세요.'
  : '')
const errorNotice = computed(() => {
  if (!isAdminSite) return ''
  if (route.query.unavailable === '1') {
    return '관리자 권한을 확인할 수 없습니다. 잠시 후 다시 로그인해 주세요.'
  }
  return route.query.next === 'signup' ? '관리자 계정을 추가하려면 로그인해 주세요.' : ''
})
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

async function submit(values, signal) {
  await login(values, signal)
  await router.push(isAdminSite && route.query.next === 'signup' ? '/signup' : '/')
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
    <template v-if="!isAdminSite" #default>
      아직 회원이 아니신가요? <RouterLink to="/signup">회원가입</RouterLink>
    </template>
  </AuthForm>
</template>
