<script setup>
import { useRouter } from 'vue-router'
import { signup } from '../features/auth/api/auth'
import AuthForm from '../features/auth/components/AuthForm.vue'
import { LOGIN_ID_FIELD } from '../features/auth/data/validation'
import { isAdminSite } from '../shared/site'

const router = useRouter()
const intro = isAdminSite
  ? '새 관리자 계정의 아이디, 이메일, 비밀번호를 입력해 주세요.'
  : '계정을 만들고 라이브 쇼핑을 즐겨보세요.'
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
  await router.push(isAdminSite ? '/?registered=1' : '/login?registered=1')
}
</script>

<template>
  <AuthForm
    :kicker="isAdminSite ? 'ENSHORA 운영' : 'JOIN ENSHORA'"
    :title="isAdminSite ? '관리자 회원가입' : 'Enshora 시작하기'"
    :intro="intro"
    submit-label="회원가입"
    pending-label="가입 중…"
    :fields="fields"
    :submit="submit"
  >
    <RouterLink v-if="isAdminSite" to="/">관리자 계정으로 돌아가기</RouterLink>
    <template v-else>
      이미 계정이 있으신가요? <RouterLink to="/login">로그인</RouterLink>
    </template>
  </AuthForm>
</template>
