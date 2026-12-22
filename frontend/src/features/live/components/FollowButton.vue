<script setup>
import { computed } from 'vue'
import { useShop } from '../hooks/useShop'

const props = defineProps({ item: { type: Object, required: true } })
const { follows, toggleFollow } = useShop()
const isOn = computed(() => follows.has(props.item.channel))
</script>

<template>
  <button class="btn-follow" :class="{ 'is-on': isOn }" type="button" @click="toggleFollow(item)">
    {{ isOn ? '팔로잉' : '+ 팔로우' }}
  </button>
</template>
