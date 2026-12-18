<script setup>
import { onMounted } from 'vue'
import { restoreSession } from './features/auth/state/session.js'

onMounted(restoreSession)
</script>

<template>
  <RouterView />
</template>
