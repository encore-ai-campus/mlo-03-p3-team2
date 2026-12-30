<script setup>
import { computed, ref, watch } from 'vue'
import { labels, oldestFirst, stages } from '../data/pipelineOverview'
import { formatDateTime, formatRunTime, runYearLabel } from '../data/adminTime'

const props = defineProps({ overview: { type: Object, required: true } })
const runs = computed(() => oldestFirst(props.overview.runs))
const yearLabel = computed(() => runYearLabel(runs.value))
const runsScroll = ref(null)

watch(runsScroll, container => {
  if (container) container.scrollLeft = container.scrollWidth
}, { flush: 'post' })
</script>

<template>
  <div class="flow">
    <article v-for="step in overview.steps" :key="step.key" class="ops-source">
      <h3>{{ stages[step.key].title }}</h3>
      <p class="ops-muted">{{ stages[step.key].tool }} · {{ stages[step.key].cycle }}</p>
      <p>{{ stages[step.key].description }}</p>
      <strong class="ops-source-status" :data-status="step.status">{{ labels[step.status] }}</strong>
      <p class="ops-muted">{{ stages[step.key].time }}<br>{{ formatDateTime(step.last_at) }}</p>
      <template v-if="step.key === 'publish'">
        <span v-if="step.row_count != null">최근 반영 {{ step.row_count }}건</span>
        <p v-if="step.status === 'warning'" class="ops-muted">대상 방송이 없거나 저장되지 않았습니다</p>
      </template>
    </article>
  </div>
  <div class="runs-heading">
    <h3>최근 집계 실행</h3>
    <small v-if="yearLabel" class="ops-muted">{{ yearLabel }}</small>
  </div>
  <p v-if="overview.runs_status === 'unavailable'" class="ops-error">조회 실패</p>
  <p v-else-if="!runs.length" class="ops-muted">실행 기록이 없습니다.</p>
  <div v-else ref="runsScroll" class="ops-table-wrap runs-scroll" tabindex="0" aria-label="최근 집계 실행 가로 스크롤">
    <table class="ops-table runs-table" aria-label="최근 집계 실행">
      <thead>
        <tr>
          <th scope="col">시작 시각</th>
          <th v-for="run in runs" :key="run.started_at" scope="col">{{ formatRunTime(run.started_at) }}</th>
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
.runs-scroll { overflow-x: auto; }
.runs-table { border-collapse: separate; border-spacing: 0; font-size: 12px; }
.runs-table th, .runs-table td { padding-inline: 6px; }
.runs-table th:first-child {
  box-sizing: border-box; min-width: 96px; width: 96px;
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
.flow { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 24px; margin-top: 16px; }
.ops-source { position: relative; font-size: 14px; word-break: keep-all; overflow-wrap: anywhere; }
.ops-source + .ops-source::before { content: '→'; position: absolute; left: -13px; top: 50%; transform: translate(-50%, -50%); color: var(--text-muted); }
[data-status="danger"], [data-status="failed"] { color: var(--danger); }
[data-status="warning"], [data-status="delayed"] { color: var(--warning); }
[data-status="running"] { color: var(--info); }
[data-status="ok"], [data-status="succeeded"] { color: var(--success); }
[data-status="unavailable"], .ops-error { color: var(--text-muted); }
@media (max-width: 980px) {
  .flow { grid-template-columns: 1fr; }
  .ops-source + .ops-source::before { content: '↓'; left: 50%; top: -13px; }
}
</style>
