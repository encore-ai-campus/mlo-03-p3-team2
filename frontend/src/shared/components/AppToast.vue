<script setup>
import { useToast } from '../hooks/useToast'

const { toast } = useToast()
</script>

<template>
  <div class="toast" :class="{ 'is-show': toast.isVisible }" role="status" aria-live="polite">
    <span>{{ toast.message }}</span>
    <button v-if="toast.action" type="button" @click="toast.action.onClick()">
      {{ toast.action.label }}
    </button>
  </div>
</template>
