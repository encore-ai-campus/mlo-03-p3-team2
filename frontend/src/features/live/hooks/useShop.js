import { computed, ref } from 'vue'
import { formatNumber } from '../../../shared/format'
import { useToast } from '../../../shared/hooks/useToast'
import { channelOf, findBroadcast } from '../data/broadcastCatalog'
import { clampQuantity } from '../data/cart'
import { createStoredLists } from '../data/storedLists'

const { showToast } = useToast()
const cart = ref([]) // [{ key, itemId, idx, qty }]
const isCartOpen = ref(false)

const { reload, update } = createStoredLists({
  'lo.cart': { get: () => cart.value, set: (values) => { cart.value = values } },
})

reload()
// 다른 탭에서 바꾼 내용을 화면에 반영한다.
window.addEventListener('storage', reload)
window.addEventListener('pageshow', ({ persisted }) => { if (persisted) reload() })

const cartRows = computed(() => cart.value.flatMap((entry) => {
  if (entry.product) {
    const total = entry.product.price * entry.qty
    return [{ ...entry, channel: { name: entry.channelName || 'Enshora 상품' }, total }]
  }
  const broadcast = findBroadcast(entry.itemId)
  const product = broadcast?.products[entry.idx]
  if (!product) return []
  const total = product.price * entry.qty
  return [{ ...entry, product, channel: channelOf(broadcast), total }]
}))

const cartTotal = computed(() => (
  formatNumber(cartRows.value.reduce((sum, row) => sum + row.total, 0))
))

function addToCart(itemId, idx, quantity = 1) {
  const key = `${itemId}:${idx}`
  update(() => {
    const entry = cart.value.find((item) => item.key === key)
    if (entry) entry.qty = clampQuantity(entry.qty + quantity)
    else cart.value.push({ key, itemId, idx, qty: clampQuantity(quantity) })
  })
  showToast('장바구니에 담았어요', {
    label: '보러가기',
    onClick: () => { isCartOpen.value = true },
  })
}

function addProductToCart(product, channelName = '', quantity = 1) {
  const key = `product:${product.id}`
  update(() => {
    const entry = cart.value.find((row) => row.key === key)
    if (entry) entry.qty = clampQuantity(entry.qty + quantity)
    else cart.value.push({ key, product, channelName, qty: clampQuantity(quantity) })
  })
  showToast('장바구니에 담았어요', {
    label: '보러가기',
    onClick: () => { isCartOpen.value = true },
  })
}

function changeQuantity(key, delta) {
  update(() => {
    const entry = cart.value.find((item) => item.key === key)
    if (entry) entry.qty = clampQuantity(entry.qty + delta)
  })
}

function removeFromCart(key) {
  update(() => { cart.value = cart.value.filter((item) => item.key !== key) })
}

export function useShop() {
  return {
    cartRows, cartTotal, isCartOpen,
    addToCart, addProductToCart,
    changeQuantity, removeFromCart,
  }
}
