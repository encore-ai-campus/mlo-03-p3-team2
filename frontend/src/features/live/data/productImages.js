import kitchenShow from '../assets/product-demo/kitchen-show.jpg'
import marketProduce from '../assets/product-demo/market-produce.jpg'
import mealKit from '../assets/product-demo/meal-kit.jpg'

const DEMO_IMAGES = new Map([
  ['tomatoes', marketProduce],
  ['herbs', marketProduce],
  ['pastaKit', mealKit],
  ['mushrooms', mealKit],
  ['skillet', kitchenShow],
])

export const productDemoImage = (productKey) => DEMO_IMAGES.get(productKey) ?? marketProduce
