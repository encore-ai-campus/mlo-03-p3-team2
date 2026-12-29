<script setup>
import { computed, onMounted, onScopeDispose, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import AdminTopbar from '../features/admin/components/AdminTopbar.vue'
import { fetchChannels, saveChannel } from '../features/admin/api/channels.js'
import { readSession } from '../features/auth/data/session.js'
import { useSession } from '../features/auth/hooks/useSession'

const router = useRouter()
const { user, syncSession } = useSession()
const channels = ref([])
const isLoading = ref(true)
const loadError = ref('')
const isSaving = ref(false)
const saveError = ref('')
const notice = ref('')
const editingId = ref(null)
const form = reactive({
  name: '',
  description: '',
  avatar_emoji: '',
  avatar_url: '',
  banner_url: '',
})
const isEditing = computed(() => editingId.value !== null)
const controller = new AbortController()
onScopeDispose(() => controller.abort())

function resetForm() {
  editingId.value = null
  form.name = ''
  form.description = ''
  form.avatar_emoji = ''
  form.avatar_url = ''
  form.banner_url = ''
  saveError.value = ''
  notice.value = ''
}

function editChannel(channel) {
  editingId.value = channel.id
  form.name = channel.name
  form.description = channel.description ?? ''
  form.avatar_emoji = channel.avatar_emoji ?? ''
  form.avatar_url = channel.avatar_url ?? ''
  form.banner_url = channel.banner_url ?? ''
  saveError.value = ''
  notice.value = ''
}

function payloadFromForm() {
  return {
    name: form.name.trim(),
    description: form.description.trim() || null,
    avatar_emoji: form.avatar_emoji.trim() || null,
    avatar_url: form.avatar_url.trim() || null,
    banner_url: form.banner_url.trim() || null,
  }
}

async function sessionToken() {
  await syncSession()
  controller.signal.throwIfAborted()
  const session = readSession()
  if (user.value?.role !== 'admin' || !session) {
    await router.replace({ name: 'admin-login' })
    return null
  }
  return session.access_token
}

async function loadChannels() {
  isLoading.value = true
  loadError.value = ''
  try {
    const token = await sessionToken()
    if (!token) return
    channels.value = await fetchChannels(token, controller.signal)
  } catch (cause) {
    if (!controller.signal.aborted) loadError.value = cause.message
  } finally {
    if (!controller.signal.aborted) isLoading.value = false
  }
}

async function submit() {
  if (isSaving.value) return
  isSaving.value = true
  saveError.value = ''
  notice.value = ''
  try {
    const token = await sessionToken()
    if (!token) return
    const saved = await saveChannel(editingId.value, payloadFromForm(), token, controller.signal)
    channels.value = [...channels.value.filter((channel) => channel.id !== saved.id), saved]
      .sort((left, right) => left.name.localeCompare(right.name, 'ko') || left.id - right.id)
    resetForm()
    notice.value = `${saved.name} 채널 정보를 저장했습니다.`
  } catch (cause) {
    if (!controller.signal.aborted) {
      saveError.value = cause instanceof TypeError
        ? '서버 응답을 받지 못했습니다. 저장 결과를 확인한 뒤 다시 시도해 주세요.'
        : cause.message
    }
  } finally {
    isSaving.value = false
  }
}

onMounted(loadChannels)
</script>

<template>
  <div class="admin-channels">
    <AdminTopbar active="channels" />
    <main class="channels-main">
      <header class="channels-heading">
        <div>
          <p class="channels-eyebrow">STORE CATALOG</p>
          <h1>채널(상점) 관리</h1>
          <p>채널 소개와 이미지를 관리합니다. 상품과 방송에 연결된 채널은 삭제하지 않습니다.</p>
        </div>
        <button class="channels-button" type="button" @click="resetForm">새 채널</button>
      </header>

      <p v-if="loadError" class="channels-alert channels-alert--error" role="alert">{{ loadError }}</p>
      <p v-if="notice" class="channels-alert channels-alert--success" role="status">{{ notice }}</p>

      <div class="channels-layout">
        <section class="channels-card" aria-labelledby="channel-list-title">
          <div class="channels-card-heading">
            <div><h2 id="channel-list-title">등록된 채널</h2><p>{{ channels.length }}개 상점</p></div>
            <span class="channels-count">{{ channels.length }}</span>
          </div>
          <p v-if="isLoading" class="channels-state" role="status">채널을 불러오는 중…</p>
          <p v-else-if="loadError" class="channels-state">채널 목록을 불러오지 못했습니다.</p>
          <p v-else-if="!channels.length && !loadError" class="channels-state">등록된 채널이 없습니다. 첫 채널을 추가해 주세요.</p>
          <ul v-else class="channels-list">
            <li v-for="channel in channels" :key="channel.id">
              <button
                class="channel-row"
                :class="{ 'channel-row--selected': editingId === channel.id }"
                type="button"
                @click="editChannel(channel)"
              >
                <span class="channel-avatar">
                  <img v-if="channel.avatar_url" :src="channel.avatar_url" :alt="''" />
                  <span v-else>{{ channel.avatar_emoji || channel.name.slice(0, 1) }}</span>
                </span>
                <span class="channel-row-copy">
                  <strong>{{ channel.name }}</strong>
                  <span>{{ channel.description || '소개글이 없습니다.' }}</span>
                </span>
                <span class="channel-row-action">수정</span>
              </button>
            </li>
          </ul>
        </section>

        <section class="channels-card channels-editor" aria-labelledby="channel-form-title">
          <div class="channels-card-heading">
            <div>
              <p class="channels-eyebrow">{{ isEditing ? `CHANNEL ${editingId}` : 'NEW CHANNEL' }}</p>
              <h2 id="channel-form-title">{{ isEditing ? '상점 정보 수정' : '상점 등록' }}</h2>
            </div>
            <button v-if="isEditing" class="channels-text-button" type="button" @click="resetForm">수정 취소</button>
          </div>

          <form @submit.prevent="submit">
            <fieldset :disabled="isSaving">
              <label class="channels-field">
                <span>상점 이름 <b>*</b></span>
                <input v-model="form.name" required maxlength="100" placeholder="예: 오늘의 식탁" />
              </label>
              <label class="channels-field">
                <span>상점 소개</span>
                <textarea v-model="form.description" rows="4" maxlength="500" placeholder="상점과 판매 상품을 소개해 주세요." />
                <small>{{ form.description.length }}/500자</small>
              </label>
              <div class="channels-preview">
                <div class="channels-preview-banner" :style="form.banner_url ? { backgroundImage: `url(${form.banner_url})` } : undefined">
                  <span v-if="!form.banner_url">배너 미리보기</span>
                </div>
                <div class="channels-preview-profile">
                  <span class="channels-preview-avatar">
                    <img v-if="form.avatar_url" :src="form.avatar_url" alt="" />
                    <span v-else>{{ form.avatar_emoji || form.name.slice(0, 1) || 'E' }}</span>
                  </span>
                  <div><strong>{{ form.name || '상점 이름' }}</strong><span>{{ form.description || '상점 소개' }}</span></div>
                </div>
              </div>
              <div class="channels-fields-row">
                <label class="channels-field">
                  <span>프로필 이모지</span>
                  <input v-model="form.avatar_emoji" maxlength="16" placeholder="예: 🍓" />
                </label>
                <label class="channels-field">
                  <span>프로필 이미지 URL</span>
                  <input v-model.trim="form.avatar_url" type="url" maxlength="2048" placeholder="https://…" />
                </label>
              </div>
              <label class="channels-field">
                <span>배너 이미지 URL</span>
                <input v-model.trim="form.banner_url" type="url" maxlength="2048" placeholder="https://…" />
              </label>
            </fieldset>
            <p v-if="saveError" class="channels-alert channels-alert--error" role="alert">{{ saveError }}</p>
            <button class="channels-submit" type="submit" :disabled="isSaving || !form.name.trim()">
              {{ isSaving ? '저장 중…' : isEditing ? '변경 사항 저장' : '채널 등록' }}
            </button>
          </form>
        </section>
      </div>
    </main>
  </div>
</template>

<style scoped>
.admin-channels { min-height: 100vh; background: #f5f6f8; color: #22242a; }
.channels-main { width: min(1240px, calc(100% - 48px)); margin: 0 auto; padding: 34px 0 60px; }
.channels-heading { display: flex; align-items: end; justify-content: space-between; gap: 20px; margin-bottom: 22px; }
.channels-eyebrow { margin-bottom: 7px; color: #a0a3aa; font-size: 10px; font-weight: 800; letter-spacing: .13em; }
.channels-heading h1 { font-size: 30px; letter-spacing: -.05em; }
.channels-heading > div > p:last-child { margin-top: 8px; color: #858993; font-size: 13px; }
.channels-button, .channels-submit { min-height: 42px; padding: 0 17px; border-radius: 10px; background: #17191d; color: #fff; font-size: 13px; font-weight: 720; white-space: nowrap; }
.channels-button:hover, .channels-submit:hover:not(:disabled) { background: #34373e; }
.channels-alert { margin-bottom: 12px; padding: 12px 15px; border: 1px solid #d9e9de; border-radius: 10px; background: #f2faf4; color: #326443; font-size: 12px; }
.channels-alert--error { border-color: #efc6ce; background: #fff5f6; color: #a52c46; }
.channels-layout { display: grid; grid-template-columns: minmax(0, 1fr) minmax(380px, .9fr); align-items: start; gap: 18px; }
.channels-card { min-width: 0; padding: 21px; border: 1px solid #e5e6e9; border-radius: 14px; background: #fff; box-shadow: 0 4px 20px rgb(24 30 44 / 3%); }
.channels-card-heading { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding-bottom: 16px; border-bottom: 1px solid #eeeef0; }
.channels-card-heading h2 { font-size: 16px; letter-spacing: -.03em; }
.channels-card-heading > div > p:not(.channels-eyebrow) { margin-top: 4px; color: #91949c; font-size: 11px; }
.channels-count { display: grid; min-width: 30px; height: 30px; padding: 0 8px; place-items: center; border-radius: 9px; background: #f2f3f5; color: #666a73; font-size: 11px; font-weight: 750; }
.channels-state { padding: 28px 8px; color: #8b8f97; font-size: 13px; text-align: center; }
.channels-list { margin: 0; padding: 0; list-style: none; }
.channels-list li + li { border-top: 1px solid #f0f0f2; }
.channel-row { display: flex; align-items: center; width: 100%; gap: 12px; padding: 13px 4px; border-radius: 9px; text-align: left; }
.channel-row:hover, .channel-row--selected { background: #fff6f7; }
.channel-avatar, .channels-preview-avatar { display: grid; flex: 0 0 auto; place-items: center; overflow: hidden; border-radius: 50%; background: #f5e8eb; color: #bd3654; font-size: 18px; font-weight: 750; }
.channel-avatar { width: 43px; height: 43px; }
.channel-avatar img, .channels-preview-avatar img { width: 100%; height: 100%; object-fit: cover; }
.channel-row-copy { display: grid; min-width: 0; flex: 1; gap: 4px; }
.channel-row-copy strong { font-size: 13px; }
.channel-row-copy > span { overflow: hidden; color: #8a8e96; font-size: 11px; text-overflow: ellipsis; white-space: nowrap; }
.channel-row-action { color: #bc2948; font-size: 11px; font-weight: 720; }
.channels-text-button { color: #777b84; font-size: 11px; text-decoration: underline; text-underline-offset: 3px; }
.channels-editor form { padding-top: 4px; }
.channels-editor fieldset { min-width: 0; padding: 0; border: 0; }
.channels-field { display: grid; gap: 7px; margin-top: 15px; color: #40434b; font-size: 12px; font-weight: 680; }
.channels-field > span b { color: #ca3050; }
.channels-field input, .channels-field textarea { width: 100%; min-height: 42px; padding: 0 12px; border: 1px solid #dfe1e5; border-radius: 9px; background: #fff; color: #24262b; font: inherit; font-weight: 450; }
.channels-field textarea { padding-top: 10px; padding-bottom: 10px; resize: vertical; }
.channels-field input:focus, .channels-field textarea:focus { outline: 2px solid rgb(219 49 82 / 18%); border-color: #bc7180; }
.channels-field small { color: #9498a0; font-size: 10px; font-weight: 450; text-align: right; }
.channels-fields-row { display: grid; grid-template-columns: minmax(100px, .65fr) minmax(0, 1.35fr); gap: 12px; }
.channels-preview { overflow: hidden; margin-top: 18px; border: 1px solid #ececef; border-radius: 10px; background: #fff; }
.channels-preview-banner { display: grid; height: 100px; place-items: center; background-color: #f0f1f4; background-position: center; background-size: cover; color: #969aa3; font-size: 11px; }
.channels-preview-profile { display: flex; align-items: center; gap: 11px; padding: 12px; }
.channels-preview-avatar { width: 42px; height: 42px; border: 2px solid #fff; box-shadow: 0 0 0 1px #e5e6e9; }
.channels-preview-profile > div { display: grid; min-width: 0; gap: 3px; }
.channels-preview-profile strong { font-size: 12px; }
.channels-preview-profile > div > span { overflow: hidden; color: #8b8f97; font-size: 10px; text-overflow: ellipsis; white-space: nowrap; }
.channels-submit { width: 100%; margin-top: 18px; }
.channels-submit:disabled { background: #c9cbd0; cursor: not-allowed; }
@media (max-width: 850px) { .channels-layout { grid-template-columns: 1fr; } }
@media (max-width: 600px) { .channels-main { width: calc(100% - 28px); padding-top: 24px; } .channels-heading { align-items: start; } .channels-heading h1 { font-size: 25px; } .channels-heading > div > p:last-child { max-width: 400px; } .channels-card { padding: 16px; } .channels-fields-row { grid-template-columns: 1fr; gap: 0; } }
</style>
