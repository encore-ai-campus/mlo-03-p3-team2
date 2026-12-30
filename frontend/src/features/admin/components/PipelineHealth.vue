<script setup>
defineProps({
  lags: { type: Array, required: true },
  hdfs: { type: Object, required: true },
})

const statuses = { ok: '정상', delayed: '지연', warning: '주의', danger: '위험', unavailable: '조회 실패' }
const number = new Intl.NumberFormat('ko-KR')
const hdfsFields = {
  missing_blocks: '누락 블록',
  corrupt_blocks: '손상 블록',
  under_replicated_blocks: '복제 부족 블록',
  dead_nodes: '중단 노드',
}
</script>

<template>
  <section class="ops-panel" aria-labelledby="pipeline-health-heading">
    <div class="ops-panel-heading"><h2 id="pipeline-health-heading">밀림·저장소 점검</h2></div>
    <p class="ops-muted">5분 동안 계속 밀려 있으면 지연 · 누락 블록이 있으면 위험</p>
    <div class="ops-source-grid">
      <article v-for="lag in lags" :key="lag.key" class="ops-source" :data-status="lag.status">
        <div class="ops-source-heading">
          <h3>{{ lag.label }}</h3>
          <strong class="ops-source-status">{{ statuses[lag.status] }}</strong>
        </div>
        <p v-if="lag.messages != null" class="ops-muted">밀린 메시지 {{ number.format(lag.messages) }}건</p>
      </article>
      <article class="ops-source hdfs" :data-status="hdfs.status">
        <div class="ops-source-heading">
          <h3>HDFS 저장소</h3>
          <strong class="ops-source-status">{{ statuses[hdfs.status] }}</strong>
        </div>
        <dl>
          <div v-for="(label, key) in hdfsFields" :key="key">
            <dt>{{ label }}</dt>
            <dd>{{ hdfs[key] == null ? '—' : number.format(hdfs[key]) }}</dd>
          </div>
        </dl>
      </article>
    </div>
  </section>
</template>

<style scoped>
.ops-source-grid { margin-top: 16px; grid-template-columns: repeat(3, minmax(0, 1fr)); align-items: stretch; }
.ops-source { --tone: var(--success); }
.hdfs { grid-column: 1 / -1; }
.hdfs dl { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px 48px; }
.hdfs dl div { flex-wrap: wrap; }
[data-status="delayed"], [data-status="warning"] { --tone: var(--warning); }
[data-status="danger"] { --tone: var(--danger); }
[data-status="unavailable"] { --tone: var(--text-muted); }
.ops-source-status { color: var(--tone); }
.ops-source-status::before { content: ''; display: inline-block; width: 9px; height: 9px; border-radius: 50%; background: currentColor; margin-right: 8px; }
@media (max-width: 900px) {
  .ops-source-grid, .hdfs dl { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 600px) {
  .ops-source-grid, .hdfs dl { grid-template-columns: minmax(0, 1fr); }
}
</style>
