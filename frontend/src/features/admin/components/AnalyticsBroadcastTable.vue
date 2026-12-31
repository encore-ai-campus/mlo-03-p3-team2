<script setup>
import { computed } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { broadcastCell, broadcastColumns, isEmptyMetric, sortedRows } from '../data/analyticsMetrics.js'
import { queryText } from '../../../shared/query'
import { changeQuery } from '../../../shared/routeState'

const props = defineProps({ rows: Array, metric: String, failedShows: Boolean, isLoading: Boolean, period: { type: Object, required: true } })
const router = useRouter()
const route = useRoute()
const statuses = ['방송 전', '방송 중', '집계 전', '집계완료']
const search = computed({
  get: () => queryText(route.query.show_q, { trim: false }),
  set: (show_q) => changeQuery(router, { show_q, rows: null }, { replace: true }),
})
const status = computed({
  get() {
    const value = queryText(route.query.show_status)
    return statuses.includes(value) ? value : ''
  },
  set: (show_status) => changeQuery(router, { show_status, rows: null }),
})
const sort = computed(() => {
  const key = queryText(route.query.sort)
  return broadcastColumns.some(column => column.key === key) ? key : null
})
const descending = computed(() => queryText(route.query.order) !== 'asc')
const limit = computed(() => {
  const rows = Number(queryText(route.query.rows))
  return Number.isInteger(rows) && rows % 20 === 0 ? Math.max(20, Math.min(500, rows)) : 20
})

// 다시 조회할 때는 보이던 행 수만큼 자리를 남긴다.
const skeletonRows = computed(() => Math.max(5, Math.min(filtered.value.length, limit.value)))
const visible = computed(() => broadcastColumns.filter(c => !c.type || props.metric === 'all' || props.metric === c.type))
const filtered = computed(() => {
  const query = search.value.trim().toLowerCase()
  const matches = props.rows.filter(row => row.title.toLowerCase().includes(query) &&
    (props.failedShows || !status.value || row.status === status.value))
  return sortedRows(matches, sort.value, descending.value)
})

function order(key) {
  const direction = sort.value !== key ? 'desc' : descending.value ? 'asc' : null
  changeQuery(router, { sort: direction ? key : null, order: direction, rows: null }, { replace: true })
}

function showMore() {
  changeQuery(router, { rows: Math.min(limit.value + 20, 500) }, { replace: true })
}

function cellClass(row, column) {
  const { key, unit } = column
  if (props.failedShows && ['start', 'duration', 'status'].includes(key)) return ''
  if (isEmptyMetric(row[key])) return 'cell-empty'
  return unit ? 'cell-number' : ''
}

function statisticsRoute(row) {
  return {
    path: `/broadcasts/${encodeURIComponent(row.key)}`,
    query: { panel: 'stats', start_date: props.period.start_date, end_date: props.period.end_date },
  }
}

function openStatistics(event, row) {
  if (event.defaultPrevented || event.target.closest('a') || event.button !== 0 ||
      event.ctrlKey || event.metaKey || event.shiftKey || event.altKey ||
      window.getSelection()?.type === 'Range') return
  router.push(statisticsRoute(row))
}

</script>

<template>
  <h3>방송별 통계</h3>
  <div class="ops-form">
    <label>라이브쇼핑명 검색<input v-model="search" type="search"></label>
    <label v-if="!failedShows">상태
      <select v-model="status">
        <option value="">전체 상태</option>
        <option v-for="item in statuses" :key="item">{{ item }}</option>
      </select>
    </label>
  </div>
  <p role="status" class="ops-muted skeleton-text">검색 결과 {{ filtered.length }}건{{ filtered.length ? '' : ' · 조건에 맞는 방송이 없습니다.' }}
    <small v-if="!sort" class="default-sort">기본 정렬: 방송 중 먼저 · 최신 시작순</small>
  </p>
  <div class="ops-table-wrap">
    <table class="ops-table broadcast-table" aria-label="방송별 통계">
      <thead><tr>
        <th v-for="{ key, label } in visible" :key="key" scope="col"
            :aria-sort="sort !== key ? 'none' : descending ? 'descending' : 'ascending'">
          <button type="button" @click="order(key)">{{ label }} {{ sort !== key ? '↕' : descending ? '↓' : '↑' }}</button>
        </th>
      </tr></thead>
      <tbody>
        <template v-if="isLoading">
          <tr v-for="n in skeletonRows" :key="n">
            <td v-for="col in visible" :key="col.key"><span class="skeleton-line">&nbsp;</span></td>
          </tr>
        </template>
        <tr v-for="row in isLoading ? [] : filtered.slice(0, limit)" :key="row.key" class="broadcast-row"
            @click="openStatistics($event, row)">
          <td v-for="col in visible" :key="col.key" :class="cellClass(row, col)">
            <RouterLink v-if="col.key === 'title'" class="broadcast-link" :to="statisticsRoute(row)"
                        :title="row.title">{{ broadcastCell(row, col, failedShows) }}</RouterLink>
            <template v-else>{{ broadcastCell(row, col, failedShows) }}</template>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
  <button v-if="filtered.length > limit && limit < 500" class="ops-button" @click="showMore">20행 더 보기</button>
</template>

<style scoped>
.default-sort { margin-inline-start: 8px; font-size: 12px; }
.broadcast-table { border-collapse: separate; border-spacing: 0; }
.broadcast-table :is(th, td):first-child {
  position: sticky; left: 0; z-index: 1; border-right: 1px solid var(--admin-line);
}
.broadcast-table td:first-child { background: #fff; }
.broadcast-row { cursor: pointer; }
.broadcast-row:hover, .broadcast-row:hover td:first-child { background: var(--bg-soft); }
.broadcast-link {
  display: block; width: fit-content; max-width: 260px; overflow: hidden;
  text-overflow: ellipsis; white-space: nowrap;
}
.broadcast-row:hover .broadcast-link, .broadcast-link:focus-visible { text-decoration: underline; }
.broadcast-link:focus-visible { outline: 2px solid var(--brand-strong); outline-offset: 2px; }
.cell-empty { color: var(--text-empty); }
.cell-number { color: var(--text); font-weight: 600; }
@media (max-width: 767px) {
  .broadcast-link { max-width: 150px; }
}
</style>
