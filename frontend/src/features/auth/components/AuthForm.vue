<script setup>
import { onUnmounted, ref, useTemplateRef, watch } from 'vue'
import AppLogo from '../../../shared/components/AppLogo.vue'
import { validationMessage } from '../data/validation'

const props = defineProps({
  kicker: { type: String, required: true },
  title: { type: String, required: true },
  intro: { type: String, required: true },
  fields: { type: Array, required: true },
  submitLabel: { type: String, required: true },
  pendingLabel: { type: String, required: true },
  notice: { type: String, default: '' },
  errorNotice: { type: String, default: '' },
  submit: { type: Function, required: true },
})

const form = useTemplateRef('form')
const message = ref('')
const isSuccess = ref(false)
const isPending = ref(false)
const invalidName = ref('')
const request = new AbortController()

watch(() => [props.notice, props.errorNotice], ([notice, errorNotice]) => {
  message.value = errorNotice || notice
  isSuccess.value = Boolean(notice && !errorNotice)
}, { immediate: true })

// 화면을 떠난 뒤 도착한 응답이 로그인 상태나 주소를 바꾸지 않게 한다.
onUnmounted(() => request.abort())

function handleInput({ target }) {
  if (target.name === invalidName.value && target.checkValidity()) invalidName.value = ''
  if (!isSuccess.value && !invalidName.value) message.value = ''
}

function validate() {
  const input = [...form.value.querySelectorAll('input')].find((item) => !item.checkValidity())
  invalidName.value = input?.name ?? ''
  if (!input) return true
  message.value = validationMessage(input.name, input.validity)
  input.focus()
  return false
}

async function handleSubmit() {
  message.value = ''
  isSuccess.value = false
  if (isPending.value || !validate()) return

  const values = Object.fromEntries(new FormData(form.value))
  isPending.value = true
  try {
    await props.submit(values, request.signal)
  } catch (error) {
    message.value = error.message
  } finally {
    isPending.value = false
  }
}
</script>

<template>
  <header class="header">
    <div class="header__inner container auth-header-inner">
      <AppLogo />
      <RouterLink class="btn-login" to="/">홈으로</RouterLink>
    </div>
  </header>

  <main class="auth-page">
    <section class="auth-card" aria-labelledby="auth-title">
      <p class="auth-kicker"><span class="live-dot" /> {{ kicker }}</p>
      <h1 id="auth-title">{{ title }}</h1>
      <p class="auth-intro">{{ intro }}</p>
      <form
        ref="form"
        class="auth-form"
        novalidate
        @input="handleInput"
        @submit.prevent="handleSubmit"
      >
        <template v-for="{ label, hint, ...attrs } in fields" :key="attrs.name">
          <label class="auth-label" :for="attrs.name">{{ label }}</label>
          <input
            :id="attrs.name"
            class="auth-input"
            v-bind="attrs"
            required
            :aria-describedby="`${attrs.name}-hint`"
            :aria-invalid="invalidName === attrs.name || undefined"
          />
          <small :id="`${attrs.name}-hint`" class="auth-hint">{{ hint }}</small>
        </template>
        <p
          class="auth-message"
          :class="{ 'is-success': isSuccess }"
          role="status"
          aria-live="polite"
        >
          {{ message }}
        </p>
        <button class="auth-submit" type="submit" :disabled="isPending">
          <template v-if="isPending">{{ pendingLabel }}</template>
          <template v-else>{{ submitLabel }} <span aria-hidden="true">→</span></template>
        </button>
      </form>
      <p v-if="$slots.default" class="auth-switch"><slot /></p>
    </section>
  </main>
</template>
