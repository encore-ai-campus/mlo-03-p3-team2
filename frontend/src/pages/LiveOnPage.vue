<script setup>
defineProps({ broadcastId: String })
</script>

<template>
  <iframe
    :key="broadcastId"
    class="liveon-page"
    :src="broadcastId ? `/liveon/index.html?broadcast=${broadcastId}` : '/liveon/index.html'"
    :title="broadcastId ? '라이브온 방송' : '라이브온 홈'"
  />
</template>

<style scoped>
.liveon-page {
  position: fixed;
  inset: 0;
  display: block;
  width: 100%;
  height: 100%;
  border: 0;
}
</style>
