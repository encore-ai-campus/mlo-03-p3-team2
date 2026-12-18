<script setup>
import { computed, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import AuthLayout from '../shared/components/AuthLayout.vue'
import { products } from '../features/live/data/liveShop'

const route = useRoute()
const form = reactive({ userId: '', password: '' })
const attempted = ref(false)
const showPassword = ref(false)
const feedback = ref('')
const purchaseProduct = computed(() => products[route.query.product]?.name ?? '')
const switchTo = computed(() => ({ path: '/signup', query: route.query }))

const errors = computed(() => ({
  userId: form.userId.trim() ? '' : '아이디를 입력해 주세요.',
  password: form.password ? '' : '비밀번호를 입력해 주세요.',
}))

function submitLogin() {
  attempted.value = true
  feedback.value = ''
  if (errors.value.userId || errors.value.password) return

  feedback.value = '입력 확인이 끝났어요. 실제 로그인을 위해서는 인증 API 연결이 필요합니다.'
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
        class="text-input"
        :class="{ invalid: attempted && errors.userId }"
        type="text"
        name="userId"
        autocomplete="username"
        maxlength="20"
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
        <input type="checkbox" />
        <span class="custom-check" aria-hidden="true"></span>
        <span>아이디 기억하기</span>
      </label>

      <button class="primary-button" type="submit">
        로그인
        <span aria-hidden="true">→</span>
      </button>
      <p v-if="feedback" class="form-feedback" role="status">{{ feedback }}</p>
    </form>

    <div class="auth-divider"><span>간편 로그인은 준비 중이에요</span></div>
    <p class="demo-caption">회원가입과 로그인 화면 흐름을 확인하는 프런트엔드 목업입니다.</p>
  </AuthLayout>
</template>
