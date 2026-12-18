<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { login } from '../features/auth/api/login.js'
import {
  getRememberedLoginId,
  rememberLoginId,
  startSession,
} from '../features/auth/state/session.js'
import AuthLayout from '../shared/components/AuthLayout.vue'
import { products } from '../features/live/data/liveShop'

const route = useRoute()
const router = useRouter()
const form = reactive({ userId: getRememberedLoginId(), password: '' })
const rememberId = ref(Boolean(form.userId))
const isSubmitting = ref(false)
const attempted = ref(false)
const showPassword = ref(false)
const feedback = ref('')
const purchaseProduct = computed(() => products[route.query.product]?.name ?? '')
const switchTo = computed(() => ({ path: '/signup', query: route.query }))

const errors = computed(() => ({
  userId: form.userId.trim() ? '' : '아이디를 입력해 주세요.',
  password: form.password ? '' : '비밀번호를 입력해 주세요.',
}))

async function submitLogin() {
  if (isSubmitting.value) return
  attempted.value = true
  feedback.value = ''
  if (errors.value.userId || errors.value.password) return

  isSubmitting.value = true
  try {
    const auth = await login({ login_id: form.userId.trim(), password: form.password })
    startSession(auth)
    rememberLoginId(rememberId.value ? form.userId.trim() : '')
    form.password = ''
    await router.replace({ name: 'shows' })
  } catch (error) {
    feedback.value = error instanceof Error ? error.message : '로그인에 실패했습니다.'
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <AuthLayout
    eyebrow="다시 만났어요"
    title="로그인"
    description="로그인하고 라이브와 우리 집 냉장고를 연결해 보세요."
    switch-text="아직 Enshora 회원이 아니신가요?"
    switch-label="회원가입"
    :switch-to="switchTo"
    :purchase-product="purchaseProduct"
  >
    <form class="auth-form" novalidate @submit.prevent="submitLogin">
      <label class="field-label" for="login-id">아이디</label>
      <input
        id="login-id"
        v-model="form.userId"
        :disabled="isSubmitting"
        class="text-input"
        :class="{ invalid: attempted && errors.userId }"
        type="text"
        name="userId"
        autocomplete="username"
        maxlength="50"
        placeholder="아이디를 입력해 주세요"
        required
        @input="feedback = ''"
      />
      <p v-if="attempted && errors.userId" class="field-error">{{ errors.userId }}</p>

      <div class="password-label-row">
        <label class="field-label" for="login-password">비밀번호</label>
        <a class="text-link subdued-link" href="#password-help" @click.prevent="feedback = '비밀번호 찾기는 계정 API 연결 후 제공됩니다.'">비밀번호를 잊으셨나요?</a>
      </div>
      <div class="password-wrap">
        <input
          id="login-password"
          v-model="form.password"
          :disabled="isSubmitting"
          class="text-input"
          :class="{ invalid: attempted && errors.password }"
          :type="showPassword ? 'text' : 'password'"
          name="password"
          autocomplete="current-password"
          maxlength="128"
          placeholder="비밀번호를 입력해 주세요"
          required
          @input="feedback = ''"
        />
        <button class="password-toggle" type="button" :aria-label="showPassword ? '비밀번호 숨기기' : '비밀번호 보기'" @click="showPassword = !showPassword">
          {{ showPassword ? '숨기기' : '보기' }}
        </button>
      </div>
      <p v-if="attempted && errors.password" class="field-error">{{ errors.password }}</p>

      <label class="remember-row">
        <input
          v-model="rememberId"
          type="checkbox"
          :disabled="isSubmitting"
          @change="!rememberId && rememberLoginId('')"
        />
        <span class="custom-check" aria-hidden="true"></span>
        <span>아이디 기억하기</span>
      </label>

      <button
        class="primary-button"
        type="submit"
        :disabled="isSubmitting"
        :aria-busy="isSubmitting"
      >
        {{ isSubmitting ? '로그인 중…' : '로그인' }}
        <span aria-hidden="true">→</span>
      </button>
      <p v-if="feedback" class="form-feedback" role="status">{{ feedback }}</p>
    </form>

    <div class="auth-divider"><span>간편 로그인은 준비 중이에요</span></div>
  </AuthLayout>
</template>
