<script setup>
import { computed, nextTick, useTemplateRef, watch } from 'vue'
import { formatDuration, formatNumber } from '../../../shared/format'
import { categoryName, channelOf } from '../data/broadcastCatalog'
import { useShop } from '../hooks/useShop'
import ChannelAvatar from './ChannelAvatar.vue'
import ProductThumb from './ProductThumb.vue'

const props = defineProps({
  item: { type: Object, required: true },
  isOpen: Boolean,
})
defineEmits(['close'])
const tab = defineModel('tab', { type: String, required: true })

const panel = useTemplateRef('panel')
const body = useTemplateRef('body')
const { addToCart } = useShop()
const channel = computed(() => channelOf(props.item))
const schedule = computed(() => {
  const { type, startedMin, aired, sec } = props.item
  if (type === 'live') return `${startedMin}분 전 시작`
  if (type === 'replay') return `${aired} 방송`
  return `${formatDuration(sec)} 길이`
})

watch(tab, async () => {
  await nextTick()
  if (body.value) body.value.scrollTop = 0
})

function flash() {
  body.value.scrollTop = 0
  panel.value.classList.remove('is-flash')
  void panel.value.offsetWidth // 애니메이션을 처음부터 다시 시작한다.
  panel.value.classList.add('is-flash')
}
defineExpose({ flash })
</script>

<template>
  <aside ref="panel" class="panel" :class="{ 'is-open': isOpen }" aria-label="방송 정보">
    <button class="panel__handle" type="button" aria-label="닫기" @click="$emit('close')" />
    <div class="panel__tabs" role="tablist">
      <button
        type="button"
        role="tab"
        :class="{ 'is-active': tab === 'products' }"
        :aria-selected="tab === 'products'"
        @click="tab = 'products'"
      >
        상품 <em>{{ item.products.length }}</em>
      </button>
      <button
        type="button"
        role="tab"
        :class="{ 'is-active': tab === 'notice' }"
        :aria-selected="tab === 'notice'"
        @click="tab = 'notice'"
      >
        공지
      </button>
    </div>
    <div ref="body" class="panel__body">
      <template v-if="tab === 'products'">
        <p v-if="!item.products.length" class="pblock">아직 등록된 상품이 없어요.</p>
        <div v-for="(product, index) in item.products" :key="index" class="pitem">
          <span class="pitem__thumb">
            <small v-if="index === 0">대표</small><ProductThumb :product="product" :size="180" />
          </span>
          <div class="pitem__info">
            <RouterLink class="pitem__name" :to="`/products/demo-${item.routeId}-${index + 1}`">
              {{ product.name }}
            </RouterLink>
            <p class="pitem__price"><b>{{ formatNumber(product.price) }}원</b></p>
            <p v-if="product.stock && product.stock < 100" class="pitem__meta">
              <b>{{ product.stock }}개 남음</b>
            </p>
          </div>
          <button class="btn-buy" type="button" @click="addToCart(item.id, index)">
            장바구니 담기
          </button>
        </div>
      </template>
      <template v-else>
        <div class="pblock">
          <div class="chinfo">
            <ChannelAvatar :channel="channel" large />
            <div>
              <strong>{{ channel.name }}</strong>
            </div>
          </div>
        </div>
        <div v-if="item.notice" class="pblock">
          <h3>📢 공지사항</h3>
          <p>{{ item.notice }}</p>
        </div>
        <div class="pblock">
          <h3>방송 정보</h3>
          <dl class="info-list">
            <dt>카테고리</dt><dd>{{ item.categoryLabel || categoryName(item.category) }}</dd>
            <dt>방송 시간</dt><dd>{{ schedule }}</dd>
            <dt>상품 수</dt><dd>{{ item.products.length }}개</dd>
          </dl>
        </div>
      </template>
    </div>
  </aside>
</template>
