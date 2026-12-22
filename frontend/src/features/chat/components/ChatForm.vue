<script setup>
import { ref } from 'vue'

const props = defineProps({
  placeholder: { type: String, required: true },
  canSend: Boolean,
  send: { type: Function, default: () => false },
})
const text = ref('')

function submit() {
  const body = text.value.trim()
  if (body && props.send(body)) text.value = ''
}
</script>

<template>
  <form class="chat-form" @submit.prevent="submit">
    <input
      v-model="text"
      maxlength="60"
      aria-label="채팅 입력"
      :placeholder="placeholder"
      :disabled="!canSend"
    />
    <button type="submit" :disabled="!canSend">전송</button>
  </form>
</template>
