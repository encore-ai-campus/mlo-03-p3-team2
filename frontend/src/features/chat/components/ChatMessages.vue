<script setup>
import { useTemplateRef, watch } from 'vue'

const props = defineProps({ messages: { type: Array, default: () => [] } })
const list = useTemplateRef('list')

watch(() => props.messages.at(-1)?.id, () => {
  list.value.scrollTop = list.value.scrollHeight
}, { flush: 'post' })
</script>

<template>
  <div ref="list" class="stage__chat" aria-live="off">
    <p v-for="message in messages" :key="message.id" class="chat">
      <b>{{ message.login_id }}</b>{{ message.body }}
    </p>
  </div>
</template>
