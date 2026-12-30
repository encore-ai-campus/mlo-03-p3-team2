<script setup>
import { computed, ref, watch } from 'vue'
import { format, sortedRows } from '../data/analyticsMetrics.js'
import { formatKst } from '../data/pipelineOverview.js'

const props = defineProps({ rows: Array, metric: String, failedShows: Boolean, isLoading: Boolean })
const search = ref('')
const status = ref('')
const sort = ref('start')
const descending = ref(true)
const limit = ref(20)
watch([search, status, sort, descending], () => { limit.value = 20 })

const columns = [
  { key: 'title', label: '라이브쇼핑명' },
  { key: 'start', label: '시작 시각(KST)' },
  { key: 'duration', label: '진행 시간', unit: '시간' },
  { key: 'gross', label: '총결제액', unit: '원', type: 'sales' },
  { key: 'refund', label: '환불액', unit: '원', type: 'sales' },
  { key: 'amount', label: '결제금액', unit: '원', type: 'sales' },
  { key: 'orders', label: '주문 수', unit: '건', type: 'sales' },
  { key: 'quantity', label: '결제 상품 수', unit: '개', type: 'sales' },
  { key: 'likes', label: '종료 방송 좋아요', unit: '개', type: 'likes' },
  { key: 'chats', label: '채팅 수', unit: '건', type: 'chat' },
  { key: 'updated', label: '마지막 집계' },
  { key: 'status', label: '상태' },
]
// 다시 조회할 때는 보이던 행 수만큼 자리를 남긴다.
const skeletonRows = computed(() => Math.max(5, Math.min(filtered.value.length, limit.value)))
const visible = computed(() => columns.filter(c => !c.type || props.metric === 'all' || props.metric === c.type))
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

const dateTime = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', dateStyle: 'short', timeStyle: 'medium',
})
function cell(row, { key, unit }) {
  if (props.failedShows && ['start', 'duration', 'status'].includes(key)) return '조회 실패'
  if (key === 'likes' && row.likes == null) return '미집계'
  if (key === 'duration' && row.duration == null) return '—'
  if (key === 'start') return row.start == null ? '—' : dateTime.format(row.start)
  if (key === 'updated') return row.updated == null ? '수집 전' : formatKst(new Date(row.updated))
  return format(row[key], unit)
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
        <tr v-for="row in isLoading ? [] : filtered.slice(0, limit)" :key="row.key">
          <td v-for="col in visible" :key="col.key">{{ cell(row, col) }}</td>
        </tr>
      </tbody>
    </table>
  </div>
  <button v-if="filtered.length > limit" class="ops-button" @click="limit += 20">20행 더 보기</button>
</template>
