<script setup>
import { computed, nextTick, ref } from 'vue'
import { formatDateTime } from '../data/adminTime.js'
import { filterRules, number, serviceName, severityLabels } from '../data/security.js'
import { checkItems } from '../data/securityRules.js'

const props = defineProps({ rows: Array, service: String })
defineEmits(['clear-service'])
const severity = ref('')
const search = ref('')
const sort = ref('count')
const dialog = ref(null)
const selected = ref(null)
const tableHeading = ref(null)
let trigger
let startedOutside = false

const filtered = computed(() => filterRules(props.rows, {
  service: props.service, severity: severity.value, search: search.value, sort: sort.value,
}))

async function showDetail(row, event) {
  trigger = event.currentTarget
  selected.value = row
  await nextTick()
  dialog.value?.showModal()
}

function resetDetail() {
  selected.value = null
  if (trigger?.isConnected) trigger.focus()
  else tableHeading.value?.focus()
}

function outside(event) {
  if (event.target !== dialog.value) return false
  const { left, right, top, bottom } = dialog.value.getBoundingClientRect()
  return event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom
}

function finishPointer(event) {
  if (startedOutside && outside(event)) dialog.value.close()
  startedOutside = false
}
</script>

<template>
  <section class="ops-panel security-card">
    <h2 id="security-rules" ref="tableHeading" tabindex="-1">탐지 규칙별 경보</h2>
    <div class="security-filters">
      <div role="group" aria-label="심각도" class="security-chips">
        <button v-for="[key, label] in [['', '전체'], ...Object.entries(severityLabels)]" :key="key"
          :aria-pressed="severity === key" @click="severity = key">{{ label }}</button>
      </div>
      <button v-if="service" class="ops-button" @click="$emit('clear-service')">{{ serviceName(service) }} 필터 해제</button>
      <input v-model="search" type="search" aria-label="SID·이름 검색" placeholder="SID·이름 검색">
      <select v-model="sort" aria-label="경보 정렬">
        <option value="count">건수 많은 순</option>
        <option value="recent">최근 탐지 순</option>
        <option value="severity">심각도 높은 순</option>
      </select>
    </div>
    <div v-if="filtered.length" tabindex="0" role="region" aria-labelledby="security-rules" class="security-table-wrap">
      <table class="ops-table">
        <thead><tr><th scope="col">심각도</th><th scope="col">탐지 규칙</th><th scope="col">대상 서비스</th>
          <th scope="col">건수</th><th scope="col">최초 탐지</th><th scope="col">최근 탐지</th></tr></thead>
        <tbody>
          <tr v-for="row in filtered" :key="row.sid + ':' + row.target_service">
            <td><span class="security-badge" :data-status="row.severity">{{ severityLabels[row.severity] }}</span></td>
            <th scope="row">
              <button class="security-rule-link" @click="showDetail(row, $event)">{{ row.name }}</button>
              <small class="ops-muted">SID {{ row.sid }}</small>
            </th>
            <td>{{ serviceName(row.target_service) }}</td><td>{{ number(row.alert_count) }}</td>
            <td>{{ formatDateTime(row.first_seen_at) }}</td><td>{{ formatDateTime(row.last_seen_at) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-else class="ops-muted">{{ rows.length ? '필터에 맞는 경보가 없습니다.' : '선택한 기간에 탐지된 경보가 없습니다.' }}</p>
    <dialog ref="dialog" role="dialog" aria-modal="true" aria-labelledby="security-detail"
      @close="resetDetail" @keydown.tab.prevent @pointerdown="startedOutside = outside($event)" @pointerup="finishPointer">
      <h2 id="security-detail">{{ selected?.name }}</h2>
      <template v-if="selected">
        <dl>
          <dt>규칙 번호</dt><dd>{{ selected.number }}</dd>
          <dt>설명</dt><dd>{{ selected.description }}</dd>
          <dt>대상 서비스</dt><dd>{{ serviceName(selected.target_service) }}</dd>
          <dt>탐지 포트</dt><dd>{{ selected.ports }}</dd>
        </dl>
        <h3>점검 항목</h3>
        <ul><li v-for="item in checkItems" :key="item">{{ item }}</li></ul>
        <p class="ops-muted">이 센서는 탐지만 하며 요청을 차단하지 않습니다.</p>
      </template>
      <form method="dialog"><button class="ops-button" autofocus>닫기</button></form>
    </dialog>
  </section>
</template>
