<script setup>
import { computed } from 'vue'
import InfoTooltip from '../../../shared/components/InfoTooltip.vue'
import { change, format, isEmptyMetric, previousPeriodLabel } from '../data/analyticsMetrics.js'

const props = defineProps({ now: Object, before: Object, period: { type: Object, required: true }, metric: String, failedShows: Boolean, core: Boolean, isLoading: Boolean })
const coreCards = [
  { title: '결제금액', key: 'amount', unit: '원', type: 'sales', payment: true },
  { title: '누적 시청 수', key: 'watches', unit: '회' },
  { title: '상품 조회수', key: 'productViews', unit: '회' },
  { title: '전환율', key: 'conversion', unit: '%' },
]
const detailGroups = [
  {
    title: '결제 및 주문',
    cards: [
      { title: '총결제액', key: 'gross', unit: '원', type: 'sales', payment: true },
      { title: '환불액', key: 'refund', unit: '원', type: 'sales', payment: true },
      { title: '결제 주문 수', key: 'orders', unit: '건', type: 'sales', payment: true },
      { title: '결제 상품 수', key: 'quantity', unit: '개', type: 'sales', payment: true },
    ],
  },
  {
    title: '이탈 및 시청자 참여',
    cards: [
      { title: '결제 전 취소', key: 'cancelled', unit: '건', type: 'sales' },
      { title: '채팅 수', key: 'chats', unit: '건', type: 'chat' },
      { title: '좋아요 수', key: 'likes', unit: '개', type: 'likes' },
      { title: '방송 건수', key: 'count', unit: '건', type: 'all' },
    ],
  },
]
const visibleGroups = computed(() => {
  if (props.core) return [{ title: '', cards: coreCards }]
  return detailGroups.map(({ title, cards }) => ({
    title,
    cards: cards.filter(card => props.metric === 'all' || props.metric === card.type),
  })).filter(group => group.cards.length)
})

const comparisonLabel = computed(() => previousPeriodLabel(props.period))

function titleHelp(card) {
  if (card.key === 'amount') return ['산식: 총결제액 − 환불액', '종료된 방송 기준으로 집계됩니다.']
  if (card.key === 'conversion') return [
    '산식: 결제 주문 수 ÷ 누적 시청 수 × 100',
    '예: 시청 1,000건 중 주문 30건 → 3.0%',
    '시청 기록이 없는 방송의 주문은 제외합니다.',
    '테스트 결제·환불된 주문·다시보기 구매를 포함해 100%를 넘을 수 있습니다.',
  ]
  return null
}

function delta(key) {
  const now = props.now[key]
  const before = props.before?.[key]
  if (now == null || before == null) return '—'
  const diff = key === 'conversion' ? now - before : change(now, before)
  if (diff == null) return '—'
  const arrow = diff > 0 ? '▲ ' : diff < 0 ? '▼ ' : ''
  return arrow + Math.abs(diff).toFixed(1) + (key === 'conversion' ? '%p' : '%')
}

function cardValue(card) {
  const value = props.now[card.key]
  if (card.key === 'conversion') return value == null ? '—' : value.toFixed(1) + '%'
  return format(value, card.unit)
}
</script>

<template>
  <div>
    <template v-for="group in visibleGroups" :key="group.title">
      <h2 v-if="group.title" class="kpi-group-heading">{{ group.title }}</h2>
      <div class="analytics-grid">
        <article v-for="card in group.cards" :key="card.key" class="ops-source">
          <div class="kpi-heading">
            <h3>{{ card.title }}</h3>
            <InfoTooltip v-if="!isLoading && titleHelp(card)" :label="`${card.title} 안내`" :lines="titleHelp(card)" />
          </div>
          <strong v-if="card.key === 'count' && failedShows" class="metric-value skeleton-text">조회 실패</strong>
          <template v-else>
            <strong class="skeleton-text metric-value" :class="{ 'is-empty': isEmptyMetric(now[card.key]) }">
              {{ cardValue(card) }}
            </strong>
            <p class="ops-muted skeleton-text">
              {{ comparisonLabel }} <b>{{ delta(card.key) }}</b>
            </p>
            <small v-if="card.key === 'watches'">시청을 시작한 횟수</small>
            <small v-if="card.key === 'conversion'">라이브 시청 기록이 있는 방송 기준</small>
            <small v-if="card.payment">
              테스트 결제 포함<span v-if="card.key === 'refund'"> · 환불 {{ format(now.refunds, '건') }}</span>
              <span v-if="card.key === 'amount' || card.key === 'quantity'"> · 환불 제외</span>
              <span v-if="card.key === 'orders'"> · 평균 주문액 {{ now.average == null ? '—' : format(now.average, '원') }}</span>
            </small>
            <small v-if="card.key === 'likes'">종료 방송 기준</small>
            <small v-if="card.key === 'count' && now.count === 0">집계 완료 방송 기준 · 진행 시간 —</small>
            <small v-else-if="card.key === 'count'">집계 완료 방송 기준 · 진행 시간 {{ format(now.duration, '시간') }} ({{ delta('duration') }})</small>
          </template>
        </article>
      </div>
    </template>
    <small v-if="!core" class="ops-muted">주문·환불·취소 건수는 방송별로 셉니다. 여러 방송 상품을 함께 산 주문은 방송마다 1건입니다.</small>
  </div>
</template>

<style scoped>
.kpi-group-heading { margin: 0; font-size: 17px; }
.kpi-heading { display: flex; align-items: center; gap: 6px; margin-bottom: 8px; }
.kpi-heading h3 { margin: 0; }
</style>
