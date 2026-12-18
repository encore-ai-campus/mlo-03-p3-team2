<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { signup } from '../features/auth/api/signup.js'
import AuthLayout from '../shared/components/AuthLayout.vue'
import { products } from '../features/live/data/liveShop'

const route = useRoute()
const form = reactive({ userId: '', email: '', password: '', passwordConfirm: '' })
const attempted = ref(false)
const showPassword = ref(false)
const showPasswordConfirm = ref(false)
const feedback = ref('')
const purchaseProduct = computed(() => products[route.query.product]?.name ?? '')
const switchTo = computed(() => ({ path: '/login', query: route.query }))
const isSubmitting = ref(false)

const errors = computed(() => {
  const idPattern = /^[a-zA-Z0-9_-]{4,20}$/
  const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

  return {
    userId: !form.userId.trim()
      ? '아이디를 입력해 주세요.'
      : idPattern.test(form.userId.trim())
        ? ''
        : '아이디는 영문, 숫자, _ 또는 -를 사용해 4~20자로 입력해 주세요.',
    email: !form.email.trim()
      ? '이메일을 입력해 주세요.'
      : emailPattern.test(form.email.trim())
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
  }
})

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
    attempted.value = false
    feedback.value = '회원가입이 완료되었습니다.'
  } catch (error) {
    feedback.value = error.message
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <AuthLayout
    eyebrow="Enshora와 함께 시작해요"
    title="회원가입"
    description="가입하고 라이브 상품과 냉장고 맞춤 추천을 만나보세요."
    switch-text="이미 계정이 있으신가요?"
    switch-label="로그인"
    :switch-to="switchTo"
    :purchase-product="purchaseProduct"
  >
    <form class="auth-form signup-form" novalidate @submit.prevent="submitSignup">
      <label class="field-label" for="signup-id">아이디</label>
      <input
        id="signup-id"
        v-model="form.userId"
        :disabled="isSubmitting"
        class="text-input"
        :class="{ invalid: attempted && errors.userId }"
        type="text"
        name="userId"
        autocomplete="username"
        minlength="4"
        maxlength="20"
        placeholder="영문·숫자 조합 4~20자"
        required
        @input="feedback = ''"
      />
      <p v-if="attempted && errors.userId" class="field-error">{{ errors.userId }}</p>

      <label class="field-label" for="signup-email">이메일</label>
      <input
        id="signup-email"
        v-model="form.email"
        :disabled="isSubmitting"
        class="text-input"
        :class="{ invalid: attempted && errors.email }"
        type="email"
        name="email"
        autocomplete="email"
        maxlength="254"
        placeholder="name@example.com"
        required
        @input="feedback = ''"
      />
      <p v-if="attempted && errors.email" class="field-error">{{ errors.email }}</p>

      <label class="field-label" for="signup-password">비밀번호</label>
      <div class="password-wrap">
        <input
          id="signup-password"
          v-model="form.password"
          :disabled="isSubmitting"
          class="text-input"
          :class="{ invalid: attempted && errors.password }"
          :type="showPassword ? 'text' : 'password'"
          name="password"
          autocomplete="new-password"
          minlength="8"
          maxlength="128"
          placeholder="8자 이상 입력해 주세요"
          required
          @input="feedback = ''"
        />
        <button class="password-toggle" type="button" :aria-label="showPassword ? '비밀번호 숨기기' : '비밀번호 보기'" @click="showPassword = !showPassword">
          {{ showPassword ? '숨기기' : '보기' }}
        </button>
      </div>
      <p v-if="attempted && errors.password" class="field-error">{{ errors.password }}</p>

      <label class="field-label" for="signup-password-confirm">비밀번호 확인</label>
      <div class="password-wrap">
        <input
          id="signup-password-confirm"
          v-model="form.passwordConfirm"
          :disabled="isSubmitting"
          class="text-input"
          :class="{ invalid: attempted && errors.passwordConfirm }"
          :type="showPasswordConfirm ? 'text' : 'password'"
          name="passwordConfirm"
          autocomplete="new-password"
          minlength="8"
          maxlength="128"
          placeholder="비밀번호를 다시 입력해 주세요"
          required
          @input="feedback = ''"
        />
        <button class="password-toggle" type="button" :aria-label="showPasswordConfirm ? '비밀번호 숨기기' : '비밀번호 보기'" @click="showPasswordConfirm = !showPasswordConfirm">
          {{ showPasswordConfirm ? '숨기기' : '보기' }}
        </button>
      </div>
      <p v-if="attempted && errors.passwordConfirm" class="field-error">{{ errors.passwordConfirm }}</p>

      <button
        class="primary-button"
        type="submit"
        :disabled="isSubmitting"
        :aria-busy="isSubmitting"
      >
        {{ isSubmitting ? '가입 중…' : '회원가입' }}
        <span aria-hidden="true">→</span>
      </button>
      <p v-if="feedback" class="form-feedback" role="status">{{ feedback }}</p>
    </form>
  </AuthLayout>
</template>
