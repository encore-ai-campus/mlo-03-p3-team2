<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import InfoTooltip from '../../../shared/components/InfoTooltip.vue'
import { queryText } from '../../../shared/query.js'
import { changeQuery } from '../../../shared/routeState.js'
import { fetchAllAnalyticsResults, fetchAllBroadcasts } from '../api/analytics.js'
import { formatDate, formatDateTime } from '../data/adminTime.js'
import {
  FEATURE_STATES, PERIODS, TARGET_BROADCASTS, countUsableBroadcasts, mlPeriod, mlSummary, mlValue,
} from '../data/mlFeatures.js'
import MlFeatureTable from './MlFeatureTable.vue'
import MlSentiment from './MlSentiment.vue'

const areas = [
  {
    key: 'chat', title: '채팅 분석', description: '채팅의 긍정·중립·부정을 구분합니다.',
    features: ['chats'], outputs: ['positiveRate', 'negativeRate'],
  },
  {
    key: 'recommend', title: '추천·랭킹', description: '어떤 방송을 먼저 보여줄지 정합니다.',
    features: ['likes', 'likeRate', 'conversion'], pending: ['분당 채팅 수'],
  },
  {
    key: 'refund', title: '환불 예측',
    description: '환불 사례가 더 쌓이면 학습 여부를 검토합니다.',
    features: ['orders', 'average'], pending: ['할인율'], targets: ['3일 이내 취소·환불'],
  },
]
const filters = [{ key: '', title: '전체' }, ...areas]
const trainingHelp = ['필요한 피처가 모두 채워진 방송 수입니다.', '목표 100개는 화면용 임시 기준입니다.']
const stateHelp = [
  '확인 필요: 100%를 넘는 방송이 있어 통계에서 제외함',
  '사용 가능: 값이 80% 이상 채워짐',
  '일부 비어 있음: 채워진 값이 80% 미만',
  '대부분 0: 채워진 값의 80% 이상이 0',
  '값 없음: 채워진 값이 없음',
]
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
const exclusions = computed(() => {
  const { excludedCount, testCount } = summary.value
  const labels = []
  if (excludedCount) labels.push('목록에 없는 방송 ' + mlValue(excludedCount, '개'))
  if (testCount) labels.push('테스트 방송 ' + mlValue(testCount, '개'))
  return labels.join(', ')
})
const cards = computed(() => {
  const { sentiment, broadcasts, refundedOrders } = summary.value
  return areas.map(item => {
    if (item.key === 'refund') {
      return {
        ...item, badge: '추후 검토', tone: 'neutral',
        progressLabel: '확보한 환불 주문', progressText: mlValue(refundedOrders, '건'),
      }
    }
    const isChat = item.key === 'chat'
    const count = isChat ? sentiment.analyzed : countUsableBroadcasts(broadcasts, item.features)
    const target = isChat ? sentiment.total : TARGET_BROADCASTS
    const hasProgress = count != null && target != null
    const ready = count >= TARGET_BROADCASTS && !item.pending?.length
    return {
      ...item, isChat,
      badge: isChat ? (count != null ? '추론 중' : '결과 없음') : (ready ? '학습 가능' : '데이터 수집 중'),
      tone: isChat ? (count != null ? 'success' : 'neutral') : (ready ? 'success' : 'warning'),
      progressLabel: isChat ? '분석한 채팅' : '학습에 쓸 수 있는 방송',
      progressText: hasProgress ? mlValue(count) + ' / ' + mlValue(target, isChat ? '건' : '개') : '—',
      progressMax: Math.max(1, target ?? 1),
      progressNow: hasProgress ? Math.max(0, Math.min(count, target)) : null,
      progressWidth: hasProgress && target > 0 ? Math.max(0, Math.min(count / target, 1)) * 100 : 0,
    }
  })
})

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
    summary.value = mlSummary(rows, shows)
  } catch (err) {
    if (signal.aborted) return
    error.value = err.message
    request.abort()
  }
  loading.value = false
}, { immediate: true })
</script>

<template>
  <div class="ml-panel">
    <p class="ops-muted">모델 준비 상태와 학습에 쓸 피처의 품질을 보여줍니다. 종료된 방송만 집계하고, 제목 앞에 [테스트] 표시가 있는 방송은 뺍니다.</p>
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
      <p v-if="!loading && !summary.rowCount" role="status" class="ops-muted">선택한 기간에 집계된 데이터가 없습니다.</p>

      <section class="ops-panel" aria-labelledby="ml-areas-heading">
        <div class="ops-panel-heading"><h2 id="ml-areas-heading">AI 활용 영역</h2></div>
        <div class="analytics-grid ml-areas ml-card-grid">
          <article v-for="item in cards" :key="item.key" class="ops-source">
            <div class="ml-card-title">
              <h3>{{ item.title }}</h3>
              <span class="ml-badge skeleton-text" :data-tone="item.tone">{{ item.badge }}</span>
            </div>
            <p class="ops-muted">{{ item.description }}</p>

            <div class="ml-progress-label">
              <span>
                {{ item.progressLabel }}
                <InfoTooltip v-if="item.key === 'recommend'" label="학습에 쓸 수 있는 방송" :lines="trainingHelp" />
              </span>
              <span class="skeleton-text">{{ item.progressText }}</span>
            </div>
            <div v-if="item.key !== 'refund'" class="ml-progress" :class="{ 'skeleton-text': loading }" :data-chat="item.isChat"
                 role="progressbar" :aria-label="item.progressLabel" :aria-valuemin="0"
                 :aria-valuemax="item.progressMax" :aria-valuenow="item.progressNow">
              <span :style="{ width: (loading ? 0 : item.progressWidth) + '%' }"></span>
            </div>

            <dl class="ml-model">
              <div class="ml-model-name">
                <dt>적용 모델</dt>
                <dd :title="item.isChat ? summary.sentiment.modelName : undefined">
                  <span :class="{ 'skeleton-text': item.isChat }">
                    {{ item.isChat ? summary.sentiment.modelName || '—' : '모델 없음' }}
                  </span>
                </dd>
              </div>
              <div><dt>버전</dt><dd><span :class="{ 'skeleton-text': item.isChat }">{{ item.isChat ? summary.sentiment.modelVersion?.slice(0, 8) || '—' : '—' }}</span></dd></div>
              <div><dt>검증 성능 (Macro-F1)</dt><dd>검증 전</dd></div>
              <div><dt>마지막 추론</dt><dd class="ml-time"><span :class="{ 'skeleton-text': item.isChat }">{{ item.isChat ? formatDateTime(summary.sentiment.modelRun) : '—' }}</span></dd></div>
            </dl>

            <template v-for="group in [
              { title: '입력', keys: item.features, pending: item.pending },
              { title: '분석 결과', keys: item.outputs },
              { title: '예측할 값', pending: item.targets },
            ]" :key="group.title">
              <div v-if="group.keys?.length || group.pending?.length" class="ml-feature-group">
                <h4>{{ group.title }}</h4>
                <ul class="ml-required" role="list">
                  <li v-for="key in group.keys" :key="key">
                    {{ byFeature[key].name }}
                    <span class="ml-badge skeleton-text" :data-tone="FEATURE_STATES[byFeature[key].state].tone">
                      {{ FEATURE_STATES[byFeature[key].state].label }}
                    </span>
                  </li>
                  <li v-for="name in group.pending" :key="name">{{ name }} <span class="ml-badge" data-tone="warning">집계 필요</span></li>
                </ul>
              </div>
            </template>
          </article>
        </div>
      </section>

      <MlSentiment :rows="summary.sentiment.byBroadcast" :loading="loading" :failed-shows="failedShows" />

      <section class="ops-panel" aria-labelledby="ml-features-heading">
        <div class="ops-panel-heading">
          <h2 id="ml-features-heading">피처 목록 <InfoTooltip label="피처 상태 안내" :lines="stateHelp" /></h2>
        </div>
        <div class="ops-actions ml-filters">
          <button v-for="filter in filters" :key="filter.key" type="button" class="ops-button" :aria-pressed="area === filter.key"
                  @click="changeQuery(router, { area: filter.key })">{{ filter.title }}</button>
        </div>
        <MlFeatureTable :features="visible" />
      </section>

      <section class="ops-panel" aria-labelledby="ml-dataset-heading">
        <div class="ops-panel-heading"><h2 id="ml-dataset-heading">학습 데이터셋 적재 요약</h2></div>
        <dl class="analytics-grid ml-card-grid ml-dataset">
          <div class="ops-source"><dt>학습 · 검증 · 테스트 분할</dt><dd>분할 전</dd></div>
          <div class="ops-source"><dt>라벨링 완료</dt><dd>시작 전</dd></div>
          <div class="ops-source">
            <dt>후보 데이터</dt>
            <dd><span class="skeleton-text">{{ mlValue(summary.rowCount, '행') }}</span></dd>
            <dd>
              <small class="skeleton-text">방송 {{ mlValue(summary.broadcastCount, '개') }}<template v-if="exclusions"> · 제외: {{ exclusions }}</template></small>
            </dd>
          </div>
          <div class="ops-source">
            <dt>마지막 집계</dt>
            <dd class="ml-time"><span class="skeleton-text">{{ formatDateTime(summary.updated) }}</span></dd>
          </div>
        </dl>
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
.ml-areas { grid-template-columns: minmax(0, 1fr); }
.ml-card-title, .ml-progress-label { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.ml-card-title h3 { margin: 0; }
.ml-content :deep(.ml-badge) { display: inline-block; padding: 2px 7px; border-radius: 6px; color: var(--text-muted); background: var(--bg-soft); font-size: 12px; font-weight: 650; white-space: nowrap; }
.ml-content :deep(.ml-badge[data-tone="success"]) { color: var(--success); background: var(--success-bg); }
.ml-content :deep(.ml-badge[data-tone="info"]) { color: var(--info); background: var(--info-bg); }
.ml-content :deep(.ml-badge[data-tone="warning"]) { color: var(--warning); background: var(--warning-bg); }
.ml-content.is-skeleton :deep(.skeleton-text) { color: transparent; }
.ml-card-title .ml-badge { padding: 3px 8px; font-size: 13px; }
.ml-progress-label { min-height: 2.8em; font-size: 13px; line-height: 1.4; }
.ml-progress-label > :last-child { white-space: nowrap; }
.ml-progress { height: 8px; overflow: hidden; border-radius: 6px; background: var(--bg-soft); }
.ml-progress > span { display: block; height: 100%; background: var(--warning); }
.ml-progress[data-chat="true"] > span { background: var(--success); }
.ml-model { display: grid; gap: 6px; margin: 12px 0; font-size: 13px; line-height: 1.4; }
.ml-model > div { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 8px; }
.ml-model-name dd { height: 2.8em; }
.ml-model-name dd span { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }
.ml-model dt, .ml-dataset dt { color: var(--text-muted); }
.ml-model dd, .ml-dataset dd { margin: 0; }
.ml-time { white-space: nowrap; }
.ml-feature-group { margin-top: 12px; }
.ml-feature-group h4 { margin: 0 0 6px; font-size: 13px; }
.ml-required { display: grid; gap: 6px; padding: 0; margin: 0; list-style: none; font-size: 13px; }
.ml-required li { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.ml-required .ml-badge { min-width: 78px; text-align: center; }
.ml-filters { margin-bottom: 12px; }
.ml-dataset .ops-source { padding: 10px 12px; font-size: 13px; }
.ml-dataset dd { margin-top: 4px; text-align: left; font-weight: 650; }
.ml-dataset small { font-weight: 400; }
.is-skeleton :is(.ml-progress-label, .ml-dataset, .ml-model > div:not(.ml-model-name)) .skeleton-text {
  display: inline-block;
  min-width: min(8ch, 100%);
}

@media (min-width: 1024px) {
  .ml-areas { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .ml-dataset { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
@media (max-width: 767.98px) {
  .ml-panel .ops-button { min-height: 44px; padding-inline: 10px; }
  .ml-model > .ml-model-name { grid-template-columns: auto minmax(0, 1fr); }
  .ops-source:not(:first-child) .ml-model-name dd { height: auto; }
}
</style>
