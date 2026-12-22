<script setup>
defineProps({ small: Boolean })
</script>

<template>
  <RouterLink to="/" class="logo" :class="{ 'logo--sm': small }" aria-label="Enshora 홈">
    <span class="logo__mark"><i />ON</span>
    <span class="logo__text">Enshora</span>
  </RouterLink>
</template>
