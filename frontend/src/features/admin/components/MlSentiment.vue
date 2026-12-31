<script setup>
import { computed, ref } from 'vue'
import InfoTooltip from '../../../shared/components/InfoTooltip.vue'
import { formatDateTime } from '../data/adminTime.js'
import { mlValue } from '../data/mlFeatures.js'

const props = defineProps({ sentiment: { type: Object, required: true }, loading: Boolean })

const labels = ['긍정', '중립', '부정']
const visibleCount = ref(10)
// 다시 조회할 때는 보이던 행 수만큼 자리를 남긴다.
const skeletonRows = computed(() => Math.max(5, Math.min(props.sentiment.byBroadcast.length, visibleCount.value)))
</script>

<template>
  <section class="ops-panel" aria-labelledby="ml-sentiment-heading">
    <div class="ops-panel-heading ml-sentiment-heading">
      <h2 id="ml-sentiment-heading">채팅 감성</h2>
      <span class="ml-badge" data-tone="info">AI 추정</span>
    </div>
    <p v-if="!loading && sentiment.analyzed == null" class="ops-muted">선택한 기간에 감성분석 결과가 없습니다.</p>
    <template v-else>
      <div class="ml-stacked" :class="{ 'skeleton-box': loading }" aria-hidden="true">
        <span v-for="(rate, index) in loading ? [] : sentiment.rates" :key="index" :style="{ width: `${rate ?? 0}%` }"></span>
      </div>
      <ul class="ml-legend">
        <li v-for="(label, index) in labels" :key="label">
          <span class="ml-legend-dot" aria-hidden="true"></span>
          {{ label }} <span class="skeleton-text">{{ mlValue(sentiment.counts[index], '건') }} ({{ mlValue(sentiment.rates[index], '%') }})</span>
        </li>
      </ul>
      <dl class="analytics-grid ml-sentiment-stats">
        <div>
          <dt>순감성 <InfoTooltip label="순감성" :lines="['(긍정 − 부정) ÷ 분석한 채팅']" /></dt>
          <dd><strong class="skeleton-text">{{ sentiment.net > 0 ? '+' : '' }}{{ mlValue(sentiment.net, '%') }}</strong></dd>
        </div>
        <div><dt>분석한 채팅</dt><dd><strong class="skeleton-text">{{ mlValue(sentiment.analyzed, '건') }}</strong></dd></div>
        <div><dt>분석률</dt><dd><strong class="skeleton-text">{{ mlValue(sentiment.coverage, '%') }}</strong></dd></div>
      </dl>
      <p class="ops-muted skeleton-text">
        모델 {{ sentiment.modelName ?? '—' }} · 버전 {{ sentiment.modelVersion?.slice(0, 8) ?? '—' }} · 마지막 분석 {{ formatDateTime(sentiment.modelRun) }}
      </p>
    </template>
    <p v-if="!loading && sentiment.excluded" class="ops-muted">이전 모델 결과 {{ mlValue(sentiment.excluded, '행') }}은 제외했습니다.</p>
    <template v-if="loading || sentiment.analyzed != null">
      <p class="ops-muted">모델이 추정한 결과라 실제 의도와 다를 수 있습니다. 정확도는 아직 검증하지 않았습니다.</p>
      <div class="ops-table-wrap" tabindex="0" role="region" aria-labelledby="ml-sentiment-heading">
        <table class="ops-table">
          <thead>
            <tr>
              <th scope="col">방송</th><th scope="col">분석한 채팅</th><th scope="col" class="ml-ratio-column">감성 비율</th>
              <th v-for="label in labels" :key="label" scope="col">{{ label }}</th><th scope="col">비고</th>
            </tr>
          </thead>
          <tbody>
            <template v-if="loading">
              <tr v-for="n in skeletonRows" :key="n">
                <td v-for="col in 7" :key="col" :class="{ 'ml-ratio-column': col === 3 }"><span class="skeleton-line">&nbsp;</span></td>
              </tr>
            </template>
            <tr v-for="show in loading ? [] : sentiment.byBroadcast.slice(0, visibleCount)" :key="show.key">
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
          </tbody>
        </table>
      </div>
      <button v-if="!loading && sentiment.byBroadcast.length > visibleCount" type="button" class="ops-button" @click="visibleCount += 10">10개 더 보기</button>
    </template>
  </section>
</template>

<style scoped>
.ml-sentiment-heading { justify-content: flex-start; }
.ml-stacked { display: flex; overflow: hidden; height: 16px; border-radius: 6px; background: var(--bg-soft); }
.ml-stacked > span:nth-child(1), .ml-legend li:nth-child(1) .ml-legend-dot { background: var(--info); }
.ml-stacked > span:nth-child(2), .ml-legend li:nth-child(2) .ml-legend-dot { background: #8b8f97; }
.ml-stacked > span:nth-child(3), .ml-legend li:nth-child(3) .ml-legend-dot { background: var(--danger); }
.ml-legend { display: flex; flex-wrap: wrap; gap: 8px 20px; margin: 12px 0; padding: 0; list-style: none; font-size: 13px; }
.ml-legend-dot { display: inline-block; width: 9px; height: 9px; margin-right: 4px; border-radius: 50%; }
.ml-sentiment-stats { grid-template-columns: repeat(3, minmax(0, 1fr)); margin: 18px 0; }
.ml-sentiment-stats dt { display: flex; align-items: center; flex-wrap: wrap; gap: 4px; font-size: 13px; }
.ml-sentiment-stats dd { margin: 4px 0 0; }
.is-skeleton .ml-sentiment-stats strong { display: inline-block; min-width: 4ch; }
.ops-table .ml-stacked { min-width: 96px; height: 8px; }
.ops-table { border-collapse: separate; border-spacing: 0; }
.ops-table th, .ops-table td { padding: 8px 12px; }
.ops-table td:first-child, .ops-table th:first-child { position: sticky; left: 0; }
.ops-table td:first-child { background: white; }
.ml-sentiment-title { display: block; max-width: clamp(100px, 25vw, 280px); overflow: hidden; text-overflow: ellipsis; }
@media (max-width: 767.98px) {
  .ml-ratio-column { display: none; }
}
</style>
