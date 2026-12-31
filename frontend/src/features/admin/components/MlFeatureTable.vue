<script setup>
import { FEATURE_STATES, mlValue, percent } from '../data/mlFeatures.js'

defineProps({ features: { type: Array, required: true } })

const stats = [
  { key: 'min', label: '최소' },
  { key: 'avg', label: '평균' },
  { key: 'max', label: '최대' },
  { key: 'std', label: '표준편차' },
]
</script>

<template>
  <div class="ops-table-wrap" tabindex="0" aria-label="피처 목록" role="region">
    <table class="ops-table">
      <thead>
        <tr>
          <th scope="col" class="ml-feature">피처</th>
          <th scope="col" class="ml-wide">분류</th>
          <th scope="col" class="ml-wide">데이터 타입</th>
          <th scope="col" class="ml-missing ml-number">결측률</th>
          <th v-for="stat in stats" :key="stat.key" scope="col" class="ml-number" :class="{ 'ml-wide': stat.key !== 'avg' }">
            {{ stat.label }}
          </th>
          <th scope="col" class="ml-state">상태</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="feature in features" :key="feature.key">
          <td>
            <strong>{{ feature.name }}</strong>
            <small v-if="feature.formula" class="ops-muted">{{ feature.formula }}</small>
          </td>
          <td class="ml-wide"><span class="ml-badge">{{ feature.category }}</span></td>
          <td class="ml-wide">{{ feature.type }}</td>
          <td class="ml-number">
            <div class="ml-fill">
              <span class="ml-track" aria-hidden="true">
                <span :style="{ width: (percent(feature.missingRate) ?? 0) + '%' }"></span>
              </span>
              <span class="skeleton-text">{{ mlValue(percent(feature.missingRate), '%') }}</span>
            </div>
          </td>
          <td v-for="stat in stats" :key="stat.key" class="ml-number" :class="{ 'ml-wide': stat.key !== 'avg' }">
            <span class="skeleton-text">{{ mlValue(feature[stat.key], feature.unit) }}</span>
          </td>
          <td>
            <span class="ml-badge skeleton-text" :data-tone="FEATURE_STATES[feature.state].tone">
              {{ FEATURE_STATES[feature.state].label }}
            </span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.ops-table-wrap { width: 100%; margin: 0; }
.ops-table { width: 100%; table-layout: fixed; white-space: normal; }
.ops-table th, .ops-table td { padding: 8px; }
.ops-table td { vertical-align: middle; }
.ops-table small { display: block; margin: 0; font-size: 12px; white-space: nowrap; }
.ml-feature { width: 22%; }
.ml-missing { width: 13%; }
.ml-state { width: 112px; }
.ml-number { text-align: right; }
.ml-fill { display: flex; align-items: center; justify-content: flex-end; gap: 5px; }
.ml-fill > :last-child { white-space: nowrap; }
.ml-track { flex: 0 1 28px; height: 5px; overflow: hidden; border-radius: 4px; background: var(--bg-soft); }
.ml-track > span { display: block; height: 100%; background: var(--warning); }
.is-skeleton .ml-track > span { visibility: hidden; }
.is-skeleton .ml-number .skeleton-text { display: inline-block; min-width: min(4ch, 100%); }

@media (max-width: 767.98px) {
  .ml-wide, .ops-table small { display: none; }
  .ops-table th, .ops-table td { padding: 8px 4px; }
  .ops-table tbody tr { height: 56px; }
  .ml-feature { width: 27%; }
  .ml-missing { width: 19%; }
  .ml-state { width: 100px; }
  .ml-fill { flex-direction: column; align-items: flex-end; gap: 3px; }
  .ml-fill .ml-track { flex: none; width: 28px; }
}
</style>
