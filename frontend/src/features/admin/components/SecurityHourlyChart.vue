<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { formatBytes, number } from '../data/security.js'

const props = defineProps({ buckets: Array })
const fields = [['alerts', '경보 건수'], ['bytes', '연결 트래픽']]
const metric = ref('alerts')
const container = ref(null)
const width = ref(320)
let observer
let resizeFrame
onMounted(() => {
  observer = new ResizeObserver(([entry]) => {
    const nextWidth = Math.max(1, entry.contentRect.width)
    if (nextWidth === width.value) return
    cancelAnimationFrame(resizeFrame)
    resizeFrame = requestAnimationFrame(() => { width.value = nextWidth })
  })
  observer.observe(container.value)
})
onUnmounted(() => {
  observer?.disconnect()
  if (resizeFrame != null) cancelAnimationFrame(resizeFrame)
})

const format = value => metric.value === 'bytes' ? formatBytes(value) : number(value) + '건'
const peak = computed(() => Math.max(1, ...props.buckets.map(bucket => bucket.value?.[metric.value] ?? 0)))
const spacing = computed(() => width.value / props.buckets.length)
const labelEvery = computed(() => Math.ceil(42 / spacing.value))
const x = index => (index + 0.5) * spacing.value
const height = value => 240 * value / peak.value
</script>

<template>
  <div ref="container" class="security-chart">
    <div class="security-chips" role="group" aria-label="추이 지표">
      <button v-for="[field, label] in fields" :key="field" :aria-pressed="metric === field"
        @click="metric = field">{{ label }}</button>
    </div>
    <svg role="img" :aria-label="fields.find(([field]) => field === metric)[1] + ' 추이 (KST)'"
      :viewBox="`0 0 ${width} 288`">
      <line x1="0" :x2="width" y1="256" y2="256" stroke="var(--admin-line)" />
      <g v-for="(bucket, index) in buckets" :key="bucket.key" :transform="`translate(${x(index)},0)`">
        <template v-if="bucket.value">
          <rect :x="-spacing * .32" :y="256 - height(bucket.value[metric])"
            :width="spacing * .64" :height="height(bucket.value[metric])"
            :fill="metric === 'alerts' ? 'var(--danger)' : 'var(--info)'">
            <title>{{ bucket.label }} {{ format(bucket.value[metric]) }}</title>
          </rect>
        </template>
        <text v-else y="253" text-anchor="middle">×<title>{{ bucket.label }} 집계 없음</title></text>
        <text v-if="index % labelEvery === 0" y="277" text-anchor="middle"
          :x="Math.max(15, Math.min(width - 15, x(index))) - x(index)">{{ bucket.label }}</text>
      </g>
    </svg>
    <p v-if="!buckets.some(bucket => bucket.value)" class="ops-muted">표시할 시간대별 추이 데이터가 없습니다.</p>
    <p class="ops-muted">KST · × 집계 없음</p>
    <details>
      <summary>추이 데이터 표</summary>
      <div class="security-table-wrap" tabindex="0" role="region" aria-label="추이 데이터">
        <table class="ops-table">
          <thead><tr><th scope="col">시각 (KST)</th><th scope="col">경보 건수</th><th scope="col">연결 트래픽</th></tr></thead>
          <tbody>
            <tr v-for="bucket in buckets" :key="bucket.key">
              <th scope="row">{{ bucket.label }}</th>
              <td v-if="bucket.value">{{ number(bucket.value.alerts) }}</td>
              <td v-if="bucket.value">{{ formatBytes(bucket.value.bytes) }}</td>
              <td v-else colspan="2">× 집계 없음</td>
            </tr>
          </tbody>
        </table>
      </div>
    </details>
  </div>
</template>
