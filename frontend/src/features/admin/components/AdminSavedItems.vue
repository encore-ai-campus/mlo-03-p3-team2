<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { deleteItem, fetchSavedItem, fetchSavedItems, saveItem } from '../api/analytics'

const props = defineProps({
  kind: { type: String, required: true },
  defaults: { type: Object, required: true },
  sources: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['open-report'])
const isMonitor = computed(() => props.kind === 'monitors')
const title = computed(() => isMonitor.value ? '모니터링 항목' : '저장한 통계 리포트')
const sourceLabels = { hdfs: 'HDFS', yarn: 'YARN', spark: 'Spark' }
const metricLabels = { all: '전체 지표', sales: '판매', chat: '채팅' }
const statusLabels = { ok: '응답 정상', unavailable: '조회 실패', not_configured: '연결 설정 없음' }
const items = ref([])
const nextId = ref(null)
const isLoading = ref(false)
const error = ref('')
const formError = ref('')
const notice = ref('')
const busy = ref(false)
const form = ref(null)
const editing = ref(null)
const removing = ref(null)
const lifetime = new AbortController()

function reportMetric(metric) {
  return metric === 'sentiment' ? 'all' : metric
}

async function load(afterId = 0) {
  isLoading.value = true
  error.value = ''
  try {
    const data = await fetchSavedItems(props.kind, afterId, lifetime.signal)
    items.value = afterId ? [...items.value, ...data.items] : data.items
    nextId.value = data.next_after_id
  } catch (err) {
    if (!lifetime.signal.aborted) error.value = err.message
  } finally {
    isLoading.value = false
  }
}

function startNew() {
  editing.value = null
  formError.value = ''
  notice.value = ''
  form.value = { ...props.defaults, name: '' }
}

async function open(item, action) {
  busy.value = true
  formError.value = ''
  notice.value = ''
  try {
    const detail = await fetchSavedItem(props.kind, item.id, lifetime.signal)
    if (action === 'view') emit('open-report', detail)
    else {
      editing.value = detail.id
      form.value = Object.fromEntries(Object.keys({ ...props.defaults, name: '' })
        .map((key) => [key, detail[key] ?? '']))
      if (!isMonitor.value) form.value.metric = reportMetric(form.value.metric)
    }
  } catch (err) {
    if (!lifetime.signal.aborted) formError.value = err.message
  } finally {
    busy.value = false
  }
}

async function save() {
  busy.value = true
  formError.value = ''
  const payload = { ...form.value }
  if (isMonitor.value) payload.job_name = payload.source === 'spark' ? payload.job_name.trim() || null : null
  else payload.broadcast_key = payload.broadcast_key.trim() || null
  try {
    const result = await saveItem(props.kind, editing.value, payload)
    if (editing.value !== null) {
      items.value = items.value.map((item) => item.id === result.id ? result : item)
    } else {
      await load()
    }
    notice.value = '저장했습니다.'
    form.value = null
  } catch (err) {
    formError.value = err.message
  } finally {
    busy.value = false
  }
}

async function remove() {
  busy.value = true
  formError.value = ''
  notice.value = ''
  try {
    await deleteItem(props.kind, removing.value.id)
    items.value = items.value.filter((item) => item.id !== removing.value.id)
    notice.value = '삭제했습니다.'
    removing.value = null
    if (!items.value.length) await load()
  } catch (err) {
    formError.value = err.message
  } finally {
    busy.value = false
  }
}

function monitorStatus(item) {
  if (!item.is_enabled) return '숨김'
  const source = props.sources[item.source]
  if (source?.status !== 'ok') return statusLabels[source?.status] || '상태 확인 전'
  if (!item.job_name) return '응답 정상'
  const run = source.applications.find((app) => app.name === item.job_name)
  if (!run) return '최근 이력에 해당 작업 없음'
  return run.is_completed ? '최근 실행 종료 기록' : '최근 실행 완료 기록 없음'
}

onMounted(load)
onUnmounted(() => lifetime.abort())
</script>

<template>
  <section class="ops-panel" :aria-labelledby="`${kind}-heading`">
    <div class="ops-panel-heading">
      <h2 :id="`${kind}-heading`">{{ title }}</h2>
      <button class="ops-button ops-primary" type="button" :disabled="busy || Boolean(form) || Boolean(removing)" @click="startNew">
        {{ isMonitor ? '항목 추가' : '리포트 저장' }}
      </button>
    </div>

    <form v-if="form" class="ops-form" @submit.prevent="save">
      <label>이름 <input v-model="form.name" required maxlength="100"></label>
      <template v-if="isMonitor">
        <label>수집기
          <select v-model="form.source"><option v-for="(label, key) in sourceLabels" :key="key" :value="key">{{ label }}</option></select>
        </label>
        <label v-if="form.source === 'spark'">Spark 작업 이름 <input v-model="form.job_name" maxlength="100" placeholder="전체 작업"></label>
        <label class="ops-check"><input v-model="form.is_enabled" type="checkbox"> 모니터링에 표시</label>
      </template>
      <template v-else>
        <label>시작일 (KST) <input v-model="form.start_date" type="date" required :max="form.end_date"></label>
        <label>종료일 (KST) <input v-model="form.end_date" type="date" required :min="form.start_date"></label>
        <label>방송 키 <input v-model="form.broadcast_key" pattern="[A-Za-z0-9_\-]{1,64}" placeholder="전체 방송"></label>
        <label>지표
          <select v-model="form.metric"><option v-for="(label, key) in metricLabels" :key="key" :value="key">{{ label }}</option></select>
        </label>
      </template>
      <div class="ops-actions">
        <button class="ops-button ops-primary" :disabled="busy">{{ busy ? '처리 중…' : '저장' }}</button>
        <button class="ops-button" type="button" :disabled="busy" @click="form = null; formError = ''">취소</button>
      </div>
    </form>
    <div v-if="removing" class="ops-confirm" role="group" aria-label="삭제 확인">
      <p>‘{{ removing.name }}’을 삭제할까요?</p>
      <div class="ops-actions">
        <button class="ops-button ops-danger" type="button" :disabled="busy" @click="remove">삭제 확인</button>
        <button class="ops-button" type="button" :disabled="busy" @click="removing = null; formError = ''">취소</button>
      </div>
    </div>
    <p v-if="formError" class="ops-error" role="alert">{{ formError }}</p>
    <p v-if="notice" class="ops-muted" role="status">{{ notice }}</p>
    <p v-if="isLoading" class="ops-muted" role="status">목록을 불러오는 중…</p>
    <div v-if="error" class="ops-actions">
      <p class="ops-error" role="alert">{{ error }}</p>
      <button class="ops-button" type="button" :disabled="isLoading" @click="load()">다시 시도</button>
    </div>
    <p v-else-if="!isLoading && !items.length" class="ops-muted">저장한 항목이 없습니다.</p>
    <ul v-if="items.length" class="ops-saved-list">
      <li v-for="item in items" :key="item.id">
        <div>
          <strong>{{ item.name }}</strong>
          <p v-if="isMonitor" class="ops-muted">{{ sourceLabels[item.source] }} · {{ monitorStatus(item) }}<span v-if="item.job_name"> · {{ item.job_name }}</span></p>
          <p v-else class="ops-muted">{{ item.start_date }} ~ {{ item.end_date }} · {{ item.broadcast_key || '전체 방송' }} · {{ metricLabels[reportMetric(item.metric)] }}</p>
        </div>
        <div class="ops-actions">
          <button v-if="!isMonitor" class="ops-button" type="button" :disabled="busy || Boolean(form) || Boolean(removing)" @click="open(item, 'view')">조회</button>
          <button class="ops-button" type="button" :disabled="busy || Boolean(form) || Boolean(removing)" @click="open(item, 'edit')">수정</button>
          <button class="ops-button ops-danger" type="button" :disabled="busy || Boolean(form) || Boolean(removing)" @click="removing = item">삭제</button>
        </div>
      </li>
    </ul>
    <button v-if="nextId !== null" class="ops-button" type="button" :disabled="isLoading || busy" @click="load(nextId)">항목 더 보기</button>
  </section>
</template>
