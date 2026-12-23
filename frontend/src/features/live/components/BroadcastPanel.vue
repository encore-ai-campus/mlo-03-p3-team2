<script setup>
import { computed, nextTick, useTemplateRef, watch } from 'vue'
import { formatCompact, formatDayTime, formatDuration, formatNumber } from '../../../shared/format'
import { categoryName, channelOf, COUPONS } from '../data/broadcastCatalog'
import { salePrice } from '../data/cart'
import { useShop } from '../hooks/useShop'
import ChannelAvatar from './ChannelAvatar.vue'
import CouponButton from './CouponButton.vue'
import FollowButton from './FollowButton.vue'
import ProductThumb from './ProductThumb.vue'

const props = defineProps({
  item: { type: Object, required: true },
  isOpen: Boolean,
})
defineEmits(['close'])
const tab = defineModel('tab', { type: String, required: true })

const panel = useTemplateRef('panel')
const body = useTemplateRef('body')
const { coupons, addToCart } = useShop()
const channel = computed(() => channelOf(props.item))
const benefits = computed(() => props.item.benefits || props.item.tags || [])
const schedule = computed(() => {
  const { type, startedMin, aired, sec, startAt } = props.item
  if (type === 'live') return `${startedMin}분 전 시작`
  if (type === 'replay') return `${aired} 방송`
  if (type === 'clip') return `${formatDuration(sec)} 길이`
  return formatDayTime(startAt)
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
        :class="{ 'is-active': tab === 'benefits' }"
        :aria-selected="tab === 'benefits'"
        @click="tab = 'benefits'"
      >
        혜택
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
        <div v-for="(product, index) in item.products" :key="index" class="pitem">
          <span class="pitem__thumb">
            <small v-if="index === 0">대표</small><ProductThumb :product="product" :size="180" />
          </span>
          <div class="pitem__info">
            <p class="pitem__name">{{ product.name }}</p>
            <p v-if="product.discount" class="pitem__orig">{{ formatNumber(product.price) }}원</p>
            <p class="pitem__price">
              <em v-if="product.discount">{{ product.discount }}%</em><b>{{ formatNumber(salePrice(product)) }}원</b>
            </p>
            <p class="pitem__meta">
              <template v-if="product.stock && product.stock < 100">
                <b>{{ product.stock }}개 남음</b> ·
              </template>
              무료배송
            </p>
          </div>
          <button class="btn-buy" type="button" @click="addToCart(item.id, index)">
            {{ item.type === 'upcoming' ? '미리 담기' : '구매하기' }}
          </button>
        </div>
      </template>
      <template v-else-if="tab === 'benefits'">
        <div v-if="benefits.length" class="pblock">
          <h3>이 방송의 혜택</h3>
          <div class="tags"><span v-for="text in benefits" :key="text">{{ text }}</span></div>
        </div>
        <div class="pblock">
          <h3>라이브 쿠폰</h3>
          <div class="mini-coupons">
            <div
              v-for="coupon in COUPONS"
              :key="coupon.id"
              class="mini-coupon"
              :class="{ 'is-owned': coupons.has(coupon.id) }"
              :style="{ '--c1': coupon.theme[0], '--c2': coupon.theme[1] }"
            >
              <div>
                <strong>{{ coupon.amount }}</strong>
                <span>{{ coupon.title }} · {{ coupon.desc }}</span>
              </div>
              <CouponButton :coupon-id="coupon.id" label="받기" />
            </div>
          </div>
        </div>
      </template>
      <template v-else>
        <div class="pblock">
          <div class="chinfo">
            <ChannelAvatar :channel="channel" large />
            <div>
              <strong>{{ channel.name }}</strong>
              <span>팔로워 {{ formatCompact(channel.followers) }}</span>
            </div>
            <FollowButton :item="item" />
          </div>
        </div>
        <div v-if="item.notice" class="pblock">
          <h3>📢 공지사항</h3>
          <p>{{ item.notice }}</p>
        </div>
        <div class="pblock">
          <h3>방송 정보</h3>
          <dl class="info-list">
            <dt>카테고리</dt><dd>{{ categoryName(item.category) }}</dd>
            <dt>방송 시간</dt><dd>{{ schedule }}</dd>
            <dt>상품 수</dt><dd>{{ item.products.length }}개</dd>
          </dl>
        </div>
      </template>
    </div>
  </aside>
</template>
