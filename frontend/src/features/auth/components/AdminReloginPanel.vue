<script setup>
import { onBeforeUnmount, ref } from 'vue'
import { needsLogin } from '../hooks/useAdminSession'
import { useSession } from '../hooks/useSession'

const { login } = useSession()
const loginId = ref('')
const password = ref('')
const error = ref('')
const isPending = ref(false)
const request = new AbortController()

onBeforeUnmount(() => request.abort())

async function submit() {
  if (isPending.value) return
  isPending.value = true
  error.value = ''
  try {
    await login({ login_id: loginId.value, password: password.value }, request.signal)
    needsLogin.value = false
  } catch (cause) {
    if (!request.signal.aborted) error.value = cause.message
  } finally {
    isPending.value = false
  }
}
</script>

<template>
  <section class="admin-relogin" role="dialog" aria-labelledby="admin-relogin-title">
    <h2 id="admin-relogin-title">다시 로그인해 주세요</h2>
    <p>로그인이 만료됐지만 송출은 계속되고 있습니다. 송출 종료와 공지 전송은 다시 로그인한 뒤에 할 수 있습니다.</p>
    <form @submit.prevent="submit">
      <label for="admin-relogin-id">아이디</label>
      <input id="admin-relogin-id" v-model="loginId" name="login_id" autocomplete="username" required />
      <label for="admin-relogin-password">비밀번호</label>
      <input id="admin-relogin-password" v-model="password" name="password" type="password" autocomplete="current-password" required />
      <p v-if="error" class="admin-relogin__error" role="alert">{{ error }}</p>
      <button type="submit" :disabled="isPending">{{ isPending ? '로그인 중…' : '로그인' }}</button>
    </form>
  </section>
</template>

<style scoped>
.admin-relogin {
  position: fixed;
  right: 12px;
  bottom: calc(12px + env(safe-area-inset-bottom));
  z-index: 30;
  width: min(340px, calc(100% - 24px));
  max-height: calc(100dvh - 24px - env(safe-area-inset-bottom));
  overflow-y: auto;
  padding: 16px;
  border: 1px solid var(--admin-line);
  border-radius: var(--radius);
  background: #fff;
  box-shadow: 0 8px 24px rgb(0 0 0 / 14%);
}
.admin-relogin h2 { margin-bottom: 6px; font-size: 17px; }
.admin-relogin p { color: var(--text-2); font-size: 13px; }
.admin-relogin form { display: grid; gap: 6px; margin-top: 12px; }
.admin-relogin label { font-size: 13px; font-weight: 650; }
.admin-relogin input, .admin-relogin button { min-height: 36px; padding: 0 10px; border-radius: 10px; }
.admin-relogin input { width: 100%; border: 1px solid var(--line-strong); }
.admin-relogin button { margin-top: 4px; background: var(--brand-strong); color: #fff; font-weight: 680; }
.admin-relogin button:disabled { opacity: .6; cursor: wait; }
.admin-relogin .admin-relogin__error { color: var(--danger); }
</style>
