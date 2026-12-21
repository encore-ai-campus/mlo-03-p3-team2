<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { signup } from '../features/auth/api/signup.js'
import AuthLayout from '../shared/components/AuthLayout.vue'
import { products } from '../features/live/data/liveShop'

const route = useRoute()
const router = useRouter()
const form = reactive({ userId: '', email: '', password: '', passwordConfirm: '' })
const attempted = ref(false)
const showPassword = ref(false)
const showPasswordConfirm = ref(false)
const feedback = ref('')
const purchaseProduct = computed(() => products[route.query.product]?.name ?? '')
const switchTo = computed(() => ({ path: '/login', query: route.query }))
const isSubmitting = ref(false)

// 백엔드 SignupRequest(app/auth/schemas.py)와 같은 규칙
const ID_PATTERN = /^[a-zA-Z0-9_.-]{3,50}$/
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

const errors = computed(() => ({
  userId: !form.userId.trim()
    ? '아이디를 입력해 주세요.'
    : ID_PATTERN.test(form.userId.trim())
      ? ''
      : '아이디는 영문, 숫자, . _ - 를 사용해 3~50자로 입력해 주세요.',
  email: !form.email.trim()
    ? '이메일을 입력해 주세요.'
    : EMAIL_PATTERN.test(form.email.trim())
      ? ''
      : '올바른 이메일 주소를 입력해 주세요.',
  password: !form.password
    ? '비밀번호를 입력해 주세요.'
    : form.password.length >= 8
      ? ''
      : '비밀번호는 8자 이상으로 입력해 주세요.',
  passwordConfirm: !form.passwordConfirm
    ? '비밀번호를 한 번 더 입력해 주세요.'
    : form.password === form.passwordConfirm
      ? ''
      : '비밀번호가 서로 일치하지 않습니다.',
}))

async function submitSignup() {
  if (isSubmitting.value) return
  attempted.value = true
  feedback.value = ''
  if (Object.values(errors.value).some(Boolean)) return

  isSubmitting.value = true
  try {
    await signup({
      login_id: form.userId.trim(),
      email: form.email.trim(),
      password: form.password,
    })
    form.password = ''
    form.passwordConfirm = ''
    await router.replace({ path: '/login', query: { ...route.query, registered: '1' } })
  } catch (error) {
    feedback.value = error instanceof Error ? error.message : '회원가입에 실패했습니다.'
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <AuthLayout
    kicker="JOIN LIVEON"
    title="라이브온 시작하기"
    description="계정을 만들고 라이브 쇼핑을 즐겨보세요."
    switch-text="이미 계정이 있으신가요?"
    switch-label="로그인"
    :switch-to="switchTo"
    :purchase-product="purchaseProduct"
  >
    <form class="lo-auth-fields" novalidate @submit.prevent="submitSignup">
      <label class="lo-auth-label" for="signup-id">아이디</label>
      <input
        id="signup-id"
        v-model="form.userId"
        :disabled="isSubmitting"
        class="lo-auth-input"
        :class="{ 'is-invalid': attempted && errors.userId }"
        type="text"
        name="login_id"
        autocomplete="username"
        minlength="3"
        maxlength="50"
        placeholder="영문, 숫자, . _ - 사용"
        required
        @input="feedback = ''"
      />
      <p v-if="attempted && errors.userId" class="lo-auth-error">{{ errors.userId }}</p>

      <label class="lo-auth-label" for="signup-email">이메일</label>
      <input
        id="signup-email"
        v-model="form.email"
        :disabled="isSubmitting"
        class="lo-auth-input"
        :class="{ 'is-invalid': attempted && errors.email }"
        type="email"
        name="email"
        autocomplete="email"
        maxlength="254"
        placeholder="name@example.com"
        required
        @input="feedback = ''"
      />
      <p v-if="attempted && errors.email" class="lo-auth-error">{{ errors.email }}</p>

      <label class="lo-auth-label" for="signup-password">비밀번호</label>
      <div class="lo-auth-input-wrap">
        <input
          id="signup-password"
          v-model="form.password"
          :disabled="isSubmitting"
          class="lo-auth-input"
          :class="{ 'is-invalid': attempted && errors.password }"
          :type="showPassword ? 'text' : 'password'"
          name="password"
          autocomplete="new-password"
          minlength="8"
          maxlength="128"
          placeholder="8자 이상 입력해 주세요"
          required
          @input="feedback = ''"
        />
        <button
          class="lo-auth-toggle"
          type="button"
          :aria-label="showPassword ? '비밀번호 숨기기' : '비밀번호 보기'"
          @click="showPassword = !showPassword"
        >
          {{ showPassword ? '숨기기' : '보기' }}
        </button>
      </div>
      <p v-if="attempted && errors.password" class="lo-auth-error">{{ errors.password }}</p>

      <label class="lo-auth-label" for="signup-password-confirm">비밀번호 확인</label>
      <div class="lo-auth-input-wrap">
        <input
          id="signup-password-confirm"
          v-model="form.passwordConfirm"
          :disabled="isSubmitting"
          class="lo-auth-input"
          :class="{ 'is-invalid': attempted && errors.passwordConfirm }"
          :type="showPasswordConfirm ? 'text' : 'password'"
          name="password_confirm"
          autocomplete="new-password"
          minlength="8"
          maxlength="128"
          placeholder="비밀번호를 다시 입력해 주세요"
          required
          @input="feedback = ''"
        />
        <button
          class="lo-auth-toggle"
          type="button"
          :aria-label="showPasswordConfirm ? '비밀번호 숨기기' : '비밀번호 보기'"
          @click="showPasswordConfirm = !showPasswordConfirm"
        >
          {{ showPasswordConfirm ? '숨기기' : '보기' }}
        </button>
      </div>
      <p v-if="attempted && errors.passwordConfirm" class="lo-auth-error">
        {{ errors.passwordConfirm }}
      </p>

      <p class="lo-auth-message" role="status" aria-live="polite">{{ feedback }}</p>
      <button
        class="lo-auth-submit"
        type="submit"
        :disabled="isSubmitting"
        :aria-busy="isSubmitting"
      >
        {{ isSubmitting ? '가입 중…' : '회원가입' }}
        <span aria-hidden="true">→</span>
      </button>
    </form>
  </AuthLayout>
</template>
