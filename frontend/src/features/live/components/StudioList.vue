<script setup>
import demoData from '../data/demoBroadcasts'

const broadcasts = demoData.LIVES
</script>

<template>
  <main class="studio-list">
    <h1>송출할 방송 선택</h1>
    <ul>
      <li v-for="broadcast in broadcasts" :key="broadcast.routeId">
        <RouterLink :to="`/studio/${broadcast.routeId}`">
          {{ broadcast.routeId }}번 · {{ broadcast.title }}
        </RouterLink>
      </li>
    </ul>
  </main>
</template>

<style scoped>
.studio-list {
  max-width: 640px;
  margin: 2rem auto;
  padding: 0 1rem;
}

h1 {
  margin-bottom: 1rem;
}

li + li {
  margin-top: .5rem;
}
</style>
