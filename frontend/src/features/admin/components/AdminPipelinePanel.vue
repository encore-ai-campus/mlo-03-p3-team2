<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { fetchPipelineOverview, fetchPipelineStatus } from '../api/analytics'
import { dangerMessage, storageDisplayNames } from '../data/pipelineOverview'
import { formatDateTime } from '../data/adminTime'
import LoadingSpinner from '../../../shared/components/LoadingSpinner.vue'
import PipelineFlow from './PipelineFlow.vue'
import PipelineHealth from './PipelineHealth.vue'
import StorageCapacity from './StorageCapacity.vue'
const sourceNames = { hdfs: 'HDFS 저장소', yarn: 'YARN 작업 관리', spark: 'Spark 실행 이력' }
const labels = { ok: '응답 정상', not_configured: '연결 설정 없음', unavailable: '조회 실패' }
const sources = ref(null)
const overview = ref(null)
const overviewError = ref('')
const storages = computed(() => overview.value?.storages ?? [])
const displayStorages = computed(() => storageDisplayNames(storages.value)
  .filter(item => item.key !== 'recording'))
const warning = computed(() => dangerMessage(storages.value))
let timer
let pendingRefresh
const isRefreshing = ref(false)
const isFirstLoad = ref(true)
const error = ref('')
const lifetime = new AbortController()
const number = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 1 })

function bytes(value) {
  return `${number.format(value / 1024 ** 3)} GiB`
}

async function load(fetchData, result, message) {
  try {
    const data = await fetchData(lifetime.signal)
    if (data == null) throw new Error('응답을 읽을 수 없습니다.')
    result.value = data
    message.value = ''
  } catch (err) {
    if (lifetime.signal.aborted) return
    message.value = result.value ? '갱신 실패로 이전 값을 표시합니다. ' + err.message : err.message
  }
}

function refresh() {
  pendingRefresh ??= Promise.all([
    load(fetchPipelineOverview, overview, overviewError),
    load(fetchPipelineStatus, sources, error),
  ]).finally(() => {
    pendingRefresh = null
    isFirstLoad.value = false
  })
  return pendingRefresh
}

async function refreshManually() {
  isRefreshing.value = true
  try {
    await refresh()
  } finally {
    isRefreshing.value = false
  }
}

onMounted(() => {
  refresh()
  timer = setInterval(refresh, 60000)
})
onUnmounted(() => {
  clearInterval(timer)
  lifetime.abort()
})
</script>

<template>
  <div class="pipeline">
    <p v-if="warning" class="capacity-alert" role="alert">{{ warning }}</p>
    <section class="ops-panel" aria-labelledby="flow-heading">
      <div class="ops-panel-heading">
        <h2 id="flow-heading">데이터 처리 흐름</h2>
        <button class="ops-button refresh-button" type="button" :disabled="isRefreshing"
                :aria-busy="isRefreshing || undefined" @click="refreshManually">
          <span class="refresh-icon" :class="{ spinning: isRefreshing }" aria-hidden="true"></span>
          새로고침
        </button>
      </div>
      <template v-if="isFirstLoad && !overview">
        <span class="loading-status" role="status">처리 흐름과 클러스터 상태를 확인하는 중</span>
        <div class="pipeline-loading pipeline-loading--flow skeleton-box"><LoadingSpinner /></div>
      </template>
      <p v-if="overviewError" class="ops-error" role="alert">{{ overviewError }}</p>
      <template v-if="overview">
        <p class="ops-muted">확인 {{ formatDateTime(overview.checked_at) }} · 60초마다 자동 갱신</p>
        <PipelineFlow :overview="overview" />
      </template>
    </section>
    <template v-if="isFirstLoad && !overview">
      <div class="ops-panel pipeline-loading pipeline-loading--health skeleton-box" aria-hidden="true" />
      <div class="ops-panel pipeline-loading pipeline-loading--storage skeleton-box" aria-hidden="true" />
    </template>
    <PipelineHealth v-if="overview?.lags && overview?.hdfs" :lags="overview.lags" :hdfs="overview.hdfs" />
    <StorageCapacity v-if="overview" :storages="displayStorages" />
    <section class="ops-panel" aria-labelledby="pipeline-heading">
      <div class="ops-panel-heading">
        <h2 id="pipeline-heading">클러스터 현황</h2>
      </div>
      <p v-if="sources?.length === 0" class="ops-muted">등록된 클러스터가 없습니다.</p>
      <p v-if="error" class="ops-error" role="alert">{{ error }}</p>
      <div class="ops-source-grid cluster-grid">
        <template v-if="isFirstLoad && !sources">
          <div v-for="n in 3" :key="n" class="pipeline-loading skeleton-box" aria-hidden="true" />
        </template>
        <article v-for="source in sources" :key="source.source" class="ops-source"
                 :class="{ 'spark-source': source.source === 'spark' }">
          <div class="ops-source-heading">
            <h3>{{ sourceNames[source.source] }}</h3>
            <p class="ops-source-status" :data-status="source.status">{{ labels[source.status] }}</p>
          </div>
          <p v-if="source.checked_at" class="ops-muted">
            확인 {{ formatDateTime(source.checked_at) }}<template v-if="source.source === 'spark' && source.status === 'ok' && source.applications.length"> · 최근 실행 {{ source.applications.length }}건</template>
          </p>
          <dl v-if="source.source === 'hdfs' && source.status === 'ok'">
            <div><dt>활성 DataNode</dt><dd>{{ source.metrics.live_nodes }}</dd></div>
            <div><dt>전체 용량</dt><dd>{{ bytes(source.metrics.capacity_bytes) }}</dd></div>
            <div><dt>DFS 사용량</dt><dd>{{ bytes(source.metrics.used_bytes) }}</dd></div>
            <div><dt>남은 용량</dt><dd>{{ bytes(source.metrics.free_bytes) }}</dd></div>
          </dl>
          <dl v-if="source.source === 'yarn' && source.status === 'ok'">
            <div><dt>활성 노드 / 전체</dt><dd>{{ source.metrics.active_nodes }} / {{ source.metrics.total_nodes }}</dd></div>
            <div><dt>실행 중</dt><dd>{{ source.metrics.running_apps }}</dd></div>
            <div><dt>대기</dt><dd>{{ source.metrics.pending_apps }}</dd></div>
            <div><dt>실패 누계</dt><dd>{{ source.metrics.failed_apps }}</dd></div>
          </dl>
          <template v-if="source.source === 'spark' && source.status === 'ok'">
            <p v-if="!source.applications.length" class="ops-muted">기록된 실행 이력이 없습니다.</p>
            <ul v-else class="ops-runs" tabindex="0" aria-label="최근 Spark 실행 이력">
              <li v-for="app in source.applications" :key="app.application_id">
                <strong :title="app.name">{{ app.name }}</strong>
                <span class="ops-muted">{{ formatDateTime(app.started_at_ms) }} · {{ app.is_completed ? '종료 기록 있음' : '완료 기록 없음' }}</span>
              </li>
            </ul>
          </template>
        </article>
      </div>
    </section>
  </div>
</template>

<style scoped>
.cluster-grid .ops-source-status::before {
  content: ''; display: inline-block; width: 9px; height: 9px; border-radius: 50%;
  background: currentColor; margin-right: 8px;
}
.pipeline .cluster-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); align-items: stretch; }
.cluster-grid .ops-source { min-height: 246px; }
.spark-source { contain: size; display: flex; flex-direction: column; }
.ops-runs {
  box-sizing: border-box; flex: 0 0 138px; height: 138px; overflow-y: auto;
  scroll-snap-type: y mandatory; list-style: none; margin: 0; padding: 0;
}
.ops-runs li {
  box-sizing: border-box; height: 46px; display: grid; align-content: center;
  padding: 4px 0; font-size: 13px; border-bottom: 1px solid var(--line); scroll-snap-align: start;
}
.ops-runs strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ops-runs .ops-muted { margin: 0; }
.refresh-button {
  position: relative; width: 106px; padding: 0 26px; text-align: center;
  color: var(--success); background: var(--success-bg);
  border-color: color-mix(in srgb, var(--success) 25%, var(--success-bg));
}
.pipeline .refresh-button:hover:not(:disabled) {
  background: color-mix(in srgb, var(--success) 10%, var(--success-bg));
  border-color: var(--success);
}
.pipeline .refresh-button:disabled { cursor: wait; }
.pipeline .refresh-button:focus-visible { outline: 2px solid var(--success); outline-offset: 2px; }
.refresh-icon {
  position: absolute; top: calc(50% - 6px); left: 9px;
  box-sizing: border-box; width: 12px; height: 12px;
  border: 2px solid currentColor; border-right-color: transparent; border-radius: 50%; visibility: hidden;
}
.refresh-icon.spinning { visibility: visible; animation: refresh-spin .7s linear infinite; }
@keyframes refresh-spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) {
  .refresh-icon.spinning { animation: none; }
}
/* 정상 응답일 때의 높이에 맞춰 아래 내용이 밀리지 않게 한다. */
.pipeline-loading { position: relative; min-height: 246px; border-radius: 10px; }
.pipeline-loading--flow { min-height: 512px; }
.pipeline-loading--health { min-height: 404px; }
.pipeline-loading--storage { min-height: 292px; }
@media (max-width: 767px) {
  .pipeline .cluster-grid { grid-template-columns: minmax(0, 1fr); grid-auto-rows: 1fr; }
  .pipeline-loading--flow { min-height: 1348px; }
  .pipeline-loading--health { min-height: 640px; }
  .pipeline-loading--storage { min-height: 510px; }
}
.capacity-alert { margin: 0 0 16px; padding: 16px; border: 1px solid color-mix(in srgb, var(--danger) 25%, transparent); border-radius: 10px; background: var(--danger-bg); color: var(--danger); font-weight: 700; }
</style>
