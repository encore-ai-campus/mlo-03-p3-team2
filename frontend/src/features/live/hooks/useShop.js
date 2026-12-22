import { computed, reactive, ref, watch } from 'vue'
import { formatDayTime, formatNumber } from '../../../shared/format'
import { useToast } from '../../../shared/hooks/useToast'
import { channelOf, findBroadcast } from '../data/broadcastCatalog'
import { clampQuantity, couponDiscount, salePrice } from '../data/cart'

function load(key) {
  try {
    const value = JSON.parse(localStorage.getItem(key))
    return Array.isArray(value) ? value : []
  } catch {
    return []
  }
}

function persist(key, getValue) {
  watch(getValue, (value) => {
    try {
      localStorage.setItem(key, JSON.stringify(value))
    } catch {
      // 저장할 수 없는 환경에서는 현재 화면에서만 유지한다.
    }
  }, { deep: true })
}

const { showToast } = useToast()
const alarms = reactive(new Set(load('lo.alarms')))
const follows = reactive(new Set(load('lo.follows')))
const coupons = reactive(new Set(load('lo.coupons')))
const cart = ref(load('lo.cart')) // [{ key, itemId, idx, qty }]
const isCartOpen = ref(false)

persist('lo.alarms', () => [...alarms])
persist('lo.follows', () => [...follows])
persist('lo.coupons', () => [...coupons])
persist('lo.cart', () => cart.value)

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
  if (alarms.delete(id)) {
    showToast('알림 신청을 취소했어요')
    return
  }
  alarms.add(id)
  showToast(`${formatDayTime(startAt)} 방송 시작 전에 알려드릴게요 ⏰`)
}

function toggleFollow(item) {
  const { name } = channelOf(item)
  if (follows.delete(item.channel)) {
    showToast(`${name} 팔로우를 취소했어요`)
    return
  }
  follows.add(item.channel)
  showToast(`${name} 채널을 팔로우했어요. 새 라이브를 알려드릴게요`)
}

function claimCoupon(id) {
  if (coupons.has(id)) {
    showToast('이미 받은 쿠폰이에요')
    return
  }
  coupons.add(id)
  showToast('쿠폰을 받았어요 🎟️ 결제할 때 자동으로 적용돼요')
}

function addToCart(itemId, idx) {
  const key = `${itemId}:${idx}`
  const entry = cart.value.find((item) => item.key === key)
  if (entry) entry.qty = clampQuantity(entry.qty + 1)
  else cart.value.push({ key, itemId, idx, qty: 1 })
  showToast('장바구니에 담았어요', {
    label: '보러가기',
    onClick: () => { isCartOpen.value = true },
  })
}

function changeQuantity(key, delta) {
  const entry = cart.value.find((item) => item.key === key)
  if (entry) entry.qty = clampQuantity(entry.qty + delta)
}

function removeFromCart(key) {
  cart.value = cart.value.filter((item) => item.key !== key)
}

export function useShop() {
  return {
    alarms, follows, coupons, cartRows, cartSummary, isCartOpen,
    toggleAlarm, toggleFollow, claimCoupon, addToCart, changeQuantity, removeFromCart,
  }
}
