<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { labels, recentRunsOldestFirst, stages } from '../data/pipelineOverview'
import { formatDateTime, runTimeTitles, runYearLabel } from '../data/adminTime'

const props = defineProps({ overview: { type: Object, required: true } })
const runs = computed(() => recentRunsOldestFirst(props.overview.runs))
const yearLabel = computed(() => runYearLabel(runs.value))
const scrollArea = ref(null)
const visibleColumns = ref([-1, -1])
const titles = computed(() => runTimeTitles(runs.value, ...visibleColumns.value))
const fullTimes = computed(() => runs.value.map(run => formatDateTime(run.started_at)))

function updateVisibleColumns() {
  const area = scrollArea.value
  if (!area) return
  const [sticky, ...headers] = area.querySelectorAll('thead th')
  const viewportLeft = area.getBoundingClientRect().left + area.clientLeft
  const left = Math.max(viewportLeft, sticky.getBoundingClientRect().right)
  const right = viewportLeft + area.clientWidth
  let first = -1
  let last = -1
  headers.forEach((header, index) => {
    const bounds = header.getBoundingClientRect()
    if (bounds.left >= left && bounds.right <= right) {
      if (first === -1) first = index
      last = index
    }
  })
  visibleColumns.value = [first, last]
}

watch(scrollArea, (area, _, onCleanup) => {
  visibleColumns.value = [-1, -1]
  if (!area) return
  const observer = new ResizeObserver(updateVisibleColumns)
  observer.observe(area)
  observer.observe(area.querySelector('table'))
  onCleanup(() => observer.disconnect())
  area.scrollLeft = area.scrollWidth - area.clientWidth
  updateVisibleColumns()
}, { flush: 'post' })

watch(runs, async () => {
  const area = scrollArea.value
  if (!area) return
  const wasAtEnd = area.scrollWidth - area.clientWidth - area.scrollLeft <= 1
  await nextTick()
  if (area !== scrollArea.value) return
  if (wasAtEnd) area.scrollLeft = area.scrollWidth - area.clientWidth
  updateVisibleColumns()
})
</script>

<template>
  <div class="flow">
    <article v-for="step in overview.steps" :key="step.key" class="ops-source">
      <div class="ops-source-heading">
        <h3>{{ stages[step.key].title }}</h3>
        <small class="cycle-badge">{{ stages[step.key].cycle }}</small>
      </div>
      <p class="ops-muted">{{ stages[step.key].tool }}</p>
      <p>{{ stages[step.key].description }}</p>
      <div class="flow-status">
        <strong class="ops-source-status" :data-status="step.status">{{ labels[step.status] }}</strong>
        <small v-if="step.key === 'publish' && step.row_count != null" class="ops-muted">
          최근 반영 {{ step.row_count }}건
        </small>
      </div>
      <p class="ops-muted flow-time">{{ stages[step.key].time }}<br>{{ formatDateTime(step.last_at) }}</p>
      <p v-if="step.key === 'publish' && step.status === 'warning'" class="ops-muted flow-warning">
        대상 방송이 없거나 저장되지 않았습니다
      </p>
    </article>
  </div>
  <div class="runs-heading">
    <h3>최근 집계 실행</h3>
    <small v-if="yearLabel" class="ops-muted">{{ yearLabel }}</small>
  </div>
  <p v-if="overview.runs_status === 'unavailable'" class="ops-error">조회 실패</p>
  <p v-else-if="!runs.length" class="ops-muted">실행 기록이 없습니다.</p>
  <div v-else ref="scrollArea" class="ops-table-wrap runs-scroll" tabindex="0"
       aria-label="최근 집계 실행 가로 스크롤" @scroll.passive="updateVisibleColumns">
    <table class="ops-table runs-table" :style="{ '--run-count': runs.length }" aria-label="최근 집계 실행">
      <thead>
        <tr>
          <th scope="col">시작 시각</th>
          <th v-for="(run, index) in runs" :key="run.started_at" scope="col"
              :title="fullTimes[index]" :aria-label="fullTimes[index]">{{ titles[index] }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="key in ['silver', 'gold']" :key="key">
          <th scope="row">{{ stages[key].title }}</th>
          <td v-for="run in runs" :key="run.started_at">
            <span class="run-status" :data-status="run[key]">{{ labels[run[key]] }}</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.runs-heading { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin: 24px 0 12px; }
.runs-heading h3 { margin: 0; }
.runs-heading small { font-size: 12px; white-space: nowrap; }
.runs-scroll { overflow-x: auto; overflow-anchor: none; }
.runs-table {
  table-layout: fixed; border-collapse: separate; border-spacing: 0; font-size: 12px;
  width: clamp(calc(96px + 84px * var(--run-count)), 100%, calc(96px + 100px * var(--run-count)));
}
.runs-table th, .runs-table td { padding-inline: 6px; }
.runs-table th:not(:first-child), .runs-table td {
  box-sizing: border-box; min-width: 84px; width: 84px; text-align: center;
}
.runs-table th:first-child {
  box-sizing: border-box; min-width: 96px; width: 96px; text-align: left;
  position: sticky; left: 0; z-index: 1;
  background: var(--bg-soft); border-right: 1px solid var(--line);
}
.run-status {
  display: inline-block; padding: 2px 8px; border-radius: 8px;
  font-size: 12px; white-space: nowrap; color: var(--neutral); background: var(--neutral-bg);
}
.run-status[data-status="succeeded"] { color: var(--success); background: var(--success-bg); }
.run-status[data-status="failed"] { color: var(--danger); background: var(--danger-bg); }
.run-status[data-status="running"] { color: var(--info); background: var(--info-bg); }
.cycle-badge { padding: 2px 6px; border-radius: 8px; color: var(--info); background: var(--info-bg); font-size: 11px; font-weight: 650; white-space: nowrap; }
.flow {
  --step-rows: minmax(28px, auto) minmax(20px, auto) minmax(42px, auto) minmax(24px, auto) minmax(36px, auto);
  display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 4px 24px; margin-top: 16px;
}
.ops-source {
  position: relative; display: grid; row-gap: 4px; padding-inline: 12px;
  font-size: 14px; word-break: keep-all; overflow-wrap: anywhere;
}
.ops-source :is(h3, p, .ops-muted) { margin: 0; }
.ops-source-heading { align-items: center; gap: 4px; min-height: 28px; }
.flow-status { display: flex; align-items: center; justify-content: space-between; gap: 4px; }
.flow-status strong { white-space: nowrap; }
.flow-status small { font-size: 11px; text-align: right; }
.flow-time { align-self: end; min-height: 36px; }
.ops-source + .ops-source::before { content: '→'; position: absolute; left: -13px; top: 50%; transform: translate(-50%, -50%); color: var(--text-muted); }
[data-status="danger"], [data-status="failed"] { color: var(--danger); }
[data-status="warning"], [data-status="delayed"] { color: var(--warning); }
[data-status="running"] { color: var(--info); }
[data-status="ok"], [data-status="succeeded"] { color: var(--success); }
[data-status="unavailable"], .ops-error { color: var(--text-muted); }
@media (width > 980px) {
  .flow { grid-template-rows: var(--step-rows); }
  .flow:has(.flow-warning) { grid-template-rows: var(--step-rows) auto; }
  .flow .ops-source { grid-row: span 5; grid-template-rows: subgrid; }
  .flow:has(.flow-warning) .ops-source { grid-row: span 6; }
}
@media (max-width: 980px) {
  .flow { grid-template-columns: minmax(0, 1fr); row-gap: 24px; }
  .flow .ops-source { grid-template-rows: var(--step-rows); }
  .ops-source + .ops-source::before { content: '↓'; left: 50%; top: -13px; }
}
</style>
