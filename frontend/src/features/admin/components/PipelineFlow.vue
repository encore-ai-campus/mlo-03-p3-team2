<script setup>
import { computed } from 'vue'
import { formatKst, labels, oldestFirst, stages } from '../data/pipelineOverview'

const props = defineProps({ overview: { type: Object, required: true } })
const runs = computed(() => oldestFirst(props.overview.runs))
</script>

<template>
  <div class="flow">
    <article v-for="step in overview.steps" :key="step.key" class="ops-source">
      <h3>{{ stages[step.key].title }}</h3>
      <p class="ops-muted">{{ stages[step.key].tool }} · {{ stages[step.key].cycle }}</p>
      <p>{{ stages[step.key].description }}</p>
      <strong class="ops-source-status" :data-status="step.status">{{ labels[step.status] }}</strong>
      <p class="ops-muted">{{ stages[step.key].time }}<br>{{ formatKst(step.last_at) }}</p>
      <template v-if="step.key === 'publish'">
        <span v-if="step.row_count != null">최근 반영 {{ step.row_count }}건</span>
        <p v-if="step.status === 'warning'" class="ops-muted">대상 방송이 없거나 저장되지 않았습니다</p>
      </template>
    </article>
  </div>
  <h3>최근 집계 실행</h3>
  <p v-if="overview.runs_status === 'unavailable'" class="ops-error">조회 실패</p>
  <p v-else-if="!runs.length" class="ops-muted">실행 기록이 없습니다.</p>
  <div v-else class="ops-table-wrap">
    <table class="ops-table" aria-label="최근 집계 실행">
      <thead>
        <tr>
          <th scope="col">시작 시각</th>
          <th v-for="run in runs" :key="run.started_at" scope="col">{{ formatKst(run.started_at) }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="key in ['silver', 'gold']" :key="key">
          <th scope="row">{{ stages[key].title }}</th>
          <td v-for="run in runs" :key="run.started_at" :data-status="run[key]">{{ labels[run[key]] }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.flow + h3 { margin: 24px 0 12px; }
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
