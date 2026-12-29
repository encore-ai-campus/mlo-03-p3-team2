<script setup>
import { computed, onMounted, onScopeDispose, ref } from 'vue'
import { useRouter } from 'vue-router'
import AdminTopbar from '../features/admin/components/AdminTopbar.vue'
import { createProduct, fetchBroadcastList, fetchProductChannels } from '../features/admin/api/console.js'
import { readSession } from '../features/auth/data/session.js'
import { useSession } from '../features/auth/hooks/useSession'
import ProductThumb from '../features/live/components/ProductThumb.vue'
import { formatNumber } from '../shared/format.js'

const broadcasts = ref([])
const channels = ref([])
const isLoading = ref(true)
const error = ref('')
const productKey = ref('')
const name = ref('')
const channelId = ref('')
const broadcastRouteKey = ref('')
const listPrice = ref('')
const discountRate = ref(0)
const stockQty = ref(0)
const imageUrl = ref('')
const description = ref('')
const isFreeShipping = ref(true)
const saving = ref(false)
const saveError = ref('')
const saved = ref(null)
const router = useRouter()
const { user, syncSession } = useSession()
const controller = new AbortController()
onScopeDispose(() => controller.abort())

const selectedChannel = computed(() => channels.value.find((item) => String(item.id) === channelId.value))
const previewPrice = computed(() => {
  if (listPrice.value === '') return null
  const price = Number(listPrice.value)
  if (!Number.isFinite(price) || price < 0) return null
  return Math.round(price * (100 - Number(discountRate.value)) / 100 / 10) * 10
})
const selectedBroadcast = computed(() => broadcasts.value.find((item) => item.route_key === broadcastRouteKey.value))
const liveTargets = computed(() => broadcasts.value.filter((item) => (
  item.broadcast_type === 'live' && !item.ended_at
)))

async function save() {
  if (saving.value || saved.value || !selectedChannel.value) return
  saving.value = true
  saveError.value = ''
  const product = {
    product_key: productKey.value,
    channel_id: Number(channelId.value),
    name: name.value,
    image_url: imageUrl.value || null,
    list_price: Number(listPrice.value),
    discount_rate: Number(discountRate.value),
    stock_qty: Number(stockQty.value),
    is_free_shipping: isFreeShipping.value,
  }
  try {
    await syncSession()
    controller.signal.throwIfAborted()
    const session = readSession()
    if (user.value?.role !== 'admin' || !session) {
      await router.replace({ name: 'admin-login' })
      return
    }
    saved.value = await createProduct(product, session.access_token, controller.signal)
  } catch (cause) {
    if (!controller.signal.aborted) {
      saveError.value = cause instanceof TypeError
        ? '서버 응답을 받지 못했습니다. 다시 저장하기 전에 상품 키로 등록 여부를 확인해 주세요.'
        : cause.message
    }
  } finally {
    saving.value = false
  }
}

function startNewProduct() {
  productKey.value = ''
  name.value = ''
  channelId.value = ''
  broadcastRouteKey.value = ''
  listPrice.value = ''
  discountRate.value = 0
  stockQty.value = 0
  imageUrl.value = ''
  description.value = ''
  isFreeShipping.value = true
  saved.value = null
}

onMounted(async () => {
  isLoading.value = true
  try {
    const [channelResult, broadcastResult] = await Promise.allSettled([
      fetchProductChannels(controller.signal),
      fetchBroadcastList('live', controller.signal),
    ])
    if (controller.signal.aborted) return
    if (channelResult.status === 'fulfilled') channels.value = channelResult.value
    if (broadcastResult.status === 'fulfilled') broadcasts.value = broadcastResult.value
    error.value = [channelResult, broadcastResult]
      .filter(result => result.status === 'rejected')
      .map(result => result.reason.message)
      .join(' ')
  } finally {
    isLoading.value = false
  }
})
</script>

<template>
  <div class="admin-console">
    <AdminTopbar active="products" />
    <main class="admin-product-main">
      <header class="admin-product-page-head">
        <div><p class="admin-product-eyebrow">상품 관리</p><h1>상품 등록</h1><p>필수 정보를 입력하고 오른쪽 미리보기에서 저장 전 내용을 확인하세요.</p></div>
      </header>

      <p v-if="error" class="admin-product-alert admin-product-alert--error" role="alert">{{ error }}</p>

      <div class="admin-product-layout">
        <form class="admin-product-form" @submit.prevent="save">
          <fieldset class="admin-form-fields" :disabled="saving || Boolean(saved)">
            <section class="admin-form-section" aria-labelledby="admin-product-target-title">
              <div class="admin-form-heading"><span>01</span><div><h2 id="admin-product-target-title">판매 채널과 방송</h2><p>상품을 등록할 채널을 먼저 선택합니다.</p></div></div>
              <label class="admin-field"><span>채널 <b>필수</b></span>
                <select v-model="channelId" :disabled="isLoading || !channels.length" required>
                  <option value="">{{ isLoading ? '채널 확인 중…' : '채널 선택' }}</option>
                  <option v-for="channel in channels" :key="channel.id" :value="String(channel.id)">{{ channel.name }}</option>
                </select>
                <small v-if="!isLoading && !channels.length">등록할 수 있는 상품 채널이 없습니다.</small>
              </label>
              <label class="admin-field"><span>연결할 방송 <b>선택</b></span>
                <select v-model="broadcastRouteKey" :disabled="isLoading">
                  <option value="">방송을 선택하지 않음</option>
                  <option v-for="item in liveTargets" :key="item.route_key" :value="item.route_key">
                    {{ item.title }} ({{ item.started_at ? '송출 중' : '송출 전' }})
                  </option>
                </select>
                <small v-if="selectedBroadcast">선택한 방송: {{ selectedBroadcast.title }}</small>
              </label>
              <p class="admin-form-note">현재 저장 API는 상품과 채널만 저장합니다. 방송 연결과 상품 설명은 저장되지 않습니다.</p>
            </section>

            <section class="admin-form-section" aria-labelledby="admin-product-info-title">
              <div class="admin-form-heading"><span>02</span><div><h2 id="admin-product-info-title">상품 기본 정보</h2><p>상품을 구분하고 미리보기에 표시할 정보를 입력합니다.</p></div></div>
              <label class="admin-field"><span>상품 키 <b>필수</b></span><input v-model.trim="productKey" required maxlength="50" placeholder="예: tomato-500g" /></label>
              <label class="admin-field"><span>상품명 <b>필수</b></span><input v-model.trim="name" required maxlength="200" placeholder="상품명을 입력해 주세요" /></label>
              <label class="admin-field"><span>이미지 주소 <b>선택</b></span><input v-model.trim="imageUrl" type="url" maxlength="2048" placeholder="https://…" /></label>
              <label class="admin-field">
                <span>상품 설명 <b>선택</b></span>
                <textarea v-model.trim="description" rows="4" placeholder="상품의 특징을 입력해 주세요" />
                <small>상품 설명은 미리보기에서만 확인할 수 있습니다.</small>
              </label>
            </section>

            <section class="admin-form-section" aria-labelledby="admin-product-sale-title">
              <div class="admin-form-heading"><span>03</span><div><h2 id="admin-product-sale-title">가격과 배송</h2><p>판매가와 재고는 저장 후 서버 응답으로 확인합니다.</p></div></div>
              <div class="admin-field-row">
                <label class="admin-field"><span>정가 (원) <b>필수</b></span><input v-model="listPrice" type="number" required min="0" max="4294967295" step="1" placeholder="0" /></label>
                <label class="admin-field"><span>할인율 (%)</span><input v-model="discountRate" type="number" min="0" max="100" step="1" /></label>
              </div>
              <label class="admin-field"><span>재고 수량</span><input v-model="stockQty" type="number" min="0" max="4294967295" step="1" /></label>
              <label class="admin-check"><input v-model="isFreeShipping" type="checkbox" /><span>무료 배송</span></label>
              <button class="admin-save" type="submit" :disabled="!selectedChannel">
                {{ saving ? '저장 중…' : saved ? '상품 저장 완료' : selectedBroadcast || description ? '기본 정보만 저장' : '상품 저장' }}
              </button>
            </section>
          </fieldset>
          <p v-if="saveError" class="admin-save-result admin-save-result--error" role="alert">{{ saveError }}</p>
          <p v-if="saved" class="admin-save-result" role="status">
            {{ saved.name }} 상품을 저장했습니다. 상품 ID {{ saved.id }}.
            <template v-if="selectedBroadcast"> 선택한 방송에는 연결되지 않았습니다.</template>
            <template v-if="description"> 상품 설명은 저장되지 않았습니다.</template>
          </p>
          <button v-if="saved" class="admin-new-product" type="button" @click="startNewProduct">새 상품 등록</button>
        </form>

        <aside class="admin-product-preview">
          <div class="admin-preview-heading"><div><p>저장 전 확인</p><h2>상품 미리보기</h2></div><span>입력 내용 반영</span></div>
          <div class="admin-preview-image"><ProductThumb :product="{ image_url: imageUrl }" :size="560" :alt="name || '상품 미리보기 이미지'"><span>상품 이미지 자리</span></ProductThumb></div>
          <div class="admin-preview-copy">
            <p class="admin-preview-channel">{{ selectedChannel?.name || '채널 선택' }}</p>
            <h3>{{ name || '상품명' }}</h3>
            <div class="admin-preview-price"><strong>{{ previewPrice === null ? '판매가' : `${formatNumber(saved?.sale_price ?? previewPrice)}원` }}</strong><del v-if="Number(discountRate) > 0 && Number(listPrice) > 0">{{ formatNumber(Number(listPrice)) }}원</del></div>
            <p class="admin-preview-caption">판매가는 저장 후 서버 응답으로 확정됩니다.</p>
            <p v-if="description" class="admin-preview-description">{{ description }}</p>
          </div>
          <div class="admin-preview-meta"><span>재고</span><strong>{{ Number(stockQty).toLocaleString('ko-KR') }}개</strong><span>배송</span><strong>{{ isFreeShipping ? '무료 배송' : '배송비 별도' }}</strong></div>
        </aside>
      </div>
    </main>
  </div>
</template>

<style scoped>
.admin-console { min-height: 100vh; background: #f4f5f7; color: #17191d; }
.admin-product-main { width: min(1240px, calc(100% - 48px)); margin: 0 auto; padding: 34px 0 58px; }
.admin-product-page-head { margin-bottom: 22px; }
.admin-product-eyebrow { margin-bottom: 6px; color: #a0a3aa; font-size: 10px; font-weight: 800; letter-spacing: .13em; }
.admin-product-page-head h1 { font-size: 30px; letter-spacing: -.05em; }
.admin-product-page-head > div > p:last-child { margin-top: 8px; color: #898d96; font-size: 13px; }
.admin-product-alert { margin-bottom: 12px; padding: 12px 15px; border: 1px solid #f0d8a7; border-radius: 10px; background: #fffaf0; color: #775c27; font-size: 12px; }
.admin-product-alert--error { border-color: #efc6ce; background: #fff5f6; color: #a52c46; }
.admin-product-layout { display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(320px, .8fr); align-items: start; gap: 22px; }
.admin-product-form, .admin-product-preview { overflow: hidden; border: 1px solid #e5e6e9; border-radius: 14px; background: #fff; box-shadow: 0 4px 20px rgb(24 30 44 / 3%); }
.admin-product-preview { position: sticky; top: 24px; }
.admin-form-fields { min-width: 0; border: 0; }
.admin-form-section { padding: 24px; }
.admin-form-section + .admin-form-section { border-top: 1px solid #eeeef0; }
.admin-form-heading { display: flex; gap: 12px; margin-bottom: 20px; }
.admin-form-heading > span { display: grid; width: 30px; height: 30px; flex: 0 0 auto; place-items: center; border-radius: 9px; background: #fff0f3; color: #c52e4d; font-size: 10px; font-weight: 800; }
.admin-form-heading h2 { font-size: 15px; letter-spacing: -.02em; }
.admin-form-heading p { margin-top: 4px; color: #777b84; font-size: 12px; }
.admin-field { display: grid; gap: 7px; margin-top: 15px; color: #40434b; font-size: 13px; font-weight: 680; }
.admin-field > span b { margin-left: 5px; color: #8b8f98; font-size: 10px; font-weight: 500; }
.admin-field input, .admin-field select, .admin-field textarea { width: 100%; min-height: 42px; padding: 0 12px; border: 1px solid #dfe1e5; border-radius: 9px; background: #fff; color: #24262b; font: inherit; font-weight: 450; }
.admin-field textarea { padding-block: 10px; resize: vertical; }
.admin-field input:focus, .admin-field select:focus, .admin-field textarea:focus { outline: 2px solid rgb(219 49 82 / 18%); border-color: #bc7180; }
.admin-field small { color: #777b84; font-size: 11px; font-weight: 450; }
.admin-form-note { margin-top: 15px; padding: 11px 12px; border-radius: 9px; background: #f5f6f7; color: #6e727b; font-size: 11px; line-height: 1.55; }
.admin-field-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.admin-check { display: inline-flex; align-items: center; gap: 8px; margin-top: 17px; color: #474a52; font-size: 12px; }
.admin-check input { accent-color: #c52e4d; }
.admin-save { width: 100%; min-height: 44px; margin-top: 20px; border-radius: 10px; background: #17191d; color: #fff; font-size: 13px; font-weight: 750; }
.admin-save:disabled { background: #c9cbd0; cursor: not-allowed; }
.admin-save-result { margin: 0 24px 16px; padding: 12px 14px; border-radius: 9px; background: #eff7f1; color: #2c6d43; font-size: 12px; line-height: 1.5; }
.admin-save-result--error { background: #fff5f6; color: #a52c46; }
.admin-new-product { margin: 0 24px 22px; color: #33363d; font-size: 12px; font-weight: 700; text-decoration: underline; text-underline-offset: 3px; }
.admin-preview-heading { display: flex; align-items: center; justify-content: space-between; padding: 19px 20px; }
.admin-preview-heading p { color: #a0a3aa; font-size: 9px; font-weight: 800; letter-spacing: .12em; }
.admin-preview-heading h2 { margin-top: 4px; font-size: 16px; }
.admin-preview-heading > span { padding: 5px 9px; border-radius: 999px; background: #f1f2f4; color: #686c75; font-size: 10px; font-weight: 650; }
.admin-preview-image { aspect-ratio: 1.25; display: grid; place-items: center; overflow: hidden; background: #f2f3f5; color: #a4a7ae; font-size: 12px; }
.admin-preview-image :deep(.pimg) { width: 100%; height: 100%; object-fit: cover; }
.admin-preview-copy { padding: 19px 20px; }
.admin-preview-channel { color: #8f939b; font-size: 11px; }
.admin-preview-copy h3 { margin-top: 6px; font-size: 17px; letter-spacing: -.035em; }
.admin-preview-price { display: flex; align-items: baseline; gap: 8px; margin-top: 13px; }
.admin-preview-price strong { font-size: 20px; }
.admin-preview-price del { color: #a1a4ab; font-size: 11px; }
.admin-preview-caption { margin-top: 6px; color: #9a9da4; font-size: 10px; }
.admin-preview-description { margin-top: 14px; overflow-wrap: anywhere; white-space: pre-wrap; font-size: 13px; }
.admin-preview-meta { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; padding: 15px 20px; border-top: 1px solid #eeeef0; color: #898d96; font-size: 11px; }
.admin-preview-meta strong { color: #3c3f46; text-align: right; }
@media (max-width: 860px) {
  .admin-product-layout { grid-template-columns: minmax(0, 1fr); gap: 16px; }
  .admin-product-preview { position: static; }
}
@media (max-width: 600px) {
  .admin-product-main { width: calc(100% - 28px); padding-top: 24px; }
  .admin-form-section { padding: 18px; }
  .admin-field-row { grid-template-columns: 1fr; gap: 0; }
  .admin-save-result { margin-right: 18px; margin-left: 18px; }
  .admin-new-product { margin-right: 18px; margin-left: 18px; }
}
</style>
