<script setup>
import { useTemplateRef, watch } from 'vue'

const props = defineProps({
  messages: { type: Array, default: () => [] },
  isLoading: Boolean,
})
const list = useTemplateRef('list')

watch(() => props.messages.at(-1)?.id, () => {
  list.value.scrollTop = list.value.scrollHeight
}, { flush: 'post' })
</script>

<template>
  <div ref="list" class="stage__chat" aria-live="off">
    <template v-if="isLoading && !messages.length">
      <span
        v-for="width in ['62%', '44%', '76%', '52%']"
        :key="width"
        class="skeleton-line"
        :style="{ width }"
        aria-hidden="true"
      />
    </template>
    <p v-for="message in messages" :key="message.id" class="chat">
      <b>{{ message.login_id }}</b>{{ message.body }}
    </p>
  </div>
</template>
