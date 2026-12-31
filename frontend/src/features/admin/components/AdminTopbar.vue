<script setup>
import { useRouter } from 'vue-router'
import { useSession } from '../../auth/hooks/useSession'

defineProps({ active: { type: String, default: 'live' } })
const router = useRouter()
const { user, logout } = useSession()

async function signOut() {
  const failure = await router.replace('/login')
  if (!failure) logout()
}
</script>

<template>
  <header class="admin-topbar">
    <RouterLink class="admin-brand" to="/" aria-label="Enshora 운영 홈">
      <span class="admin-brand__mark">ON</span><span>Enshora 운영</span>
    </RouterLink>
    <nav class="admin-nav" aria-label="관리자 메뉴">
      <RouterLink to="/" :class="{ 'is-active': active === 'live' }">라이브 방송 관리</RouterLink>
      <RouterLink to="/shorts" :class="{ 'is-active': active === 'shorts' }">숏클립 관리</RouterLink>
      <RouterLink to="/replays" :class="{ 'is-active': active === 'replays' }">다시보기 관리</RouterLink>
      <RouterLink to="/products" :class="{ 'is-active': active === 'products' }">상품 등록</RouterLink>
      <RouterLink to="/pipeline" :class="{ 'is-active': active === 'pipeline' }">데이터 처리</RouterLink>
      <RouterLink to="/analytics" :class="{ 'is-active': active === 'analytics' }">대시보드</RouterLink>
      <RouterLink to="/ml" :class="{ 'is-active': active === 'ml' }">ML</RouterLink>
      <RouterLink to="/security" :class="{ 'is-active': active === 'security' }">보안</RouterLink>
    </nav>
    <div class="admin-account">
      <span>{{ user?.login_id }}</span>
      <button class="admin-btn admin-btn--plain" type="button" @click="signOut">로그아웃</button>
    </div>
  </header>
</template>

<style scoped>
.admin-topbar { min-height: 64px; display: flex; align-items: center; gap: 32px; padding: 0 clamp(20px, 4vw, 64px); background: #fff; border-bottom: 1px solid var(--line); }
.admin-brand { display: inline-flex; align-items: center; gap: 8px; white-space: nowrap; font-size: 17px; font-weight: 780; letter-spacing: -.04em; }
.admin-brand__mark { display: inline-grid; width: 34px; height: 25px; place-items: center; border-radius: 8px; background: var(--brand-strong); color: #fff; font-size: 12px; font-weight: 800; letter-spacing: -.03em; }
.admin-nav { display: flex; align-self: stretch; gap: 4px; min-width: 0; overflow-x: auto; }
.admin-nav a { display: inline-flex; align-items: center; padding: 0 16px; color: var(--text-2); font-size: 14px; font-weight: 650; white-space: nowrap; }
.admin-nav a:hover, .admin-nav a.is-active { color: var(--brand-strong); background: var(--brand-tint); }
.admin-account { display: flex; align-items: center; gap: 16px; margin-left: auto; color: var(--text-2); font-size: 13px; white-space: nowrap; }
.admin-btn { min-height: 36px; display: inline-flex; align-items: center; justify-content: center; padding: 0 16px; border: 1px solid var(--line-strong); border-radius: 10px; background: #fff; color: var(--text); font-size: 13px; font-weight: 680; white-space: nowrap; }
.admin-btn:hover:not(:disabled) { border-color: var(--line-strong); background: var(--bg-soft); }
.admin-nav a:focus-visible, .admin-btn:focus-visible { outline: 2px solid var(--brand-strong); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand-strong) 18%, transparent); }
@media (max-width: 980px) {
  .admin-topbar { flex-wrap: wrap; gap: 0 16px; padding: 12px 16px 0; }
  .admin-brand { height: 38px; }
  .admin-account { gap: 8px; }
  .admin-nav { order: 3; width: 100%; height: 45px; overflow-x: auto; }
  .admin-nav a { padding: 0 12px; font-size: 12px; }
}
</style>
