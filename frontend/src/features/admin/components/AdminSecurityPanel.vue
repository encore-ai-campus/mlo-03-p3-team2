<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { fetchAdminSecurityOverview } from '../api/security.js'
import { formatDateTime } from '../data/adminTime.js'
import {
  formatBytes, number, periodRange, pipelineSteps, posture, serviceName, severityCounts,
  severityLabels, staleMessage, statusLabels, trendBuckets,
} from '../data/security.js'
import SecurityHourlyChart from './SecurityHourlyChart.vue'
import SecurityRuleTable from './SecurityRuleTable.vue'

const periods = [[1, '오늘'], [7, '7일'], [30, '30일']]
const errorHeading = '보안 관제 API에 연결할 수 없습니다.'
const days = ref(1)
const range = ref(periodRange(days.value))
const overview = ref(null)
const loading = ref(true)
const error = ref(null)
const serviceFilter = ref('')
let request
let timer

const summary = computed(() => overview.value?.summary)
const counts = computed(() => severityCounts(overview.value?.sids ?? []))
const headline = computed(() => posture(overview.value, counts.value))
const steps = computed(() => pipelineSteps(overview.value?.pipeline_status.stages ?? []))
const sensorStatus = computed(() => steps.value.find(step => step.key === 'snort')?.status ?? 'unknown')
const goldStatus = computed(() => steps.value.find(step => step.key === 'spark_gold')?.status ?? 'unknown')
const services = computed(() => overview.value?.services ?? [])
const hitServices = computed(() => services.value.filter(row => row.alert_count > 0))
const buckets = computed(() => trendBuckets(overview.value?.hourly ?? [], days.value, range.value))

async function load(period = days.value) {
  const nextRange = periodRange(period)
  if (period !== days.value || range.value.endDate !== nextRange.endDate) {
    overview.value = null
    serviceFilter.value = ''
  }
  days.value = period
  range.value = nextRange
  request?.abort()
  const current = new AbortController()
  request = current
  loading.value = true
  error.value = null
  try {
    const data = await fetchAdminSecurityOverview({ ...nextRange, signal: current.signal })
    if (request === current) {
      overview.value = data
      if (!data.services.some(row => row.target_service === serviceFilter.value)) serviceFilter.value = ''
    }
  } catch (cause) {
    if (request === current) {
      if (cause.status === 401 || cause.status === 403) overview.value = null
      error.value = cause
    }
  } finally {
    if (request === current) loading.value = false
  }
}

onMounted(() => {
  load()
  timer = setInterval(() => { if (!loading.value) load() }, 60000)
})
onUnmounted(() => {
  request?.abort()
  request = null
  clearInterval(timer)
})
</script>

<template>
  <div class="security">
    <div class="security-tools">
      <div class="security-period" role="group" aria-label="조회 기간">
        <button v-for="[period, label] in periods" :key="period" :aria-pressed="days === period"
          @click="load(period)">{{ label }}</button>
      </div>
      <span v-if="overview" class="ops-muted">마지막 집계 {{ formatDateTime(overview.gold_updated_at) }}</span>
      <button class="ops-button" :disabled="loading" @click="load()">새로고침</button>
    </div>
    <div v-if="loading && !overview" role="status" class="security-loading">
      <span class="security-sr-only">보안 관제 데이터를 불러오는 중입니다.</span>
      <div class="analytics-grid core-metrics" aria-hidden="true">
        <div v-for="index in 4" :key="index" class="ops-source security-skeleton"></div>
      </div>
    </div>
    <section v-if="error" class="ops-panel security-card security-error" role="alert">
      <strong>{{ overview ? '보안 집계를 새로고침하지 못했습니다.' : errorHeading }}</strong>
      <p v-if="error.status === 404" class="ops-muted">어드민 백엔드 보안 API(/api/admin/security/overview) 배포 후 데이터가 표시됩니다.</p>
      <p v-else-if="error.message && error.message !== errorHeading" class="ops-muted">{{ error.message }}</p>
      <button class="ops-button" @click="load()">다시 시도</button>
    </section>
    <template v-if="overview">
      <div class="security-posture" role="status">
        <p><span class="security-badge" :data-status="headline[0]">{{ headline[1] }}</span> {{ headline[2] }}</p>
        <p v-if="overview.gold_updated_at && overview.is_stale && summary.total_alerts && headline[2] !== staleMessage"
          class="ops-muted">{{ staleMessage }}</p>
      </div>
      <div class="analytics-grid core-metrics">
        <article class="ops-source">
          <h3>탐지 경보</h3>
          <strong>{{ overview.has_data ? number(summary.total_alerts) + '건' : '수집 전' }}</strong>
          <p v-if="overview.has_data" class="ops-muted">
            높음 {{ number(counts.danger) }}건 · 주의 {{ number(counts.warning) }}건 · 정보 {{ number(counts.info) }}건
          </p>
        </article>
        <article class="ops-source">
          <h3>최다 피격 서비스</h3>
          <strong>{{ !overview.has_data ? '수집 전' : hitServices.length ? serviceName(hitServices[0].target_service) : '없음' }}</strong>
          <p v-if="overview.has_data" class="ops-muted">경보 발생 서비스 {{ number(hitServices.length) }}개</p>
        </article>
        <article class="ops-source">
          <h3>외부 유입 IP</h3>
          <strong>{{ overview.has_data ? number(summary.external_clients) + '개' : '수집 전' }}</strong>
          <p v-if="overview.has_data" class="ops-muted">여러 포트 접근 {{ number(summary.multi_port_clients) }}개</p>
        </article>
        <article class="ops-source">
          <h3>센서·집계 상태</h3>
          <strong v-if="!overview.has_data">수집 전</strong>
          <template v-else>
            <span class="security-badge" :data-status="sensorStatus">센서 {{ statusLabels[sensorStatus] }}</span>
            <span class="security-badge" :data-status="overview.is_stale ? 'degraded' : goldStatus">
              집계 {{ overview.is_stale ? '지연' : statusLabels[goldStatus] }}
            </span>
          </template>
        </article>
      </div>
      <div class="security-charts">
        <section class="ops-panel security-card">
          <h2>{{ days === 1 ? '시간대별' : '일별' }} 경보·연결 추이</h2>
          <SecurityHourlyChart :buckets="buckets" />
        </section>
        <section class="ops-panel security-card">
          <h2>서비스별 탐지 분포</h2>
          <p v-if="!services.length" class="ops-muted">표시할 서비스 집계가 없습니다.</p>
          <button v-for="row in services" :key="row.target_service" class="security-service"
            :aria-pressed="serviceFilter === row.target_service"
            @click="serviceFilter = serviceFilter === row.target_service ? '' : row.target_service">
            <strong>{{ serviceName(row.target_service) }}</strong>
            <span>경보 {{ number(row.alert_count) }}건</span>
            <progress :aria-label="serviceName(row.target_service) + ' 경보 비중'" :value="row.alert_count" :max="summary.total_alerts || 1"></progress>
            <span>연결 {{ number(row.conn_count) }}건</span>
            <progress :aria-label="serviceName(row.target_service) + ' 연결 비중'" :value="row.conn_count" :max="summary.total_connections || 1"></progress>
          </button>
        </section>
      </div>
      <SecurityRuleTable :rows="overview.sids" :service="serviceFilter" @clear-service="serviceFilter = ''" />
      <section class="ops-panel security-card">
        <h2 id="security-clients">외부 유입 IP</h2>
        <p class="ops-muted">한 IP가 하루에 두 개 이상의 포트로 접속하면 주의로 표시합니다. 80에서 443으로 이동하는 일반 접속도 포함될 수 있습니다.</p>
        <p v-if="summary.external_clients > overview.inbound_clients.length" class="ops-muted">
          전체 {{ number(summary.external_clients) }}개 중 상위 {{ number(overview.inbound_clients.length) }}개
        </p>
        <div v-if="overview.inbound_clients.length" tabindex="0" role="region" aria-labelledby="security-clients" class="security-table-wrap">
          <table class="ops-table">
            <thead><tr><th scope="col">IP</th><th scope="col">연결 수</th><th scope="col">하루 최대 접근 포트 수</th>
              <th scope="col">받은 양</th><th scope="col">보낸 양</th><th scope="col">최근 접속</th></tr></thead>
            <tbody>
              <tr v-for="row in overview.inbound_clients" :key="row.orig_h">
                <th scope="row">{{ row.orig_h }}</th><td>{{ number(row.conn_count) }}</td>
                <td>{{ number(row.distinct_ports) }} <span v-if="row.distinct_ports >= 2" class="security-badge" data-status="warning">주의</span></td>
                <td>{{ formatBytes(row.orig_bytes) }}</td><td>{{ formatBytes(row.resp_bytes) }}</td>
                <td>{{ formatDateTime(row.last_seen_at) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="ops-muted">표시할 외부 유입 IP가 없습니다.</p>
      </section>
      <section class="ops-panel security-card">
        <h2>수집 상태</h2>
        <ol class="security-steps">
          <li v-for="step in steps" :key="step.key">
            <b>{{ step.label }}</b>
            <span class="security-badge" :data-status="step.status">{{ step.statusLabel }}</span>
            <span class="ops-muted">{{ step.detail }}</span>
          </li>
        </ol>
      </section>
    </template>
  </div>
</template>
