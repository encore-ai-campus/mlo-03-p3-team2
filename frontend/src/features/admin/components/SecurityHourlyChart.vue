<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'

const props = defineProps({ rows: Array })
const container = ref(null)
const width = ref(320)
let observer
onMounted(() => {
  observer = new ResizeObserver(([entry]) => { width.value = Math.max(220, entry.contentRect.width) })
  observer.observe(container.value)
})
onUnmounted(() => observer?.disconnect())

const hours = computed(() => {
  const totals = new Map()
  for (const row of props.rows) {
    if (!row.event_date || row.hour_kst == null) continue
    const time = Date.parse(`${row.event_date}T${String(row.hour_kst).padStart(2, '0')}:00:00+09:00`)
    if (!Number.isFinite(time)) continue
    const hour = totals.get(time) ?? { time, label: `${row.event_date.slice(5)} ${row.hour_kst}시`, alerts: 0, connections: 0 }
    hour.alerts += row.alert_count ?? 0
    hour.connections += row.conn_count ?? 0
    totals.set(time, hour)
  }
  return [...totals.values()].sort((a, b) => a.time - b.time)
})
const peak = computed(() => Math.max(1, ...hours.value.flatMap(hour => [hour.alerts, hour.connections])))
function x(time) {
  const first = hours.value[0].time
  const range = hours.value.at(-1).time - first
  return range ? 48 + (width.value - 86) * (time - first) / range : width.value / 2
}
const y = value => 158 - 136 * value / peak.value
const ticks = computed(() => {
  const labels = []
  for (const hour of hours.value) {
    if (!labels.length || x(hour.time) - x(labels.at(-1).time) >= 90) labels.push(hour)
  }
  return labels
})
</script>

<template>
  <div ref="container" class="security-chart">
    <p v-if="!hours.length" class="ops-muted">표시할 시간대별 추이 데이터가 없습니다.</p>
    <template v-else>
      <p><span>경보</span> <span>연결</span> · KST</p>
      <svg role="img" aria-label="시간대별 경보·연결 추이" :viewBox="`0 0 ${width} 192`">
        <title>시간대별 경보·연결 추이 (KST)</title>
        <g v-for="value in [0, peak]" :key="value">
          <text x="0" :y="y(value) + 4">{{ value.toLocaleString('ko-KR') }}</text>
          <line x1="44" :x2="width" :y1="y(value)" :y2="y(value)" stroke="var(--admin-line)" />
        </g>
        <text v-for="hour in ticks" :key="hour.time" :x="x(hour.time)" y="184" text-anchor="middle">{{ hour.label }}</text>
        <g v-for="field in ['connections', 'alerts']" :key="field" :color="field === 'alerts' ? 'var(--danger)' : 'var(--info)'">
          <polyline fill="none" stroke="currentColor" stroke-width="2"
            :points="hours.map(hour => x(hour.time) + ',' + y(hour[field])).join(' ')" />
          <circle v-for="hour in hours" :key="hour.time" :cx="x(hour.time)" :cy="y(hour[field])"
            :r="hours.length > 48 ? 1 : 3" fill="currentColor">
            <title>{{ hour.label }} 경보 {{ hour.alerts }}건 · 연결 {{ hour.connections }}건</title>
          </circle>
        </g>
      </svg>
    </template>
  </div>
</template>
