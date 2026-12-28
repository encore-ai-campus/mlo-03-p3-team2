<script setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import AdminTopbar from '../features/admin/components/AdminTopbar.vue'
import { fetchBroadcastDetail, fetchRecentChat } from '../features/admin/api/console.js'
import ProductThumb from '../features/live/components/ProductThumb.vue'
import { formatNumber } from '../shared/format.js'

const props = defineProps({ routeKey: { type: String, required: true } })
const router = useRouter()
const detail = ref(null)
const messages = ref([])
const loading = ref(true)
const error = ref('')
const panel = ref('broadcast')
const notice = ref('')
const status = computed(() => detail.value?.ended_at
  ? '종료'
  : detail.value?.started_at ? '송출 중' : '송출 전')

function dateLabel(value) {
  if (!value) return '시간 정보 없음'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '시간 정보 없음' : new Intl.DateTimeFormat('ko-KR', {
    month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false,
  }).format(date)
}

watch(() => props.routeKey, async (routeKey, _, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  loading.value = true
  error.value = ''
  notice.value = ''
  panel.value = 'broadcast'
  detail.value = null
  messages.value = []
  try {
    const broadcast = await fetchBroadcastDetail(routeKey, controller.signal)
    if (controller.signal.aborted) return
    detail.value = broadcast
  } catch (cause) {
    if (!controller.signal.aborted) error.value = cause.message
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
  if (controller.signal.aborted || detail.value?.broadcast_type !== 'live') return
  try {
    const recent = await fetchRecentChat(routeKey, controller.signal)
    if (!controller.signal.aborted) messages.value = recent
  } catch {
    if (!controller.signal.aborted) notice.value = '최근 채팅 이력을 불러오지 못했습니다.'
  }
}, { immediate: true })

function showStats() {
  panel.value = 'stats'
  notice.value = '방송 통계 API가 아직 없어 통계를 표시할 수 없습니다.'
}
</script>

<template>
  <div class="admin-console">
    <AdminTopbar :active="detail?.broadcast_type === 'replay' ? 'replays' : 'live'" />
    <main class="admin-detail-main">
      <button class="admin-back" type="button" @click="router.push(detail?.broadcast_type === 'replay' ? '/replays' : '/')">
        {{ detail?.broadcast_type === 'replay' ? '← 다시보기 목록으로' : '← 방송 목록으로' }}
      </button>
      <p v-if="loading" class="admin-detail-state">방송 정보를 불러오는 중…</p>
      <section v-else-if="error" class="admin-detail-state admin-detail-state--error">
        <h1>방송 정보를 표시할 수 없습니다.</h1><p>{{ error }}</p>
        <button class="admin-detail-button" type="button" @click="router.push('/')">방송 목록으로</button>
      </section>
      <template v-else-if="detail">
        <div class="admin-detail-heading">
          <div>
            <div class="admin-detail-title-line">
              <h1>{{ detail.title }}</h1>
              <span class="admin-status" :class="`admin-status--${status === '송출 중' ? 'live' : status === '종료' ? 'ended' : 'waiting'}`">{{ status }}</span>
            </div>
            <p>{{ detail.channel?.name }}<template v-if="detail.category"> · {{ detail.category }}</template> · {{ dateLabel(detail.started_at) }} 시작</p>
          </div>
          <div class="admin-detail-actions">
            <button class="admin-detail-button" type="button" disabled title="관리자 세션 API 미연동">송출 종료</button>
            <span>송출 제어 API 미연동</span>
          </div>
        </div>

        <p v-if="notice" class="admin-detail-notice" role="status">{{ notice }}</p>

        <div class="admin-detail-tabs" role="tablist" aria-label="방송 상세">
          <button type="button" role="tab" :aria-selected="panel === 'broadcast'" :class="{ 'is-active': panel === 'broadcast' }" @click="panel = 'broadcast'">방송 화면</button>
          <button type="button" role="tab" :aria-selected="panel === 'stats'" :class="{ 'is-active': panel === 'stats' }" @click="showStats">방송 통계</button>
        </div>

        <section v-if="panel === 'broadcast'" class="admin-detail-grid">
          <div class="admin-detail-main-column">
            <section class="admin-card admin-preview-card">
              <div class="admin-card-heading"><div><p class="admin-card-kicker">LIVE PREVIEW</p><h2>영상 미리보기</h2></div><span class="admin-source-tag">{{ detail.video_url ? 'API 영상' : '영상 없음' }}</span></div>
              <video v-if="detail.video_url" class="admin-video" :src="detail.video_url" :poster="detail.thumbnail_url || undefined" controls playsinline preload="metadata" />
              <div v-else class="admin-video-empty"><span>▶</span><strong>등록된 영상이 없습니다.</strong><p>방송의 video_url이 등록되면 여기에서 재생할 수 있습니다.</p></div>
              <div class="admin-preview-foot"><span>시청 누적 {{ detail.view_count.toLocaleString('ko-KR') }}회</span><span>{{ dateLabel(detail.started_at) }} 시작</span></div>
            </section>

            <section v-if="detail.broadcast_type === 'live'" class="admin-card admin-chat-card">
              <div class="admin-card-heading"><div><p class="admin-card-kicker">REST HISTORY</p><h2>최근 채팅</h2></div><span class="admin-source-tag">최근 {{ messages.length }}개</span></div>
              <p class="admin-chat-caption">방송 채팅 이력 API에서 조회한 내용입니다. 실시간 수신은 연결되지 않았습니다.</p>
              <div v-if="messages.length" class="admin-chat-list" aria-label="최근 채팅 메시지">
                <article v-for="message in messages" :key="message.id" class="admin-chat-message">
                  <div><strong>{{ message.login_id }}</strong><time>{{ dateLabel(message.sent_at) }}</time></div>
                  <p>{{ message.body }}</p>
                </article>
              </div>
              <p v-else class="admin-empty-chat">최근 채팅이 없습니다.</p>
            </section>
          </div>

          <aside class="admin-card admin-products-card">
            <div class="admin-card-heading"><div><p class="admin-card-kicker">CATALOG</p><h2>방송 상품 <span>{{ detail.products.length }}</span></h2></div></div>
            <p class="admin-product-hint">대표 상품은 목록의 첫 번째 상품입니다.</p>
            <div v-if="detail.products.length" class="admin-product-list">
              <article v-for="(product, index) in detail.products" :key="product.id" class="admin-product-row">
                <div class="admin-product-thumb"><span v-if="index === 0" class="admin-product-badge">대표</span><ProductThumb :product="product" :size="144" :alt="`${product.name} 이미지`"><span>상품</span></ProductThumb></div>
                <div class="admin-product-copy"><strong>{{ product.name }}</strong><b>{{ formatNumber(product.sale_price) }}원</b><span>{{ detail.channel?.name }} · 재고 {{ product.stock_qty.toLocaleString('ko-KR') }}개</span></div>
              </article>
            </div>
            <p v-else class="admin-products-empty">연결된 상품이 없습니다.</p>
            <button class="admin-detail-button admin-detail-button--wide" type="button" disabled title="상품 연결 API 미연동">등록된 상품 연결</button>
            <RouterLink class="admin-detail-button admin-detail-button--wide" to="/products">상품 등록 화면</RouterLink>
            <p class="admin-api-note">상품 연결 API는 아직 준비되지 않았습니다.</p>
          </aside>
        </section>

        <section v-else class="admin-card admin-stats-empty">
          <span class="admin-stats-icon">↗</span><h2>방송 통계를 표시할 수 없습니다.</h2>
          <p>현재 API는 누적 조회 수만 제공합니다. 시청자·채팅·상품 성과 통계 API가 준비되면 연결합니다.</p>
          <div class="admin-single-metric"><span>누적 조회 수</span><strong>{{ detail.view_count.toLocaleString('ko-KR') }}</strong></div>
        </section>
      </template>
    </main>
  </div>
</template>

<style scoped>
.admin-console { min-height: 100vh; background: #f4f5f7; color: #17191d; }
.admin-detail-main { width: min(1180px, calc(100% - 48px)); margin: 0 auto; padding: 28px 0 56px; }
.admin-back { margin-bottom: 20px; color: #747983; font-size: 13px; font-weight: 650; }
.admin-back:hover { color: #17191d; }
.admin-detail-heading { display: flex; justify-content: space-between; align-items: center; gap: 20px; margin-bottom: 22px; }
.admin-detail-title-line { display: flex; align-items: center; gap: 12px; }
.admin-detail-title-line h1 { font-size: clamp(23px, 3vw, 30px); letter-spacing: -.05em; }
.admin-detail-heading p { margin-top: 8px; color: #888c95; font-size: 13px; }
.admin-status { display: inline-flex; align-items: center; min-height: 27px; padding: 0 10px; border-radius: 8px; font-size: 11px; font-weight: 750; white-space: nowrap; }
.admin-status--live { color: #bd2949; background: #fff0f3; }
.admin-status--waiting { color: #3671b7; background: #eff6ff; }
.admin-status--ended { color: #6f737d; background: #f0f1f3; }
.admin-detail-actions { display: flex; align-items: center; gap: 10px; }
.admin-detail-actions span, .admin-api-note { color: #9699a1; font-size: 11px; }
.admin-detail-button { min-height: 38px; display: inline-flex; align-items: center; justify-content: center; padding: 0 14px; border: 1px solid #dfe1e5; border-radius: 9px; background: #fff; color: #30333a; font-size: 12px; font-weight: 680; }
.admin-detail-button:disabled { color: #a2a5ad; background: #f4f5f6; cursor: not-allowed; }
.admin-detail-tabs { display: flex; gap: 4px; margin-bottom: 16px; border-bottom: 1px solid #dedfe3; }
.admin-detail-tabs button { position: relative; min-height: 45px; padding: 0 15px; color: #858992; font-size: 13px; font-weight: 680; }
.admin-detail-tabs button.is-active { color: #bd2949; }
.admin-detail-tabs button.is-active::after { position: absolute; right: 10px; bottom: -1px; left: 10px; height: 2px; background: #d53a58; content: ''; }
.admin-detail-grid { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(300px, .8fr); align-items: start; gap: 16px; }
.admin-detail-main-column { display: grid; gap: 16px; }
.admin-card { overflow: hidden; border: 1px solid #e5e6e9; border-radius: 14px; background: #fff; box-shadow: 0 4px 20px rgb(24 30 44 / 3%); }
.admin-preview-card, .admin-chat-card, .admin-products-card { padding: 20px; }
.admin-card-heading { display: flex; align-items: center; justify-content: space-between; gap: 14px; margin-bottom: 16px; }
.admin-card-kicker { margin-bottom: 4px; color: #a2a5ac; font-size: 9px; font-weight: 800; letter-spacing: .12em; }
.admin-card-heading h2 { font-size: 17px; letter-spacing: -.03em; }
.admin-card-heading h2 span { color: #9699a1; font-size: 13px; }
.admin-source-tag { padding: 6px 9px; border-radius: 999px; background: #f3f4f6; color: #737781; font-size: 10px; font-weight: 700; white-space: nowrap; }
.admin-video { display: block; width: 100%; max-height: 500px; aspect-ratio: 16 / 9; border-radius: 10px; background: #111; object-fit: contain; }
.admin-video-empty { aspect-ratio: 16 / 9; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; border-radius: 10px; background: #191a1d; color: #fff; text-align: center; }
.admin-video-empty span { display: grid; width: 46px; height: 46px; place-items: center; border: 1px solid #55575d; border-radius: 50%; color: #db3152; }
.admin-video-empty strong { font-size: 14px; }
.admin-video-empty p { max-width: 330px; color: #a7a9ae; font-size: 11px; }
.admin-preview-foot { display: flex; justify-content: space-between; gap: 12px; padding-top: 14px; color: #828690; font-size: 11px; }
.admin-chat-caption { margin-top: -7px; margin-bottom: 13px; color: #92959d; font-size: 11px; }
.admin-chat-list { max-height: 300px; overflow: auto; }
.admin-chat-message { padding: 12px 0; border-top: 1px solid #f0f0f2; }
.admin-chat-message > div { display: flex; align-items: center; gap: 9px; }
.admin-chat-message strong { color: #4a4e57; font-size: 11px; }
.admin-chat-message time { color: #a0a3aa; font-size: 10px; }
.admin-chat-message p { margin-top: 6px; color: #23252a; font-size: 13px; }
.admin-empty-chat, .admin-products-empty { padding: 30px 0; color: #9699a1; font-size: 12px; text-align: center; }
.admin-product-hint { margin-top: -7px; margin-bottom: 13px; color: #92959d; font-size: 11px; }
.admin-product-list { border-top: 1px solid #efeff1; }
.admin-product-row { display: flex; align-items: center; gap: 12px; padding: 14px 0; border-bottom: 1px solid #efeff1; }
.admin-product-thumb { position: relative; width: 66px; height: 66px; flex: 0 0 auto; overflow: hidden; display: grid; place-items: center; border-radius: 10px; background: #f3f4f6; color: #aaa; font-size: 11px; }
.admin-product-thumb :deep(.pimg) { width: 100%; height: 100%; object-fit: cover; }
.admin-product-badge { position: absolute; z-index: 1; top: 5px; left: 5px; padding: 3px 5px; border-radius: 4px; background: #202126; color: #fff; font-size: 9px; }
.admin-product-copy { min-width: 0; display: grid; gap: 4px; }
.admin-product-copy > strong { overflow: hidden; color: #30333a; font-size: 12px; font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }
.admin-product-copy b { font-size: 13px; }
.admin-product-copy span { color: #92959d; font-size: 10px; }
.admin-detail-button--wide { width: 100%; margin-top: 10px; }
a.admin-detail-button--wide { text-decoration: none; }
.admin-api-note { margin-top: 10px; text-align: center; }
.admin-stats-empty { max-width: 680px; margin: 28px auto; padding: 42px 32px; text-align: center; }
.admin-stats-icon { display: grid; width: 48px; height: 48px; margin: 0 auto 14px; place-items: center; border-radius: 14px; background: #fff0f3; color: #c52e4d; font-size: 23px; }
.admin-stats-empty h2 { font-size: 19px; }
.admin-stats-empty > p { max-width: 470px; margin: 9px auto 22px; color: #888c95; font-size: 12px; }
.admin-single-metric { width: min(360px, 100%); display: flex; justify-content: space-between; margin: auto; padding: 15px 17px; border: 1px solid #e9eaed; border-radius: 10px; color: #777b84; font-size: 12px; }
.admin-single-metric strong { color: #17191d; font-variant-numeric: tabular-nums; }
.admin-detail-state { margin: 48px auto; padding: 40px; border: 1px solid #e5e6e9; border-radius: 14px; background: #fff; color: #777b84; text-align: center; }
.admin-detail-state h1 { color: #17191d; font-size: 20px; }
.admin-detail-state p { margin: 10px 0 20px; }
.admin-detail-state--error { color: #ae2d49; }
.admin-detail-notice { margin: 0 0 14px; padding: 11px 14px; border: 1px solid #f0d8a7; border-radius: 9px; background: #fffaf0; color: #775c27; font-size: 12px; }
@media (max-width: 850px) { .admin-detail-grid { grid-template-columns: 1fr; } }
@media (max-width: 600px) {
  .admin-detail-main { width: calc(100% - 28px); padding-top: 20px; }
  .admin-detail-heading { align-items: flex-start; flex-direction: column; }
  .admin-detail-actions { width: 100%; justify-content: space-between; }
  .admin-preview-card, .admin-chat-card, .admin-products-card { padding: 15px; }
}
</style>
