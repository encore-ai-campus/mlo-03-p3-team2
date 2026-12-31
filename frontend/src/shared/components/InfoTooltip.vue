<script setup>
import { onBeforeUnmount, ref, useId } from 'vue'

defineProps({
  label: { type: String, required: true },
  lines: { type: Array, required: true },
  text: String,
})

const id = useId()
const trigger = ref(null)
const icon = ref(null)
const tooltip = ref(null)
let closeTimer
let isOpen = false
let isPinned = false

function open() {
  clearTimeout(closeTimer)
  if (isOpen || !tooltip.value.showPopover) return

  const bubble = tooltip.value
  bubble.showPopover()
  isOpen = true
  const anchor = icon.value.getBoundingClientRect()
  const { width, height } = bubble.getBoundingClientRect()
  const left = anchor.left + (anchor.width - width) / 2
  const top = anchor.top - height - 8
  bubble.style.left = Math.max(8, Math.min(left, document.documentElement.clientWidth - width - 8)) + 'px'
  bubble.style.top = (top >= 8 ? top : anchor.bottom + 8) + 'px'

  document.addEventListener('pointerdown', closeOutside, true)
  document.addEventListener('keydown', closeOnEscape)
  window.addEventListener('scroll', close, true)
  window.addEventListener('resize', close)
}

function close() {
  clearTimeout(closeTimer)
  if (!isOpen) return
  isOpen = false
  isPinned = false
  tooltip.value.hidePopover()
  document.removeEventListener('pointerdown', closeOutside, true)
  document.removeEventListener('keydown', closeOnEscape)
  window.removeEventListener('scroll', close, true)
  window.removeEventListener('resize', close)
}

function closeOutside(event) {
  if (!trigger.value.contains(event.target) && !tooltip.value.contains(event.target)) close()
}

function closeOnEscape(event) {
  if (event.key === 'Escape') close()
}

function onPointerEnter(event) {
  if (event.pointerType !== 'touch') open()
}

function scheduleClose(event) {
  if (event.pointerType === 'touch') return
  clearTimeout(closeTimer)
  closeTimer = setTimeout(close, 150)
}

function toggle() {
  if (isPinned) {
    close()
  } else {
    open()
    isPinned = isOpen
  }
}

onBeforeUnmount(close)
</script>

<template>
  <span class="info-tooltip">
    <button
      ref="trigger" type="button" class="info-trigger" :aria-label="label" :aria-describedby="id"
      @pointerenter="onPointerEnter" @pointerleave="scheduleClose"
      @focus="open" @blur="close" @click="toggle"
    >
      <span v-if="text">{{ text }}</span>
      <span ref="icon" class="info-icon" aria-hidden="true">?</span>
    </button>
    <span
      :id="id" ref="tooltip" class="info-bubble" popover="manual" role="tooltip"
      @pointerenter="onPointerEnter" @pointerleave="scheduleClose"
    >
      <span v-for="(line, index) in lines" :key="index" class="info-line" role="paragraph">{{ line }}</span>
    </span>
  </span>
</template>

<style scoped>
.info-tooltip { display: inline-flex; vertical-align: middle; }
.info-trigger {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px;
  margin: -5px;
  white-space: nowrap;
}
.info-trigger:focus-visible { outline: 2px solid #475569; border-radius: 4px; }
.info-icon {
  box-sizing: border-box;
  display: inline-grid;
  place-items: center;
  width: 14px;
  height: 14px;
  border: 1px solid currentColor;
  border-radius: 50%;
  color: #94a3b8;
  font-size: 10px;
  font-weight: 600;
  line-height: 1;
}
.info-trigger:hover .info-icon, .info-trigger:focus .info-icon { color: #475569; }
.info-bubble {
  position: fixed;
  inset: auto;
  margin: 0;
  box-sizing: border-box;
  width: max-content;
  max-width: min(240px, calc(100vw - 16px));
  padding: 8px 12px;
  border: 1px solid rgb(100 116 139 / 50%);
  border-radius: 8px;
  background: #475569;
  box-shadow: 0 10px 15px -3px rgb(15 23 42 / 10%), 0 4px 6px -4px rgb(15 23 42 / 10%);
  color: #f1f5f9;
  font-size: 11px;
  font-weight: 400;
  line-height: 1.625;
  text-align: left;
  white-space: normal;
  word-break: keep-all;
}
.info-line { display: block; }
.info-line:first-child { color: #fff; font-weight: 500; }
.info-line + .info-line { margin-top: 4px; }
</style>
