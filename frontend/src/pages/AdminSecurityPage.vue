<script setup>
import AdminSecurityPanel from '../features/admin/components/AdminSecurityPanel.vue'
import AdminTopbar from '../features/admin/components/AdminTopbar.vue'
</script>

<template>
  <div class="admin-security">
    <AdminTopbar active="security" />
    <main>
      <h1>보안 관제</h1>
      <AdminSecurityPanel />
    </main>
  </div>
</template>

<style src="../features/admin/components/analytics.css"></style>
<style src="../features/admin/components/security.css"></style>
