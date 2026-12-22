<script setup>
import { useRouter } from 'vue-router'
import { formatDayTime, formatStart } from '../../../shared/format'
import { channelOf } from '../data/broadcastCatalog'
import { useNow } from '../hooks/useBroadcastTicker'
import AlarmButton from './AlarmButton.vue'
import BroadcastMedia from './BroadcastMedia.vue'
import ChannelLine from './ChannelLine.vue'

const props = defineProps({ item: { type: Object, required: true } })
const router = useRouter()
const now = useNow()
const open = () => router.push(`/live/${props.item.routeId}`)
</script>

<template>
  <article class="sched">
    <div class="sched__thumb" @click="open">
      <BroadcastMedia :item="item" />
      <span class="sched__when">{{ formatStart(item.startAt, now) }}</span>
    </div>
    <div class="sched__body">
      <p class="sched__time">{{ formatDayTime(item.startAt, now) }}</p>
      <ChannelLine :channel="channelOf(item)" />
      <h3 class="sched__title" @click="open">{{ item.title }}</h3>
      <ul class="sched__benefits">
        <li v-for="benefit in item.benefits" :key="benefit">{{ benefit }}</li>
      </ul>
      <AlarmButton :item="item" />
    </div>
  </article>
</template>
