<script setup>
import { computed } from 'vue'
import { change, format, isEmptyMetric, positiveCardsFirst } from '../data/analyticsMetrics.js'

const props = defineProps({ now: Object, before: Object, metric: String, failedShows: Boolean, core: Boolean, isLoading: Boolean })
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
  { title: '상품 조회 수', key: 'productViews', unit: '회' },
  { title: '누적 시청 수', key: 'watches', unit: '회' },
  { title: '전환율' },
]
const visible = computed(() => {
  if (props.core) return coreCards
  const matching = cards.filter(card => props.metric === 'all' || props.metric === card.type)
  return props.isLoading ? matching : positiveCardsFirst(matching, card => props.now[card.key] > 0)
})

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
      <h3>{{ card.title }}</h3>
      <template v-if="!card.key">
        <strong class="skeleton-text metric-value is-empty">수집 전</strong>
        <p class="ops-muted">연동 후 표시</p>
      </template>
      <strong v-else-if="card.key === 'count' && failedShows" class="metric-value skeleton-text">조회 실패</strong>
      <template v-else>
        <strong class="skeleton-text metric-value" :class="{ 'is-empty': isEmptyMetric(now[card.key]) }">
          {{ format(now[card.key], card.unit) }}
        </strong>
        <p class="ops-muted skeleton-text">직전 기간 대비 <b>{{ delta(card.key) }}</b></p>
        <small v-if="card.key === 'watches'">시청을 시작한 횟수</small>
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
