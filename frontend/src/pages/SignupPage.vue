<script setup>
import { useRouter } from 'vue-router'
import { signup } from '../features/auth/api/auth'
import AuthForm from '../features/auth/components/AuthForm.vue'
import { LOGIN_ID_FIELD } from '../features/auth/data/validation'

const router = useRouter()
const fields = [
  LOGIN_ID_FIELD,
  {
    name: 'email',
    label: '이메일',
    type: 'email',
    autocomplete: 'email',
    maxlength: 254,
    placeholder: 'name@example.com',
    hint: '예: test123@example.com',
  },
  {
    name: 'password',
    label: '비밀번호',
    type: 'password',
    autocomplete: 'new-password',
    minlength: 8,
    maxlength: 128,
    placeholder: '비밀번호를 입력해 주세요',
    hint: '8~128자로 입력해 주세요.',
  },
]

async function submit(values, signal) {
  await signup(values, signal)
  await router.push('/login?registered=1')
}
</script>

<template>
  <AuthForm
    kicker="JOIN ENSHORA"
    title="Enshora 시작하기"
    intro="계정을 만들고 라이브 쇼핑을 즐겨보세요."
    submit-label="회원가입"
    pending-label="가입 중…"
    :fields="fields"
    :submit="submit"
  >
    이미 계정이 있으신가요? <RouterLink to="/login">로그인</RouterLink>
  </AuthForm>
</template>
