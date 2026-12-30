<script setup>
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { broadcastCell, broadcastColumns, sortedRows } from '../data/analyticsMetrics.js'

const props = defineProps({ rows: Array, metric: String, failedShows: Boolean, isLoading: Boolean, period: { type: Object, required: true } })
const search = ref('')
const status = ref('')
const sort = ref('start')
const descending = ref(true)
const limit = ref(20)
watch([search, status, sort, descending], () => { limit.value = 20 })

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
  descending.value = key === sort.value && !descending.value
  sort.value = key
}

</script>

<template>
  <h3>방송별 통계</h3>
  <div class="ops-form">
    <label>라이브쇼핑명 검색<input v-model="search" type="search"></label>
    <label v-if="!failedShows">상태
      <select v-model="status">
        <option value="">전체 상태</option>
        <option v-for="item in ['방송 전', '방송 중', '집계 전', '집계완료']" :key="item">{{ item }}</option>
      </select>
    </label>
  </div>
  <p role="status" class="ops-muted skeleton-text">검색 결과 {{ filtered.length }}건{{ filtered.length ? '' : ' · 조건에 맞는 방송이 없습니다.' }}</p>
  <div class="ops-table-wrap">
    <table class="ops-table" aria-label="방송별 통계">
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
        <tr v-for="row in isLoading ? [] : filtered.slice(0, limit)" :key="row.key" class="broadcast-row">
          <td v-for="col in visible" :key="col.key">
            <RouterLink v-if="col.key === 'title'" class="broadcast-link" :to="{
              path: `/broadcasts/${encodeURIComponent(row.key)}`,
              query: { panel: 'stats', start_date: period.start_date, end_date: period.end_date },
            }">{{ broadcastCell(row, col, failedShows) }}</RouterLink>
            <template v-else>{{ broadcastCell(row, col, failedShows) }}</template>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
  <button v-if="filtered.length > limit" class="ops-button" @click="limit += 20">20행 더 보기</button>
</template>

<style scoped>
.broadcast-row { position: relative; }
.broadcast-link::after { position: absolute; inset: 0; content: ''; }
.broadcast-row:hover { background: var(--bg-soft); }
.broadcast-row:hover .broadcast-link, .broadcast-link:focus-visible { text-decoration: underline; }
.broadcast-link:focus-visible::after { outline: 2px solid var(--brand-strong); outline-offset: -2px; }
</style>
