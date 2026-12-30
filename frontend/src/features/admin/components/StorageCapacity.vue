<script setup>
import { percent } from '../data/pipelineOverview'

defineProps({ storages: { type: Array, required: true } })
const statuses = { ok: '정상', warning: '주의', danger: '위험', unavailable: '조회 실패' }

function gib(bytes) {
  return (bytes / 1024 ** 3).toFixed(1)
}
</script>

<template>
  <section class="ops-panel" aria-labelledby="storage-heading">
    <div class="ops-panel-heading">
      <h2 id="storage-heading">영상 저장 공간</h2>
      <p class="ops-muted storage-note">70% 이상 주의 · 80% 이상 위험(기준선) · MinIO는 노트북 C 드라이브 전체 기준</p>
    </div>
    <p class="ops-muted">송출 → 녹화 임시 저장 → 합치기 → MinIO 다시보기 → 하이라이트(예정)</p>
    <div class="ops-source-grid">
      <article v-for="item in storages" :key="item.key" class="ops-source" :data-status="item.status">
        <div class="ops-source-heading">
          <h3>{{ item.label }}</h3>
          <strong class="ops-source-status">{{ statuses[item.status] }}</strong>
        </div>
        <template v-if="item.status !== 'unavailable'">
          <b>{{ percent(item.used_percent) }}</b>
          <div class="meter" role="meter" :aria-label="item.label + ' 사용률'"
               aria-valuemin="0" aria-valuemax="100" :aria-valuenow="item.used_percent"
               :aria-valuetext="percent(item.used_percent)">
            <div :style="{ width: item.used_percent + '%' }"></div>
          </div>
          <span class="ops-muted">{{ gib(item.used_bytes) }} / {{ gib(item.total_bytes) }} GiB</span>
        </template>
      </article>
    </div>
  </section>
</template>

<style scoped>
.storage-note { margin: 0 0 0 auto; text-align: right; }
.ops-source-grid { margin: 16px 0; grid-template-columns: repeat(2, minmax(0, 1fr)); }
@media (max-width: 767px) {
  .ops-source-grid { grid-template-columns: minmax(0, 1fr); }
}
.ops-source { --tone: var(--success); }
[data-status="warning"] { --tone: var(--warning); }
.ops-source[data-status="danger"] {
  --tone: var(--danger); border-color: #fca5a5; background: rgb(254 242 242 / 40%);
}
[data-status="unavailable"] { --tone: var(--text-muted); }
.ops-source-status { color: var(--tone); }
.ops-source-status::before { content: ''; display: inline-block; width: 9px; height: 9px; border-radius: 50%; background: currentColor; margin-right: 8px; }
b { display: block; text-align: right; }
.meter { position: relative; background: var(--bg-soft); border-radius: 5px; height: 10px; margin: 12px 0; }
.meter div { height: 100%; border-radius: inherit; background: var(--tone); }
.meter::after { content: ''; position: absolute; left: 80%; inset-block: -3px; border-left: 2px solid var(--text); box-shadow: 1px 0 #fff; }
</style>
