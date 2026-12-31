<script setup>
import { pageNumbers } from '../pageNumbers'

defineProps({
  page: { type: Number, required: true },
  totalPages: { type: Number, required: true },
  label: { type: String, required: true },
})
const emit = defineEmits(['change'])
</script>

<template>
  <nav v-if="totalPages > 1" class="page-nav" :aria-label="label">
    <button type="button" aria-label="이전 페이지" :disabled="page <= 1" @click="emit('change', page - 1)">‹</button>
    <button
      v-for="number in pageNumbers(page, totalPages)"
      :key="number"
      type="button"
      :aria-label="`${number}페이지`"
      :aria-current="page === number ? 'page' : undefined"
      @click="page !== number && emit('change', number)"
    >{{ number }}</button>
    <button type="button" aria-label="다음 페이지" :disabled="page >= totalPages" @click="emit('change', page + 1)">›</button>
  </nav>
</template>

<style scoped>
.page-nav {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 4px;
  margin-top: 28px;
}
.page-nav button {
  width: 40px;
  height: 40px;
  padding: 0;
  border: 1px solid var(--line-strong);
  border-radius: 8px;
  background: #fff;
  color: var(--text);
}
.page-nav button[aria-current="page"] {
  border-color: var(--brand-strong);
  color: var(--brand-strong);
  background: var(--brand-tint);
  font-weight: 800;
}
.page-nav button:disabled { opacity: 0.5; cursor: default; }
</style>
