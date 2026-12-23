const MAX_QUANTITY = 99

export const clampQuantity = (quantity) => Math.max(1, Math.min(MAX_QUANTITY, quantity))
