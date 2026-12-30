<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { fetchPipelineOverview, fetchPipelineStatus } from '../api/analytics'
import { dangerMessage, formatKst } from '../data/pipelineOverview'
import LoadingSpinner from '../../../shared/components/LoadingSpinner.vue'
import PipelineFlow from './PipelineFlow.vue'
import PipelineHealth from './PipelineHealth.vue'
import StorageCapacity from './StorageCapacity.vue'
import AdminSavedItems from './AdminSavedItems.vue'

const defaultMonitor = { source: 'hdfs', job_name: '', is_enabled: true }
const sourceNames = { hdfs: 'HDFS 저장소', yarn: 'YARN 작업 관리', spark: 'Spark 실행 이력' }
const labels = { ok: '응답 정상', not_configured: '연결 설정 없음', unavailable: '조회 실패' }
const sources = ref(null)
const sourcesByKey = computed(() => Object.fromEntries((sources.value ?? []).map((source) => [source.source, source])))
const overview = ref(null)
const overviewError = ref('')
const warning = computed(() => dangerMessage(overview.value?.storages ?? []))
let timer
const isLoading = ref(false)
const isFirstLoad = ref(true)
const error = ref('')
const lifetime = new AbortController()
const dateTime = new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul', dateStyle: 'short', timeStyle: 'medium' })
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

async function refresh() {
  if (isLoading.value) return
  isLoading.value = true
  await Promise.all([
    load(fetchPipelineOverview, overview, overviewError),
    load(fetchPipelineStatus, sources, error),
  ])
  isLoading.value = false
  isFirstLoad.value = false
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
  <p v-if="warning" class="capacity-alert" role="alert">{{ warning }}</p>
  <section class="ops-panel" aria-labelledby="flow-heading">
    <div class="ops-panel-heading">
      <h2 id="flow-heading">데이터 처리 흐름</h2>
      <button class="ops-button" type="button" :disabled="isLoading" @click="refresh">{{ isLoading ? '확인 중…' : '새로고침' }}</button>
    </div>
    <template v-if="isFirstLoad && !overview">
      <span class="loading-status" role="status">처리 흐름과 클러스터 상태를 확인하는 중</span>
      <div class="pipeline-loading pipeline-loading--flow skeleton-box"><LoadingSpinner /></div>
    </template>
    <p v-if="overviewError" class="ops-error" role="alert">{{ overviewError }}</p>
    <template v-if="overview">
      <p class="ops-muted">확인 {{ formatKst(overview.checked_at) }} · 60초마다 자동 갱신</p>
      <PipelineFlow :overview="overview" />
    </template>
  </section>
  <template v-if="isFirstLoad && !overview">
    <div class="ops-panel pipeline-loading pipeline-loading--health skeleton-box" aria-hidden="true" />
    <div class="ops-panel pipeline-loading pipeline-loading--storage skeleton-box" aria-hidden="true" />
  </template>
  <PipelineHealth v-if="overview?.lags && overview?.hdfs" :lags="overview.lags" :hdfs="overview.hdfs" />
  <StorageCapacity v-if="overview" :storages="overview.storages" />
  <section class="ops-panel" aria-labelledby="pipeline-heading">
    <div class="ops-panel-heading">
      <h2 id="pipeline-heading">클러스터 현황</h2>
    </div>
    <p v-if="sources?.length === 0" class="ops-muted">등록된 클러스터가 없습니다.</p>
    <p v-if="error" class="ops-error" role="alert">{{ error }}</p>
    <div class="ops-source-grid">
      <template v-if="isFirstLoad && !sources">
        <div v-for="n in 3" :key="n" class="pipeline-loading skeleton-box" aria-hidden="true" />
      </template>
      <article v-for="source in sources" :key="source.source" class="ops-source">
        <h3>{{ sourceNames[source.source] }}</h3>
        <p class="ops-source-status" :data-status="source.status">{{ labels[source.status] }}</p>
        <p v-if="source.checked_at" class="ops-muted">확인 {{ dateTime.format(new Date(source.checked_at)) }} KST</p>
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
          <details v-else open>
            <summary>최근 실행 {{ source.applications.length }}건</summary>
            <ul class="ops-runs">
              <li v-for="app in source.applications" :key="app.application_id">
                <strong>{{ app.name }}</strong>
                <span class="ops-muted">{{ dateTime.format(app.started_at_ms) }} · {{ app.is_completed ? '종료 기록 있음' : '완료 기록 없음' }}</span>
              </li>
            </ul>
          </details>
        </template>
      </article>
    </div>
  </section>
  <AdminSavedItems kind="monitors" :defaults="defaultMonitor" :sources="sourcesByKey" />
</template>

<style scoped>
/* 정상 응답일 때의 높이에 맞춰 아래 내용이 밀리지 않게 한다. */
.pipeline-loading { position: relative; min-height: 238px; border-radius: 10px; }
.pipeline-loading--flow { min-height: 512px; }
.pipeline-loading--health { min-height: 404px; }
.pipeline-loading--storage { min-height: 322px; }
@media (max-width: 767px) {
  .pipeline-loading { min-height: 108px; }
  .pipeline-loading--flow { min-height: 1348px; }
  .pipeline-loading--health { min-height: 640px; }
  .pipeline-loading--storage { min-height: 672px; }
}
.capacity-alert { margin: 0 0 16px; padding: 16px; border: 1px solid color-mix(in srgb, var(--danger) 25%, transparent); border-radius: 10px; background: var(--danger-bg); color: var(--danger); font-weight: 700; }
</style>
