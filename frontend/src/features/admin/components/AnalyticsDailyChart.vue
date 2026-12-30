<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { format } from '../data/analyticsMetrics.js'
import { formatDate } from '../data/adminTime.js'

const props = defineProps({ days: Array })
const step = computed(() => Math.ceil(props.days.reduce((max, day) => Math.max(max, day.amount), 1) / 4))
const container = ref(null)
const containerWidth = ref(0)
let observer

function measureWidth() {
  containerWidth.value = container.value.clientWidth
}

onMounted(() => {
  measureWidth()
  observer = new ResizeObserver(measureWidth)
  observer.observe(container.value)
})
onUnmounted(() => observer?.disconnect())

const width = computed(() => Math.max(490, props.days.length * 7 + 120, containerWidth.value))
const slot = computed(() => (width.value - 120) / props.days.length)
const barWidth = computed(() => Math.min(48, slot.value * .64))
const interval = computed(() => Math.ceil(54 / slot.value))
const height = amount => amount / step.value * 40
</script>

<template>
  <section class="ops-source">
    <h3>일별 결제금액 (원)</h3>
    <p class="ops-muted">테스트 결제 포함 · 환불 제외 · × 수집 전 · ○ 0원</p>
    <div ref="container" class="ops-table-wrap chart">
      <svg :viewBox="'0 0 ' + width + ' 210'" :width="width" height="210" font-size="12px"
           role="img" aria-label="일별 결제금액 막대그래프. 날짜별 금액은 아래 표에서 확인할 수 있습니다.">
        <g v-for="n in [0,1,2,3,4]" :key="n" :transform="'translate(0,' + (176 - n * 40) + ')'">
          <text x="88" y="4" text-anchor="end">{{ format(step * n) }}</text>
          <line x1="96" :x2="width - 24" style="stroke: var(--line)" />
        </g>
        <g v-for="({ date, amount }, i) in days" :key="date" :transform="'translate(' + (96 + (i + .5) * slot) + ',176)'">
          <title>{{ formatDate(date) }} · {{ format(amount, '원') }}</title>
          <rect v-if="amount > 0" :x="-barWidth / 2" :y="-height(amount)" :width="barWidth"
                :height="height(amount)" rx="2" style="fill: var(--brand-strong)" />
          <text v-else y="3" text-anchor="middle">{{ amount === null ? '×' : '○' }}</text>
          <text v-if="i % interval === 0" y="23" text-anchor="middle">{{ date.slice(5) }}</text>
        </g>
      </svg>
    </div>
    <details>
      <summary>일별 금액 표로 보기</summary>
      <div class="ops-table-wrap">
        <table class="ops-table">
          <thead><tr><th>날짜</th><th>결제금액</th></tr></thead>
          <tbody><tr v-for="day in days" :key="day.date">
            <td>{{ formatDate(day.date) }}</td><td>{{ format(day.amount, '원') }}</td>
          </tr></tbody>
        </table>
      </div>
    </details>
  </section>
</template>
