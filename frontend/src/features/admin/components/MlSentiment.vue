<script setup>
import { computed, ref, watch } from 'vue'
import { mlValue } from '../data/mlFeatures.js'

const props = defineProps({
  rows: { type: Array, required: true },
  loading: Boolean,
  failedShows: Boolean,
})

const labels = ['긍정', '중립', '부정']
const visibleCount = ref(10)
const visibleRows = computed(() => props.rows.slice(0, visibleCount.value))
const skeletonRows = computed(() => Math.max(5, visibleRows.value.length))
watch(() => props.rows, () => { visibleCount.value = 10 })
</script>

<template>
  <section class="ops-panel ml-sentiment" aria-labelledby="ml-sentiment-heading">
    <div class="ops-panel-heading ml-sentiment-heading">
      <h2 id="ml-sentiment-heading">방송별 채팅 감성</h2>
      <span class="ml-badge" data-tone="info">AI 추정</span>
    </div>
    <p class="ops-muted">모델이 추정한 결과라 실제 의도와 다를 수 있습니다. 정확도는 아직 검증하지 않았습니다.</p>
    <p v-if="!loading && failedShows" role="status" class="ops-error">방송 목록 조회 실패 · 방송 키로 표시합니다.</p>
    <p v-if="!loading && !rows.length" class="ops-muted">선택한 기간에 감성분석 결과가 없습니다.</p>
    <div v-else class="ops-table-wrap" tabindex="0" role="region" aria-labelledby="ml-sentiment-heading">
      <table class="ops-table">
        <thead>
          <tr>
            <th scope="col">방송</th>
            <th scope="col">분석한 채팅</th>
            <th scope="col" class="ml-ratio-column">감성 비율</th>
            <th v-for="label in labels" :key="label" scope="col">{{ label }}</th>
            <th scope="col">비고</th>
          </tr>
        </thead>
        <tbody>
          <template v-if="loading">
            <tr v-for="n in skeletonRows" :key="n">
              <td v-for="col in 7" :key="col" :class="{ 'ml-ratio-column': col === 3 }">
                <span class="skeleton-line"></span>
              </td>
            </tr>
          </template>
          <template v-else>
            <tr v-for="show in visibleRows" :key="show.key">
              <td><span class="ml-sentiment-title" :title="show.title">{{ show.title }}</span></td>
              <td>{{ mlValue(show.analyzed, '건') }}</td>
              <td class="ml-ratio-column">
                <div class="ml-stacked" aria-hidden="true">
                  <span v-for="(rate, index) in show.rates" :key="index" :style="{ width: `${rate ?? 0}%` }"></span>
                </div>
              </td>
              <td v-for="(rate, index) in show.rates" :key="index">{{ mlValue(rate, '%') }}</td>
              <td><span v-if="show.smallSample" class="ml-badge" data-tone="warning">표본 적음</span><span v-else>—</span></td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
    <button v-if="!loading && rows.length > visibleCount" type="button" class="ops-button" @click="visibleCount += 10">10개 더 보기</button>
  </section>
</template>

<style scoped>
.ml-sentiment { min-width: 0; }
.ml-sentiment-heading { justify-content: flex-start; gap: 8px; }
.ml-stacked { display: flex; overflow: hidden; height: 8px; border-radius: 6px; background: var(--bg-soft); }
.ml-stacked > span:nth-child(1) { background: var(--info); }
.ml-stacked > span:nth-child(2) { background: var(--text-muted); }
.ml-stacked > span:nth-child(3) { background: var(--danger); }
.ops-table-wrap { max-width: 100%; }
.ops-table { min-width: 640px; table-layout: fixed; border-collapse: separate; border-spacing: 0; }
.ops-table th, .ops-table td { padding: 8px; }
.ops-table td { height: 42px; }
.ops-table th:first-child { width: 25%; }
.ops-table th:nth-child(2), .ops-table th:last-child { width: 94px; }
.ops-table th.ml-ratio-column { width: 112px; }
.ops-table th:first-child, .ops-table td:first-child { position: sticky; left: 0; z-index: 1; }
.ops-table td:first-child { background: #fff; }
.ml-sentiment-title { display: block; overflow: hidden; text-overflow: ellipsis; }
.skeleton-line { height: 1em; }
.ml-ratio-column .skeleton-line { height: 8px; }
@media (max-width: 767.98px) {
  .ops-table { min-width: 520px; }
  .ml-ratio-column { display: none; }
}
</style>
