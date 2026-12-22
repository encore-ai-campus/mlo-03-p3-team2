import { computed, reactive, ref } from 'vue'
import { formatDayTime, formatNumber } from '../../../shared/format'
import { useToast } from '../../../shared/hooks/useToast'
import { channelOf, findBroadcast } from '../data/broadcastCatalog'
import { clampQuantity, couponDiscount, salePrice } from '../data/cart'
import { createStoredLists } from '../data/storedLists'

const { showToast } = useToast()
const alarms = reactive(new Set())
const follows = reactive(new Set())
const coupons = reactive(new Set())
const cart = ref([]) // [{ key, itemId, idx, qty }]
const isCartOpen = ref(false)

const storedSet = (set) => ({
  get: () => [...set],
  set(values) {
    set.clear()
    values.forEach((value) => set.add(value))
  },
})
const { reload, update } = createStoredLists({
  'lo.alarms': storedSet(alarms),
  'lo.follows': storedSet(follows),
  'lo.coupons': storedSet(coupons),
  'lo.cart': { get: () => cart.value, set: (values) => { cart.value = values } },
})

reload()
// 다른 탭에서 바꾼 내용을 화면에 반영한다.
window.addEventListener('storage', reload)
window.addEventListener('pageshow', ({ persisted }) => { if (persisted) reload() })

const cartRows = computed(() => cart.value.flatMap((entry) => {
  const broadcast = findBroadcast(entry.itemId)
  const product = broadcast?.products[entry.idx]
  if (!product) return []
  const total = salePrice(product) * entry.qty
  return [{ ...entry, product, channel: channelOf(broadcast), total }]
}))

const cartSummary = computed(() => {
  const subtotal = cartRows.value.reduce((sum, row) => sum + row.total, 0)
  const discount = couponDiscount(subtotal, coupons)
  return {
    subtotal: formatNumber(subtotal),
    discount: formatNumber(discount.amount),
    couponName: discount.name,
    total: formatNumber(subtotal - discount.amount),
  }
})

function toggleAlarm({ id, startAt }) {
  if (update(() => alarms.delete(id) || !alarms.add(id))) {
    showToast('알림 신청을 취소했어요')
    return
  }
  showToast(`${formatDayTime(startAt)} 방송 시작 전에 알려드릴게요 ⏰`)
}

function toggleFollow(item) {
  const { name } = channelOf(item)
  if (update(() => follows.delete(item.channel) || !follows.add(item.channel))) {
    showToast(`${name} 팔로우를 취소했어요`)
    return
  }
  showToast(`${name} 채널을 팔로우했어요. 새 라이브를 알려드릴게요`)
}

function claimCoupon(id) {
  if (coupons.has(id)) {
    showToast('이미 받은 쿠폰이에요')
    return
  }
  update(() => coupons.add(id))
  showToast('쿠폰을 받았어요 🎟️ 결제할 때 자동으로 적용돼요')
}

function addToCart(itemId, idx) {
  const key = `${itemId}:${idx}`
  update(() => {
    const entry = cart.value.find((item) => item.key === key)
    if (entry) entry.qty = clampQuantity(entry.qty + 1)
    else cart.value.push({ key, itemId, idx, qty: 1 })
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
    alarms, follows, coupons, cartRows, cartSummary, isCartOpen,
    toggleAlarm, toggleFollow, claimCoupon, addToCart, changeQuantity, removeFromCart,
  }
}
