<script setup>
import '../../features/auth/styles/auth.css'

defineProps({
  kicker: { type: String, required: true },
  title: { type: String, required: true },
  description: { type: String, required: true },
  switchText: { type: String, required: true },
  switchLabel: { type: String, required: true },
  switchTo: { type: [String, Object], required: true },
  purchaseProduct: { type: String, default: '' },
})
</script>

<template>
  <div class="lo-auth">
    <header class="lo-auth-header">
      <div class="lo-auth-header-inner">
        <RouterLink to="/" class="lo-auth-logo" aria-label="라이브온 홈">
          <span class="lo-auth-logo-mark"><i></i>ON</span>
          <span class="lo-auth-logo-text">라이브온</span>
        </RouterLink>
        <RouterLink class="lo-auth-home" to="/">홈으로</RouterLink>
      </div>
    </header>

    <main class="lo-auth-page">
      <section class="lo-auth-card" aria-labelledby="auth-title">
        <p class="lo-auth-kicker"><span class="lo-auth-live-dot"></span> {{ kicker }}</p>
        <h1 id="auth-title">{{ title }}</h1>
        <p class="lo-auth-intro">{{ description }}</p>

        <aside v-if="purchaseProduct" class="lo-auth-context" aria-label="구매하려는 상품">
          <span>선택한 상품</span>
          <strong>{{ purchaseProduct }}</strong>
        </aside>

        <slot />

        <p class="lo-auth-switch">
          {{ switchText }}
          <RouterLink :to="switchTo">{{ switchLabel }}</RouterLink>
        </p>
      </section>
    </main>
  </div>
</template>
