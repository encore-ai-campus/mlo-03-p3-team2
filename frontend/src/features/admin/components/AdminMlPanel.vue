<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import InfoTooltip from '../../../shared/components/InfoTooltip.vue'
import { queryText } from '../../../shared/query.js'
import { changeQuery } from '../../../shared/routeState.js'
import { fetchAllAnalyticsResults, fetchAllBroadcasts } from '../api/analytics.js'
import { formatDate, formatDateTime } from '../data/adminTime.js'
import { FEATURE_STATES, MIN_SAMPLE, PERIODS, mlPeriod, mlSummary, mlValue, percent } from '../data/mlFeatures.js'
import MlFeatureTable from './MlFeatureTable.vue'
import MlSentiment from './MlSentiment.vue'

const areas = [
  {
    key: 'chat', title: '채팅 분석', description: '채팅의 긍정·중립·부정을 구분합니다.',
    features: ['chats', 'positiveRate', 'negativeRate'],
    pending: ['방송 시간대별 감성'],
  },
  {
    key: 'recommend', title: '추천·랭킹', description: '어떤 방송을 먼저 보여줄지 정합니다.',
    features: ['likes', 'likeRate', 'viewRate', 'conversion'],
    pending: ['분당 채팅 수', '좋아요한 회원의 구매율'],
  },
  {
    key: 'refund', title: '환불 예측', description: '결제 후 3일 이내에 취소·환불될 주문을 예측합니다.',
    features: ['orders', 'average', 'refundRate'],
    pending: ['3일 이내 취소·환불', '할인율', '구매 전 좋아요 여부'],
  },
]
const filters = [{ key: '', title: '전체' }, ...areas]
const route = useRoute()
const router = useRouter()
const rawDays = computed(() => route.query.days)
const days = computed(() => PERIODS.find(value => String(value) === rawDays.value) ?? 30)
const area = computed(() => areas.find(item => item.key === queryText(route.query.area))?.key ?? '')
const period = ref(mlPeriod(days.value))
const summary = ref(mlSummary([]))
const loading = ref(true)
const error = ref(null)
const failedShows = ref(false)
const retry = ref(0)

const byFeature = computed(() => Object.fromEntries(summary.value.features.map(feature => [feature.key, feature])))
const visible = computed(() => summary.value.features.filter(feature => !area.value || feature.area === area.value))
const selected = computed(() => visible.value.find(feature => feature.key === queryText(route.query.feature)) ?? visible.value[0])
const warnings = computed(() => ['partial', 'zero', 'missing'].map(state => ({
  state,
  names: summary.value.features.filter(feature => feature.state === state).map(feature => feature.name).join(', '),
})).filter(warning => warning.names))

watch(rawDays, () => {
  if (route.path === '/ml' && 'days' in route.query && days.value === 30) {
    changeQuery(router, { days: null }, { replace: true })
  }
}, { immediate: true })

watch([days, retry], async ([count], _, onCleanup) => {
  if (route.path !== '/ml') return
  const request = new AbortController()
  const { signal } = request
  onCleanup(() => request.abort())
  period.value = mlPeriod(count)
  loading.value = true
  error.value = null
  try {
    const [rows, shows] = await Promise.all([
      fetchAllAnalyticsResults(period.value, signal),
      fetchAllBroadcasts(signal).catch(() => null),
    ])
    if (signal.aborted) return
    failedShows.value = shows === null
    summary.value = mlSummary(rows, shows ?? [])
  } catch (err) {
    if (signal.aborted) return
    error.value = err.message
    request.abort()
  }
  loading.value = false
}, { immediate: true })

function selectArea(key) {
  if (key === area.value) return
  const feature = byFeature.value[queryText(route.query.feature)]
  changeQuery(router, { area: key, feature: !key || feature?.area === key ? feature?.key : null })
}
</script>

<template>
  <div class="ml-panel">
    <p class="ops-muted">모델 학습에 쓸 데이터의 준비 상태와 채팅 감성분석 결과를 보여줍니다. 종료된 방송만 집계합니다.</p>
    <div class="ops-actions">
      <button v-for="count in PERIODS" :key="count" type="button" class="ops-button" :aria-pressed="days === count"
              @click="changeQuery(router, { days: count === 30 ? null : String(count) })">최근 {{ count }}일</button>
      <span class="ops-muted">{{ formatDate(period.start_date) }} ~ {{ formatDate(period.end_date) }}</span>
    </div>

    <span v-if="loading" role="status" class="loading-status">ML 데이터를 불러오는 중</span>
    <div v-if="error !== null" role="alert" class="ops-actions ops-error">
      <span>ML 데이터 조회 실패 · {{ error }}</span>
      <button type="button" class="ops-button" @click="retry++">다시 시도</button>
    </div>
    <div v-else class="ml-content" :class="{ 'is-skeleton': loading }" :aria-hidden="loading" :inert="loading">
      <p v-if="!loading && failedShows" role="status" class="ops-error">방송 목록 조회 실패 · 방송 키로 표시합니다.</p>
      <p v-if="!loading && !summary.rowCount" role="status" class="ops-muted">선택한 기간에 집계된 데이터가 없습니다.</p>
      <section class="ops-panel" aria-labelledby="ml-data-heading">
        <div class="ops-panel-heading"><h2 id="ml-data-heading">데이터 현황</h2></div>
        <div class="analytics-grid ml-card-grid">
          <article class="ops-source"><h3>집계된 방송</h3><strong class="skeleton-text">{{ mlValue(summary.broadcastCount, '개') }}</strong></article>
          <article class="ops-source">
            <h3>데이터 행</h3><strong class="skeleton-text">{{ mlValue(summary.rowCount, '행') }}</strong>
            <small>방송·날짜별 1행</small>
          </article>
          <article class="ops-source">
            <h3 class="ml-card-title">
              평균 채움률 <InfoTooltip label="평균 채움률" :lines="['값이 있는 방송 ÷ 집계된 방송', '피처별 채움률의 평균입니다.']" />
            </h3>
            <strong class="skeleton-text">{{ mlValue(percent(summary.averageFill), '%') }}</strong>
          </article>
          <article class="ops-source"><h3>마지막 집계</h3><strong class="skeleton-text">{{ formatDateTime(summary.updated) }}</strong></article>
        </div>
        <div v-if="loading" class="ml-warnings-placeholder skeleton-box"></div>
        <ul v-else-if="summary.rowCount && (summary.broadcastCount < MIN_SAMPLE || warnings.length)" class="ml-warnings">
          <li v-if="summary.broadcastCount < MIN_SAMPLE">
            <b>표본 적음</b> · 방송 {{ mlValue(summary.broadcastCount, '개') }}로는 모델을 학습하기 어렵습니다.
          </li>
          <li v-for="warning in warnings" :key="warning.state"><b>{{ FEATURE_STATES[warning.state].label }}</b> · {{ warning.names }}</li>
        </ul>
      </section>

      <section class="ops-panel" aria-labelledby="ml-areas-heading">
        <div class="ops-panel-heading"><h2 id="ml-areas-heading">AI 활용 영역</h2></div>
        <div class="analytics-grid ml-areas ml-card-grid">
          <article v-for="item in areas" :key="item.key" class="ops-source">
            <div class="ml-card-title">
              <h3>{{ item.title }}</h3>
              <span v-if="item.key === 'chat'" class="ml-badge skeleton-text" :data-tone="summary.sentiment.analyzed != null ? 'success' : 'neutral'">
                {{ summary.sentiment.analyzed != null ? '운영 중' : '결과 없음' }}
              </span>
              <span v-else class="ml-badge" data-tone="info">데이터 준비 중</span>
            </div>
            <p class="ops-muted">{{ item.description }}</p>
            <ul class="ml-required">
              <li v-for="key in item.features" :key="key">
                {{ byFeature[key].name }}
                <span class="ml-badge skeleton-text" :data-tone="FEATURE_STATES[byFeature[key].state].tone">
                  {{ FEATURE_STATES[byFeature[key].state].label }}
                </span>
              </li>
              <li v-for="name in item.pending" :key="name">{{ name }} <span class="ml-badge" data-tone="warning">집계 필요</span></li>
            </ul>
          </article>
        </div>
        <small class="ops-muted">집계 필요: 원본은 있고 계산을 추가해야 합니다.</small>
      </section>

      <section class="ops-panel" aria-labelledby="ml-features-heading">
        <div class="ops-panel-heading"><h2 id="ml-features-heading">피처 목록</h2></div>
        <div class="ops-actions ml-filters">
          <button v-for="filter in filters" :key="filter.key" type="button" class="ops-button" :aria-pressed="area === filter.key"
                  @click="selectArea(filter.key)">{{ filter.title }}</button>
        </div>
        <MlFeatureTable :features="visible" :selected="selected" :loading="loading"
                        @select="key => changeQuery(router, { feature: key }, { replace: true })" />
      </section>

      <MlSentiment :key="days" :sentiment="summary.sentiment" :loading="loading" />

      <section class="ops-panel" aria-labelledby="ml-refund-heading">
        <div class="ops-panel-heading"><h2 id="ml-refund-heading">취소·환불</h2></div>
        <div class="analytics-grid ml-refund ml-card-grid">
          <article class="ops-source">
            <h3>환불률</h3><strong class="skeleton-text">{{ mlValue(summary.refundRate, '%') }}</strong>
            <p class="ops-muted skeleton-text">환불 {{ mlValue(summary.refunds, '건') }} ÷ 결제 {{ mlValue(summary.orders, '건') }}</p>
            <small>환불일 기준이라 기간 전에 결제한 주문의 환불도 포함될 수 있습니다.</small>
          </article>
          <article class="ops-source">
            <h3>결제 후 3일 이내 취소·환불</h3><strong>수집 전</strong>
            <p class="ops-muted">결제 시각과 환불 시각은 저장되고 있습니다. 집계를 추가하면 표시됩니다.</p>
          </article>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.ml-panel { font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
.ml-panel > .ops-muted { margin-top: 0; }
.ml-content { margin-top: 16px; }
.ml-panel .ops-button[aria-pressed="true"] { background: var(--brand-tint); color: var(--brand-strong); border-color: var(--brand-strong); }
.ml-card-grid { margin: 0; }
.ml-card-grid .ops-source { box-shadow: none; }
.ml-card-grid strong { display: inline-block; }
.is-skeleton .ml-card-grid strong.skeleton-text { min-width: 4ch; }
.ml-card-grid small { display: block; margin-top: 4px; }
.ml-card-title { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; }
div.ml-card-title h3 { margin: 0; }
.ml-warnings { display: grid; gap: 4px; margin: 16px 0 0; padding: 10px 12px; border-radius: 8px; list-style: none; color: var(--warning); background: var(--warning-bg); font-size: 13px; }
.ml-warnings-placeholder { height: 63px; margin-top: 16px; border-radius: 8px; }
.ml-areas { grid-template-columns: minmax(0, 1fr); margin-bottom: 12px; }
.ml-required { display: grid; gap: 6px; padding: 0; margin: 12px 0 0; list-style: none; font-size: 13px; }
.ml-required li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 4px 8px; }
.ml-filters { margin-bottom: 12px; }
.ml-refund { grid-template-columns: repeat(2, minmax(0, 1fr)); }
@media (min-width: 1024px) {
  .ml-areas { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 767.98px) {
  .ml-panel :deep(.ops-button) { min-height: 44px; padding-inline: 10px; }
  .ml-refund { grid-template-columns: minmax(0, 1fr); }
  .ml-warnings-placeholder { height: 100px; }
}
</style>

<style>
.ml-badge { display: inline-block; padding: 2px 7px; border-radius: 6px; color: var(--text-muted); background: var(--bg-soft); font-size: 12px; font-weight: 650; white-space: nowrap; }
.ml-badge[data-tone="success"] { color: var(--success); background: var(--success-bg); }
.ml-badge[data-tone="info"] { color: var(--info); background: var(--info-bg); }
.ml-badge[data-tone="warning"] { color: var(--warning); background: var(--warning-bg); }
.is-skeleton .ml-badge.skeleton-text { min-width: 58px; color: transparent; }
</style>
