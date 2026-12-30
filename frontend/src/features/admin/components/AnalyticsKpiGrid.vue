<script setup>
import { computed } from 'vue'
import InfoTooltip from '../../../shared/components/InfoTooltip.vue'
import { change, format, isEmptyMetric, positiveCardsFirst, previousPeriodLabel } from '../data/analyticsMetrics.js'

const props = defineProps({ now: Object, before: Object, period: { type: Object, required: true }, metric: String, failedShows: Boolean, core: Boolean, isLoading: Boolean })
const cards = [
  { title: '총결제액', key: 'gross', unit: '원', type: 'sales', payment: true },
  { title: '환불액', key: 'refund', unit: '원', type: 'sales', payment: true },
  { title: '결제금액', key: 'amount', unit: '원', type: 'sales', payment: true },
  { title: '결제 주문 수', key: 'orders', unit: '건', type: 'sales', payment: true },
  { title: '결제 상품 수', key: 'quantity', unit: '개', type: 'sales', payment: true },
  { title: '결제 전 취소', key: 'cancelled', unit: '건', type: 'sales' },
  { title: '채팅 수', key: 'chats', unit: '건', type: 'chat' },
]
const coreCards = [
  { title: '방송 건수', key: 'count', unit: '건' },
  { title: '상품 조회 수' },
  { title: '누적 시청 수' },
  { title: '전환율' },
]
const visible = computed(() => {
  if (props.core) return coreCards
  const matching = cards.filter(card => props.metric === 'all' || props.metric === card.type)
  return props.isLoading ? matching : positiveCardsFirst(matching, card => props.now[card.key] > 0)
})

const comparisonLabel = computed(() => previousPeriodLabel(props.period))
const deltaHelp = computed(() => {
  const days = (Date.parse(props.period.end_date) - Date.parse(props.period.start_date)) / 86400000 + 1
  return [
    '산식: (이번 기간 − 직전 기간) ÷ 직전 기간 × 100',
    `조회 기간 바로 앞의 동일한 일수(${days}일)와 비교합니다.`,
  ]
})
const pendingHelp = ['방송별 시청·상품 조회 이벤트 집계 연동 후 자동으로 표시됩니다.']

function titleHelp(card) {
  if (card.key === 'amount') return ['산식: 총결제액 − 환불액', '종료된 방송 기준으로 집계됩니다.']
  if (card.title === '전환율') return [
    '산식: 결제 주문 수 ÷ 누적 시청 수 × 100',
    '예: 시청 1,000건 중 주문 30건 → 3.0% (시청 집계 연동 후 표시)',
  ]
  if (!card.key && ['누적 시청 수', '상품 조회 수'].includes(card.title)) return pendingHelp
  return null
}

function delta(key) {
  const diff = change(props.now[key], props.before?.[key])
  if (diff == null) return '—'
  const arrow = diff > 0 ? '▲ ' : diff < 0 ? '▼ ' : ''
  return arrow + Math.abs(diff).toFixed(1) + '%'
}
</script>

<template>
  <div class="analytics-grid">
    <article v-for="card in visible" :key="card.title" class="ops-source" :class="{ pending: !card.key }">
      <div class="kpi-heading">
        <h3>{{ card.title }}</h3>
        <InfoTooltip v-if="!isLoading && titleHelp(card)" :label="`${card.title} 안내`" :lines="titleHelp(card)" />
      </div>
      <template v-if="!card.key">
        <strong class="skeleton-text metric-value is-empty">수집 전</strong>
        <p class="ops-muted">연동 후 표시</p>
      </template>
      <strong v-else-if="card.key === 'count' && failedShows" class="metric-value skeleton-text">조회 실패</strong>
      <template v-else>
        <strong class="skeleton-text metric-value" :class="{ 'is-empty': isEmptyMetric(now[card.key]) }">
          {{ format(now[card.key], card.unit) }}
        </strong>
        <p class="ops-muted skeleton-text">
          {{ comparisonLabel }}
          <span class="kpi-delta">
            <b>{{ delta(card.key) }}</b>
            <InfoTooltip v-if="!isLoading" :label="`${card.title} 증감률 안내`" :lines="deltaHelp" />
          </span>
        </p>
        <small v-if="card.payment">
          테스트 결제 포함<span v-if="card.key === 'refund'"> · 환불 {{ format(now.refunds, '건') }}</span>
          <span v-if="card.key === 'amount' || card.key === 'quantity'"> · 환불 제외</span>
          <span v-if="card.key === 'orders'"> · 평균 주문액 {{ now.average == null ? '—' : format(now.average, '원') }}</span>
        </small>
        <small v-if="card.key === 'count' && now.count === 0">진행 시간 —</small>
        <small v-else-if="card.key === 'count'">진행 시간 {{ format(now.duration, '시간') }} ({{ delta('duration') }})</small>
      </template>
    </article>
    <small v-if="!core" class="ops-muted" style="grid-column: 1 / -1">주문·환불·취소 건수는 방송별로 셉니다. 여러 방송 상품을 함께 산 주문은 방송마다 1건입니다.</small>
  </div>
</template>

<style scoped>
.kpi-heading { display: flex; align-items: center; gap: 6px; margin-bottom: 8px; }
.kpi-heading h3 { margin: 0; }
.kpi-delta { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
</style>
