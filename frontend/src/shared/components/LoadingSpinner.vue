<script setup>
// 부모 가운데에 회전 아이콘을 놓는다. 부모에는 position이 있어야 한다.
defineProps({ isDelayed: Boolean }) // 짧은 멈춤에는 보이지 않게 잠시 뒤에 나타난다.
</script>

<template>
  <span class="loading-center" :class="{ 'is-delayed': isDelayed }" aria-hidden="true">
    <i class="spinner" />
  </span>
</template>
