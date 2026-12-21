<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { login } from '../features/auth/api/login.js'
import { getReturnPath } from '../features/auth/routing/returnPath.js'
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
const isRegistered = 'registered' in route.query
const feedback = ref(isRegistered ? '회원가입이 완료됐어요. 로그인해 주세요.' : '')
const isSuccess = ref(isRegistered)
const purchaseProduct = computed(() => products[route.query.product]?.name ?? '')
const switchTo = computed(() => {
  const { registered: _registered, ...query } = route.query
  return { path: '/signup', query }
})

const errors = computed(() => ({
  userId: form.userId.trim() ? '' : '아이디를 입력해 주세요.',
  password: form.password ? '' : '비밀번호를 입력해 주세요.',
}))

function clearFeedback() {
  feedback.value = ''
  isSuccess.value = false
}

async function submitLogin() {
  if (isSubmitting.value) return
  attempted.value = true
  clearFeedback()
  if (errors.value.userId || errors.value.password) return

  isSubmitting.value = true
  try {
    const auth = await login({ login_id: form.userId.trim(), password: form.password })
    startSession(auth)
    rememberLoginId(rememberId.value ? form.userId.trim() : '')
    form.password = ''
    await router.replace(getReturnPath(route.query.returnTo))
  } catch (error) {
    feedback.value = error instanceof Error ? error.message : '로그인에 실패했습니다.'
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <AuthLayout
    kicker="LIVE COMMERCE"
    title="다시 만났어요"
    description="로그인하고 오늘의 라이브를 만나보세요."
    switch-text="아직 회원이 아니신가요?"
    switch-label="회원가입"
    :switch-to="switchTo"
    :purchase-product="purchaseProduct"
  >
    <form class="lo-auth-fields" novalidate @submit.prevent="submitLogin">
      <label class="lo-auth-label" for="login-id">아이디</label>
      <input
        id="login-id"
        v-model="form.userId"
        :disabled="isSubmitting"
        class="lo-auth-input"
        :class="{ 'is-invalid': attempted && errors.userId }"
        type="text"
        name="login_id"
        autocomplete="username"
        maxlength="50"
        placeholder="아이디를 입력해 주세요"
        required
        @input="clearFeedback"
      />
      <p v-if="attempted && errors.userId" class="lo-auth-error">{{ errors.userId }}</p>

      <label class="lo-auth-label" for="login-password">비밀번호</label>
      <div class="lo-auth-input-wrap">
        <input
          id="login-password"
          v-model="form.password"
          :disabled="isSubmitting"
          class="lo-auth-input"
          :class="{ 'is-invalid': attempted && errors.password }"
          :type="showPassword ? 'text' : 'password'"
          name="password"
          autocomplete="current-password"
          maxlength="128"
          placeholder="비밀번호를 입력해 주세요"
          required
          @input="clearFeedback"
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

      <label class="lo-auth-remember">
        <input
          v-model="rememberId"
          type="checkbox"
          :disabled="isSubmitting"
          @change="!rememberId && rememberLoginId('')"
        />
        <span>아이디 기억하기</span>
      </label>

      <p
        class="lo-auth-message"
        :class="{ 'is-success': isSuccess }"
        role="status"
        aria-live="polite"
      >{{ feedback }}</p>
      <button
        class="lo-auth-submit"
        type="submit"
        :disabled="isSubmitting"
        :aria-busy="isSubmitting"
      >
        {{ isSubmitting ? '로그인 중…' : '로그인' }}
        <span aria-hidden="true">→</span>
      </button>
    </form>
  </AuthLayout>
</template>
