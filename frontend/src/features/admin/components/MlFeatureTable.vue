<script setup>
import { computed, nextTick, ref } from 'vue'
import LoadingSpinner from '../../../shared/components/LoadingSpinner.vue'
import { FEATURE_STATES, mlValue, percent } from '../data/mlFeatures.js'

const props = defineProps({
  features: { type: Array, required: true },
  selected: { type: Object, required: true },
  loading: Boolean,
})
const emit = defineEmits(['select'])
const detail = ref(null)

const ranked = computed(() => props.selected.values.slice(0, 10))

async function select(key) {
  emit('select', key)
  await nextTick()
  // 표와 상세가 위아래로 놓이는 폭에서는 고른 피처의 값이 보이도록 옮긴다.
  if (window.matchMedia('(max-width: 1023.98px)').matches) detail.value.scrollIntoView({ block: 'nearest' })
}
</script>

<template>
  <div class="ml-feature-layout">
    <div class="ops-table-wrap" tabindex="0" aria-label="피처 목록" role="region">
      <table class="ops-table">
        <thead>
          <tr>
            <th scope="col">피처</th><th scope="col">채움률</th><th scope="col" class="ml-range">최소</th>
            <th scope="col">평균</th><th scope="col" class="ml-range">최대</th><th scope="col">상태</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="feature in features" :key="feature.key"
              :class="{ 'is-selected': feature.key === selected.key }" @click="select(feature.key)">
            <td>
              <button type="button" class="ml-feature-button" :aria-pressed="feature.key === selected.key"
                      @click.stop="select(feature.key)">{{ feature.name }}</button>
              <small class="ops-muted">{{ feature.description }}</small>
            </td>
            <td>
              <div class="ml-fill">
                <span class="ml-track" aria-hidden="true">
                  <span :style="{ width: `${percent(feature.fill) ?? 0}%` }"></span>
                </span>
                <span class="skeleton-text">{{ mlValue(percent(feature.fill), '%') }}</span>
              </div>
            </td>
            <td v-for="stat in ['min', 'avg', 'max']" :key="stat" :class="{ 'ml-range': stat !== 'avg' }">
              <span class="skeleton-text">{{ mlValue(feature[stat], feature.unit) }}</span>
            </td>
            <td><span class="ml-badge skeleton-text" :data-tone="FEATURE_STATES[feature.state].tone">{{ FEATURE_STATES[feature.state].label }}</span></td>
          </tr>
        </tbody>
      </table>
    </div>

    <div ref="detail" class="ml-feature-detail" :data-area="selected.area">
      <h3>{{ selected.name }}</h3>
      <p class="ops-muted">{{ selected.description }}</p>
      <h4>방송별 값</h4>
      <div v-if="loading" class="skeleton-box ml-ranked-placeholder" :style="{ '--rows': ranked.length || 10 }"><LoadingSpinner /></div>
      <template v-else>
        <ol v-if="ranked.length" class="ml-ranked">
          <li v-for="show in ranked" :key="show.key">
            <span class="ml-ranked-title" :title="show.title">{{ show.title }}</span>
            <span>{{ mlValue(show.value, selected.unit) }}</span>
            <span class="ml-track" aria-hidden="true">
              <span :style="{ width: `${selected.max > 0 ? show.value / selected.max * 100 : 0}%` }"></span>
            </span>
          </li>
        </ol>
        <p v-else class="ops-muted">선택한 기간에 값이 없습니다.</p>
        <p v-if="selected.values.length > 10" class="ops-muted">값이 큰 방송 10개만 표시합니다.</p>
        <p v-if="selected.missing" class="ops-muted">값 없는 방송 {{ mlValue(selected.missing, '개') }}</p>
      </template>
    </div>
  </div>
</template>

<style scoped>
.ml-feature-layout { display: grid; grid-template-columns: minmax(0, 1fr); gap: 20px; align-items: start; }
.ops-table-wrap { margin: 0; min-width: 0; }
.ops-table { border-collapse: separate; border-spacing: 0; }
.ops-table th, .ops-table td { padding: 8px 10px; }
.ops-table tbody tr { cursor: pointer; }
.ops-table td:first-child, .ops-table th:first-child { position: sticky; left: 0; }
.ops-table td:first-child { background: white; }
.ops-table .is-selected td { background: var(--brand-tint); }
.ops-table small { display: block; margin: 0; font-size: 12px; }
.ml-feature-button { min-height: 28px; padding: 0; border: 0; background: transparent; color: var(--text); font: inherit; font-weight: 700; text-align: left; cursor: pointer; }
.ml-feature-button:focus-visible { outline: 2px solid var(--brand-strong); outline-offset: 2px; }
.ml-fill { display: flex; align-items: center; gap: 6px; }
.ml-track { display: block; overflow: hidden; height: 5px; border-radius: 4px; background: var(--bg-soft); }
.ml-fill .ml-track { width: 28px; }
.ml-track > span { display: block; height: 100%; background: var(--info); }
.ml-feature-detail { min-width: 0; }
.ml-feature-detail h3, .ml-feature-detail h4 { margin: 0; }
.ml-feature-detail h4 { margin-top: 16px; font-size: 14px; }
.ml-ranked { display: grid; gap: 10px; padding: 0; margin: 12px 0; list-style: none; font-size: 13px; }
.ml-ranked li { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 8px; }
.ml-ranked-title { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ml-ranked .ml-track { grid-column: 1 / -1; height: 8px; }
[data-area="recommend"] .ml-track > span { background: var(--brand-strong); }
[data-area="refund"] .ml-track > span { background: var(--text); }
.ml-ranked-placeholder { position: relative; height: calc(var(--rows) * 41px - 10px); margin: 12px 0; border-radius: 8px; }
.is-skeleton td .skeleton-text { display: inline-block; min-width: 44px; }
@media (min-width: 1024px) {
  .ml-feature-layout { grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); }
  .ml-feature-detail { position: sticky; top: 24px; }
}
@media (max-width: 767.98px) {
  .ml-feature-button { min-height: 44px; }
  .ml-range, .ml-fill .ml-track, .ops-table small { display: none; }
  .ops-table th, .ops-table td { padding: 8px 4px; }
}
</style>
