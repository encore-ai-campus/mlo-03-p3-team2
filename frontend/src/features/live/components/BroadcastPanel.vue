<script setup>
import { omniUrl } from '../../../shared/omni.js'
import { computed, nextTick, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { formatDuration } from '../../../shared/format'
import { categoryName } from '../data/broadcastCatalog'
import { useShop } from '../hooks/useShop'
import ProductPrice from './ProductPrice.vue'
import ProductThumb from './ProductThumb.vue'

const props = defineProps({
  item: { type: Object, required: true },
  isOpen: Boolean,
})
defineEmits(['close'])
const tab = defineModel('tab', { type: String, required: true })

const body = useTemplateRef('body')
const route = useRoute()
const router = useRouter()
const { addProductToCart, isCartMutating } = useShop()

async function putInCart(product) {
  if (omniUrl(product)) {
    return router.push({
      path: `/products/${product.id}`,
      query: { broadcast_id: props.item.dbId || props.item.broadcastId },
    })
  }
  const { item } = props
  const returnTo = route.fullPath
  const result = await addProductToCart(product.id, 1, item.dbId || item.broadcastId)
  if (result === 'login' && route.fullPath === returnTo) {
    await router.push({ path: '/login', query: { returnTo } })
  }
}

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
</script>

<template>
  <aside class="panel" :class="{ 'is-open': isOpen }" aria-label="방송 정보">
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
            <RouterLink class="pitem__name" :to="{
              path: `/products/${product.id}`,
              query: { broadcast_id: item.dbId || item.broadcastId },
            }">
              {{ product.name }}
            </RouterLink>
            <p class="pitem__price"><ProductPrice :product="product" /></p>
            <p v-if="product.stock && product.stock < 100" class="pitem__meta">
              <b>{{ product.stock }}개 남음</b>
            </p>
          </div>
          <button
            class="btn-buy"
            :class="{ 'btn-buy--omni': Boolean(omniUrl(product)) }"
            type="button"
            :disabled="isCartMutating || product.stock === 0"
            @click="putInCart(product)"
          >
            {{ product.stock === 0 ? '품절' : omniUrl(product) ? '상품페이지' : '장바구니 담기' }}
          </button>
        </div>
      </template>
      <template v-else>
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

<style scoped>
.btn-buy--omni {
  background: #008566;
  color: #fff;
}
.btn-buy--omni:hover:not(:disabled) {
  background: #006f55;
  filter: none;
}
</style>
