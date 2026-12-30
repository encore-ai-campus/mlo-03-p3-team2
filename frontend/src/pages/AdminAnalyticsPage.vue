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
      <h1>{{ mode === 'pipeline' ? '데이터 처리' : '대쉬보드' }}</h1>
      <AdminPipelinePanel v-if="mode === 'pipeline'" />
      <AdminAnalyticsPanel v-else />
    </main>
  </div>
</template>

<style>
.admin-ops { min-height: 100vh; background: #f7f7f9; color: #24262b; }
.ops-main { max-width: 1280px; margin: 0 auto; padding: 32px clamp(16px, 4vw, 52px) 56px; }
.ops-main h1 { margin: 0 0 24px; font-size: clamp(24px, 4vw, 32px); letter-spacing: -.04em; }
.ops-panel { margin-bottom: 20px; padding: clamp(14px, 3vw, 24px); background: #fff; border: 1px solid #e5e6eb; border-radius: 14px; }
.ops-panel-heading { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-bottom: 14px; }
.ops-panel-heading h2 { margin: 0; font-size: 19px; }
.ops-button { padding: 0 13px; min-height: 36px; border: 1px solid #d8dae0; border-radius: 8px; background: white; color: #282a30; font-size: 13px; font-weight: 650; cursor: pointer; white-space: nowrap; }
.ops-button:hover:not(:disabled) { border-color: #c7294a; }
.ops-button:disabled { opacity: .55; cursor: default; }
.ops-primary { color: white; background: #ab2140; border-color: #ab2140; }
.ops-danger, .ops-error { color: #a4213e; }
.ops-error, .ops-muted { margin: 6px 0; font-size: 13px; overflow-wrap: anywhere; }
.ops-muted { color: #636875; }
.ops-source-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 245px), 1fr)); gap: 12px; align-items: start; }
.ops-source { min-width: 0; padding: 15px; border: 1px solid #e6e7eb; border-radius: 10px; }
.ops-source h3 { margin: 0 0 8px; font-size: 16px; }
.ops-source-status { margin: 0; font-size: 13px; font-weight: 700; }
.ops-source-status[data-status="ok"] { color: #23624d; }
.ops-source-status[data-status="unavailable"] { color: #a4213e; }
.ops-source dl { margin: 12px 0 0; font-size: 13px; }
.ops-source dl div { display: flex; justify-content: space-between; gap: 8px; padding: 5px 0; }
.ops-source dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
.ops-source details { margin-top: 12px; font-size: 13px; }
.ops-source summary { cursor: pointer; }
.ops-runs, .ops-saved-list { list-style: none; margin: 0 0 10px; padding: 0; }
.ops-runs { max-height: 250px; overflow: auto; }
.ops-runs li { display: grid; padding: 8px 0; border-bottom: 1px solid #ececf0; overflow-wrap: anywhere; }
.ops-saved-list li { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; padding: 11px 0; border-bottom: 1px solid #ececf0; overflow-wrap: anywhere; }
.ops-form { display: flex; flex-wrap: wrap; align-items: end; gap: 12px; padding: 14px; margin-bottom: 12px; border-radius: 10px; background: #f6f6f8; }
.ops-form label { display: grid; gap: 4px; min-width: 122px; font-size: 13px; font-weight: 650; }
.ops-form input:not([type="checkbox"]), .ops-form select { height: 36px; min-width: 0; max-width: 100%; padding: 0 8px; border: 1px solid #d8dae0; border-radius: 7px; background: white; color: inherit; }
.ops-form .ops-check { display: flex; align-items: center; min-height: 36px; }
.ops-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.ops-confirm { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; font-size: 14px; }
.ops-table-wrap { overflow-x: auto; margin: 16px 0; }
.ops-table { width: 100%; border-collapse: collapse; white-space: nowrap; font-size: 13px; text-align: left; }
.ops-table caption { margin-bottom: 8px; text-align: left; font-weight: 700; font-size: 15px; }
.ops-table th, .ops-table td { padding: 9px 12px; border-bottom: 1px solid #e9eaed; }
.ops-table th { background: #f6f6f8; }
.analytics { overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
.analytics .ops-form label { max-width: 100%; min-width: 0; }
.analytics-select { flex: 1 1 180px; grid-template-columns: minmax(0, 1fr); }
.analytics-grid, .analytics-charts { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; margin: 16px 0 24px; }
.analytics-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.analytics-grid strong { font-size: clamp(17px, 2vw, 23px); letter-spacing: -.04em; }
.analytics-grid small { color: #636875; }
.analytics-grid .pending { background: #fafafc; color: #636875; }
.analytics-charts text { font-size: 12px; fill: #555b68; }
.analytics-charts article { margin-top: 16px; font-size: 14px; }
.analytics th button { background: transparent; padding: 0; border: none; font: inherit; color: inherit; cursor: pointer; }
@media (max-width: 1024px) {
  .analytics-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 520px) {
  .analytics-grid { gap: 8px; }
  .analytics-grid .ops-source { padding: 10px; }
  .analytics-grid h3 { font-size: 14px; }
  .analytics .ops-form label { width: 100%; }
}
</style>
