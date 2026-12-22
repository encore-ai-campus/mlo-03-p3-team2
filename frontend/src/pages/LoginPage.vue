<script setup>
import { useRoute, useRouter } from 'vue-router'
import AuthForm from '../features/auth/components/AuthForm.vue'
import { LOGIN_ID_FIELD } from '../features/auth/data/validation'
import { useSession } from '../features/auth/hooks/useSession'

const route = useRoute()
const router = useRouter()
const { login } = useSession()
const notice = 'registered' in route.query ? '회원가입이 완료됐어요. 로그인해 주세요.' : ''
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
  await router.push('/')
}
</script>

<template>
  <AuthForm
    kicker="ENSHORA LIVE COMMERCE"
    title="다시 만났어요"
    intro="로그인하고 오늘의 라이브를 만나보세요."
    submit-label="로그인"
    pending-label="로그인 중…"
    :fields="fields"
    :notice="notice"
    :submit="submit"
  >
    아직 회원이 아니신가요? <RouterLink to="/signup">회원가입</RouterLink>
  </AuthForm>
</template>
