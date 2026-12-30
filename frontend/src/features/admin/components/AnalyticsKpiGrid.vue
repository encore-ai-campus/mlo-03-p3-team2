<script setup>
import { computed } from 'vue'
import { change, format } from '../data/analyticsMetrics.js'

const props = defineProps({ now: Object, before: Object, metric: String, failedShows: Boolean })
const paymentNote = '테스트 결제 포함 · 환불 제외'
const cards = [
  { title: '결제금액', key: 'amount', unit: '원', type: 'sales', note: paymentNote },
  { title: '결제 상품 수', key: 'quantity', unit: '개', type: 'sales', note: paymentNote },
  { title: '채팅 수', key: 'chats', unit: '건', type: 'chat' },
  { title: '방송 건수', key: 'count', unit: '건', type: 'all' },
  { title: '총결제액·환불액', type: 'sales' },
  { title: '취소 수', type: 'sales' },
  { title: '상품 조회 수', type: 'sales' },
  { title: '누적 시청 수', type: 'all' },
  { title: '전환율', type: 'sales' },
]
const visible = computed(() => cards.filter(card => props.metric === 'all' || props.metric === card.type))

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
        <strong>수집 전</strong>
        <p class="ops-muted">연동 후 표시</p>
      </template>
      <strong v-else-if="card.key === 'count' && failedShows">조회 실패</strong>
      <template v-else>
        <strong>{{ format(now[card.key], card.unit) }}</strong>
        <p class="ops-muted">직전 기간 대비 <b>{{ delta(card.key) }}</b></p>
        <small v-if="card.note">{{ card.note }}</small>
        <small v-if="card.key === 'count' && now.count === 0">진행 시간 —</small>
        <small v-else-if="card.key === 'count'">진행 시간 {{ format(now.duration, '시간') }} ({{ delta('duration') }})</small>
      </template>
    </article>
  </div>
</template>
