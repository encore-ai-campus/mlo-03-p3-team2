import { computed, ref, watch } from 'vue'
import { readSession } from '../../auth/data/session'
import { useSession } from '../../auth/hooks/useSession'
import { addCartItem, deleteCartItem, fetchCart, updateCartItem } from '../api/cart'
import { createOrder } from '../api/orders'
import { useToast } from '../../../shared/hooks/useToast'
import { clampQuantity } from '../data/cart'

const { showToast } = useToast()
const isCartOpen = ref(false)
const memberCart = ref(null)
const isCartLoading = ref(false)
const cartError = ref('')
const isCartMutating = ref(false)
const orderReceipt = ref(null)
const orderError = ref('')
const { user, logout } = useSession()
let cartRequest = 0
let cartMutation = 0

watch(() => user.value?.login_id, () => {
  cartRequest += 1
  cartMutation += 1
  memberCart.value = null
  isCartLoading.value = false
  isCartMutating.value = false
  cartError.value = ''
  orderReceipt.value = null
  orderError.value = ''
  isCartOpen.value = false
}, { flush: 'sync' })

const memberRows = computed(() => (memberCart.value?.items ?? []).map((item) => ({
  key: item.product_id,
  product: item,
  channel: { name: item.channel_name },
  qty: item.quantity,
  total: item.line_total,
})))

function isCurrentSession(token) {
  return readSession()?.access_token === token
}

async function openMemberCart() {
  if (!readSession()) return
  isCartOpen.value = true
  await refreshMemberCart()
}

async function refreshMemberCart() {
  const token = readSession()?.access_token
  if (!token) return
  if (isCartMutating.value) return
  isCartLoading.value = true
  cartError.value = ''
  const request = ++cartRequest
  try {
    const result = await fetchCart(token)
    if (request !== cartRequest || !isCurrentSession(token)) return
    if (result.status === 401) {
      logout()
      showToast('다시 로그인한 뒤 장바구니를 열어 주세요.')
      return
    }
    if (!result.ok || !Array.isArray(result.data?.items)) throw new Error()
    memberCart.value = result.data
  } catch {
    if (request === cartRequest && isCurrentSession(token)) {
      cartError.value = '장바구니를 불러오지 못했어요.'
    }
  } finally {
    if (request === cartRequest) isCartLoading.value = false
  }
}

async function submitCartChange(send, failureMessage) {
  const token = readSession()?.access_token
  if (!token) return 'login'
  if (isCartMutating.value) return

  // 변경이 시작되면 그보다 먼저 시작한 조회 응답은 버린다.
  cartRequest += 1
  isCartLoading.value = false
  isCartMutating.value = true
  cartError.value = ''
  const mutation = ++cartMutation
  try {
    const result = await send(token)
    if (mutation !== cartMutation || !isCurrentSession(token)) return
    if (result.status === 401) {
      logout()
      return 'login'
    }
    if (!result.ok || !Array.isArray(result.data?.items)) throw new Error()
    memberCart.value = result.data
    return 'saved'
  } catch {
    if (mutation === cartMutation && isCurrentSession(token)) {
      cartError.value = failureMessage
      return 'failed'
    }
  } finally {
    if (mutation === cartMutation) isCartMutating.value = false
  }
}

async function addProductToCart(productId, quantity, broadcastId) {
  const message = '담기 결과를 확인하지 못했어요. 장바구니를 확인해 주세요.'
  const result = await submitCartChange((token) => addCartItem(token, productId, quantity, broadcastId), message)
  if (result === 'saved') {
    showToast('장바구니에 담았어요', { label: '보러가기', onClick: openMemberCart })
  }
  if (result === 'failed') {
    showToast(message, { label: '장바구니 확인', onClick: openMemberCart })
  }
  return result
}

async function checkoutMemberCart() {
  if (!memberRows.value.length
    || isCartLoading.value || isCartMutating.value || cartError.value) return

  const token = readSession()?.access_token
  if (!token) {
    logout()
    return 'login'
  }

  cartRequest += 1
  const mutation = ++cartMutation
  isCartMutating.value = true
  orderReceipt.value = null
  orderError.value = ''
  try {
    const { status, data } = await createOrder(token)
    if (mutation !== cartMutation) return
    const currentToken = readSession()?.access_token
    if (currentToken && currentToken !== token) return
    if (status === 401 || !currentToken) {
      logout()
      return 'login'
    }
    if (status === 409 && data?.error?.code === 'INSUFFICIENT_STOCK') {
      orderError.value = '재고가 부족해요. 장바구니에서 수량을 조정해 주세요.'
      return
    }
    if (status === 400 && data?.error?.code === 'EMPTY_CART') {
      orderError.value = '장바구니가 비어 있어요. 최신 장바구니를 불러올게요.'
    } else if (status === 201 && data?.order_number && Number.isFinite(data.total_amount)) {
      orderReceipt.value = data
    } else {
      throw new Error('주문 접수 응답을 확인할 수 없습니다.')
    }
    memberCart.value = null
  } catch {
    if (mutation !== cartMutation) return
    const currentToken = readSession()?.access_token
    if (!currentToken) {
      logout()
      return 'login'
    }
    if (currentToken !== token) return
    orderError.value = '주문 결과를 확인하지 못했어요. 다시 주문하기 전에 주문 내역을 확인해 주세요.'
    cartError.value = '최신 장바구니를 다시 조회해 주세요.'
    return
  } finally {
    if (mutation === cartMutation) isCartMutating.value = false
  }
  await refreshMemberCart()
}

async function editMemberCart(send, failureMessage) {
  if (isCartLoading.value || cartError.value) return
  const result = await submitCartChange(send, failureMessage)
  if (result === 'login') {
    logout()
    isCartOpen.value = false
    showToast('다시 로그인한 뒤 장바구니를 열어 주세요.')
  }
}

function changeMemberQuantity(productId, delta) {
  const item = memberRows.value.find((row) => row.key === productId)
  if (!item) return
  const quantity = clampQuantity(item.qty + delta)
  if (quantity === item.qty) return
  return editMemberCart(
    (token) => updateCartItem(token, productId, quantity),
    '수량 변경 결과를 확인하지 못했어요.',
  )
}

function removeMemberItem(productId) {
  return editMemberCart(
    (token) => deleteCartItem(token, productId),
    '상품 삭제 결과를 확인하지 못했어요.',
  )
}

export function useShop() {
  return {
    isCartOpen,
    addProductToCart, openMemberCart,
    memberCart, memberRows, isCartLoading, isCartMutating, cartError,
    checkoutMemberCart, orderReceipt, orderError,
    changeMemberQuantity, removeMemberItem,
  }
}
