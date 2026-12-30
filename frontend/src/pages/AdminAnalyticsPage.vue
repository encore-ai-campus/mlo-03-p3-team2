<script setup>
import AdminAnalyticsPanel from '../features/admin/components/AdminAnalyticsPanel.vue'
import AdminPipelinePanel from '../features/admin/components/AdminPipelinePanel.vue'
import AdminTopbar from '../features/admin/components/AdminTopbar.vue'

defineProps({ mode: { type: String, required: true } })
</script>

<template>
  <div class="admin-ops">
    <AdminTopbar :active="mode" />
    <main class="ops-main">
      <h1>{{ mode === 'pipeline' ? '데이터 처리' : '대시보드' }}</h1>
      <AdminPipelinePanel v-if="mode === 'pipeline'" />
      <AdminAnalyticsPanel v-else />
    </main>
  </div>
</template>

<style>
.admin-ops { min-height: 100vh; background: var(--bg-soft); color: var(--text); }
.ops-main { max-width: 1280px; margin: 0 auto; padding: 32px clamp(16px, 4vw, 52px) 56px; }
.ops-main h1 { margin: 0 0 24px; font-size: clamp(24px, 4vw, 32px); letter-spacing: -.04em; }
.ops-panel { margin-bottom: 20px; padding: clamp(20px, 3vw, 24px); background: #fff; border: 1px solid var(--line); border-radius: 14px; }
.ops-panel-heading { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-bottom: 16px; }
.ops-panel-heading h2 { margin: 0; font-size: 19px; }
.ops-button { padding: 0 16px; min-height: 36px; border: 1px solid var(--line-strong); border-radius: 8px; background: #fff; color: var(--text-2); font-size: 13px; font-weight: 650; cursor: pointer; white-space: nowrap; }
.ops-button:hover:not(:disabled) { border-color: var(--line-strong); }
.ops-button:hover:not(:disabled):not(.ops-primary) { background: var(--bg-soft); }
.ops-button:disabled { color: var(--text-muted); background: var(--bg-soft); border-color: var(--line-strong); cursor: default; }
.ops-primary { color: #fff; background: var(--text); border-color: var(--text); }
.ops-button:focus-visible { outline: 0; border-color: var(--brand-strong); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand-strong) 24%, transparent); }
.ops-danger, .ops-error { color: var(--danger); }
.ops-error[role="alert"] { padding: 8px 12px; border: 1px solid color-mix(in srgb, var(--danger) 25%, transparent); border-radius: 8px; background: var(--danger-bg); }
.ops-error, .ops-muted { margin: 8px 0; font-size: 13px; overflow-wrap: anywhere; }
.ops-muted { color: var(--text-muted); }
.ops-source-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 245px), 1fr)); gap: 12px; align-items: start; }
.ops-source { min-width: 0; padding: 20px; border: 1px solid var(--line); border-radius: 10px; }
.ops-source h3 { margin: 0 0 8px; font-size: 16px; }
.ops-source-status { margin: 0; font-size: 13px; font-weight: 700; }
.ops-source-status[data-status="ok"] { color: var(--success); }
.ops-source-status[data-status="unavailable"] { color: var(--text-muted); }
.ops-source dl { margin: 12px 0 0; font-size: 13px; }
.ops-source dl div { display: flex; justify-content: space-between; gap: 8px; padding: 4px 0; }
.ops-source dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
.ops-source details { margin-top: 12px; font-size: 13px; }
.ops-source summary { cursor: pointer; }
.ops-runs, .ops-saved-list { list-style: none; margin: 0 0 12px; padding: 0; }
.ops-runs { max-height: 250px; overflow: auto; }
.ops-runs li { display: grid; padding: 8px 0; border-bottom: 1px solid var(--line); overflow-wrap: anywhere; }
.ops-saved-list li { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; padding: 12px 0; border-bottom: 1px solid var(--line); overflow-wrap: anywhere; }
.ops-form { display: flex; flex-wrap: wrap; align-items: end; gap: 12px; padding: 16px; margin-bottom: 12px; border-radius: 10px; background: var(--bg-soft); }
.ops-form label { display: grid; gap: 8px; min-width: 122px; font-size: 13px; font-weight: 650; }
.ops-form input:not([type="checkbox"]), .ops-form select { height: 36px; min-width: 0; max-width: 100%; padding: 0 8px; border: 1px solid var(--line-strong); border-radius: 7px; background: #fff; color: inherit; }
.ops-form input:not([type="checkbox"]):focus, .ops-form select:focus { outline: 0; border-color: var(--brand-strong); box-shadow: 0 0 0 3px color-mix(in srgb, var(--brand-strong) 24%, transparent); }
.ops-form .ops-check { display: flex; align-items: center; min-height: 36px; }
.ops-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.ops-confirm { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; font-size: 14px; }
.ops-table-wrap { overflow-x: auto; margin: 16px 0; }
.ops-table { width: 100%; border-collapse: collapse; white-space: nowrap; font-size: 13px; text-align: left; }
.ops-table caption { margin-bottom: 8px; text-align: left; font-weight: 700; font-size: 15px; }
.ops-table th, .ops-table td { padding: 8px 20px; border-bottom: 1px solid var(--line); }
.ops-table th { background: var(--bg-soft); color: var(--text-muted); }
.analytics { overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
.analytics .ops-form label { max-width: 100%; min-width: 0; }
.analytics-select { flex: 1 1 180px; grid-template-columns: minmax(0, 1fr); }
.analytics-grid, .analytics-charts { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; margin: 16px 0 24px; }
.analytics-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.analytics-grid strong { font-size: clamp(17px, 2vw, 23px); letter-spacing: -.04em; }
.analytics-grid small { color: var(--text-muted); }
.analytics-grid .pending { background: var(--bg-soft); color: var(--text-muted); }
.analytics-charts { position: relative; }
.is-skeleton .chart svg { visibility: hidden; }
.is-skeleton .chart { --skeleton-from: #f0f1f4; --skeleton-to: #e2e5ea; border-radius: 8px; background: var(--skeleton-from); animation: skeleton-pulse 1.6s ease-in-out infinite; }
.analytics-charts text { font-size: 12px; fill: var(--text-muted); }
.analytics-charts article { margin-top: 16px; font-size: 14px; }
.analytics th button { background: transparent; padding: 0; border: none; font: inherit; color: inherit; cursor: pointer; }
@media (max-width: 1024px) {
  .analytics-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 520px) {
  .analytics-grid { gap: 8px; }
  .analytics-grid .ops-source { padding: 12px; }
  .analytics-grid h3 { font-size: 14px; }
  .analytics .ops-form label { width: 100%; }
}
</style>
