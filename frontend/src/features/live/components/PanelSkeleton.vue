<template>
  <div class="panel" aria-hidden="true">
    <div class="panel__tabs">
      <span v-for="n in 2" :key="n"><i class="skeleton-line" /></span>
    </div>
    <div class="panel__body">
      <div v-for="n in 4" :key="n" class="pitem">
        <span class="pitem__thumb skeleton-box" />
        <div class="pitem__info">
          <div class="skeleton-line skeleton-line--title" />
          <div class="skeleton-line skeleton-line--sub" />
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.panel__tabs span { display: grid; flex: 1; height: 54px; place-items: center; }
.panel__tabs i { width: 56px; height: 16px; }
</style>
