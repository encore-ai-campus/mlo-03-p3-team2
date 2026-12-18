const asset = (folder, name) => `/enshora/assets/${folder}/${name}`

export const products = {
  tomatoes: {
    name: '제철 방울토마토',
    price: 7900,
    photo: asset('stock', 'tomatoes.jpg'),
    photoAlt: '줄기에 매달린 붉은 방울토마토',
    description: '가볍게 씻어 샐러드에 넣거나, 마늘과 함께 구워 곁들여 보세요.',
    specs: { 구성: '방울토마토 500g', 보관: '냉장 보관' },
  },
  herbs: {
    name: '향신 채소 모둠',
    price: 4800,
    photo: asset('stock', 'herbs.webp'),
    photoAlt: '도마 위에 놓인 허브와 향신 채소',
    description: '허브와 양파를 곁들이면 채소 구이나 고기 요리에 향을 더할 수 있어요.',
    specs: { 구성: '로즈메리, 민트, 양파', 보관: '냉장 보관' },
  },
  pastaKit: {
    name: '버섯 크림 파스타 밀키트',
    price: 12900,
    photo: asset('stock', 'pasta.jpg'),
    photoAlt: '접시에 담은 크림 파스타',
    description: '면을 삶는 동안 버섯을 볶고 크림소스를 더해 한 접시를 완성해요.',
    specs: { 구성: '페투치네, 버섯, 크림소스 · 2인분', 보관: '냉장 보관' },
  },
  mushrooms: {
    name: '갈색 양송이버섯',
    price: 5400,
    photo: asset('stock', 'mushrooms.jpg'),
    photoAlt: '도마 위에 놓인 갈색 양송이버섯',
    description: '크림 파스타에 더하거나 도톰하게 썰어 팬에 구워 보세요.',
    specs: { 구성: '갈색 양송이버섯 200g', 보관: '냉장 보관' },
  },
  skillet: {
    name: '손잡이 무쇠 팬',
    price: 32900,
    photo: asset('stock', 'kitchen.jpg'),
    photoAlt: '손잡이가 달린 검은 무쇠 팬',
    description: '채소와 고기를 한 팬에 볶거나 구울 때 쓰는 무쇠 팬이에요.',
    specs: { 규격: '지름 24cm', 관리: '세척 후 물기를 잘 말려 보관' },
  },
}

export const shows = [
  {
    id: 'market',
    kind: 'live',
    live: true,
    status: 'LIVE',
    category: '시장 한 바퀴',
    title: '제철 토마토 고르는 법',
    summary: '방울토마토를 고르고 보관하는 요령',
    description: '방울토마토를 살펴보고, 집에 있는 재료로 즐기는 방법을 소개해요.',
    photo: asset('stock', 'market.jpg'),
    photoAlt: '소쿠리에 담긴 붉은 방울토마토',
    viewers: 128,
    likes: 62,
    products: ['tomatoes', 'herbs'],
    fridge: {
      inventory: '마늘, 올리브유',
      note: '마늘과 올리브유가 있으니 방울토마토를 더해 마늘 토마토 구이를 만들 수 있어요.',
    },
    chat: [
      { name: '엔쇼라 진행', type: '진행', text: '안녕하세요! 오늘 시장에서 만난 방울토마토부터 보여드릴게요.' },
      { name: '한끼준비', type: '질문', text: '단단한 토마토는 어떻게 골라요?' },
      { name: '엔쇼라 진행', type: '진행', text: '손으로 살짝 만졌을 때 탄탄하고 껍질에 상처가 없는지 보세요.' },
      { name: '주말식탁', text: '마늘이랑 같이 구우면 저녁 반찬으로 좋겠어요.' },
      { name: '초록장바구니', type: '질문', text: '한 팩에 얼마나 들어 있나요?' },
    ],
  },
  {
    id: 'pasta',
    kind: 'replay',
    live: false,
    status: '다시보기',
    category: '오늘의 밀키트',
    title: '버섯 크림 파스타',
    summary: '버섯을 먼저 볶아 풍미를 살리는 한 접시',
    description: '버섯을 먼저 볶고 크림소스를 더해 간단한 저녁을 차려요.',
    photo: asset('stock', 'pasta.jpg'),
    photoAlt: '접시에 담은 크림 파스타',
    likes: 38,
    products: ['pastaKit', 'mushrooms'],
    fridge: {
      inventory: '우유, 후추',
      note: '소스가 되직하면 냉장고에 있는 우유로 농도를 맞추고, 후추를 갈아 마무리할 수 있어요.',
    },
    highlights: [
      { at: 0, label: '완성 접시 보기' },
      { at: 8, label: '버섯 손질하기' },
      { at: 16, label: '크림소스에 버무리기' },
    ],
    chat: [
      { at: 0, name: '엔쇼라 진행', type: '진행', text: '오늘의 한 접시는 버섯 크림 파스타예요.' },
      { at: 4, name: '면을좋아해', text: '저녁에 해 먹기 딱 좋은 메뉴네요.' },
      { at: 8, name: '한끼준비', type: '질문', text: '버섯은 어느 정도 두께로 썰까요?' },
      { at: 11, name: '엔쇼라 진행', type: '진행', text: '식감이 남도록 조금 도톰하게 썰어 주세요.' },
      { at: 16, name: '퇴근후부엌', type: '질문', text: '소스가 너무 꾸덕해지면요?' },
      { at: 20, name: '엔쇼라 진행', type: '진행', text: '면수나 우유를 조금씩 더해 농도를 맞춰 보세요.' },
    ],
  },
  {
    id: 'kitchen',
    kind: 'replay',
    live: false,
    status: '종료 · 다시보기',
    category: '우리 집 주방',
    title: '무쇠 팬으로 차리는 저녁',
    summary: '채소와 고기를 한 팬에 볶는 순서',
    description: '무쇠 팬 하나로 채소와 고기를 볶는 순서를 살펴봐요.',
    photo: asset('stock', 'kitchen-show.jpg'),
    photoAlt: '팬에 볶은 채소와 소고기',
    likes: 24,
    products: ['skillet', 'mushrooms'],
    fridge: {
      inventory: '양파, 파프리카',
      note: '양파와 파프리카를 같은 팬에 볶고 양송이버섯을 곁들이면 채소볶음 한 접시가 돼요.',
    },
    highlights: [
      { at: 0, label: '한 팬 저녁 소개' },
      { at: 8, label: '무쇠 팬 살펴보기' },
      { at: 16, label: '곁들일 재료 고르기' },
    ],
    chat: [
      { at: 0, name: '엔쇼라 진행', type: '진행', text: '채소와 고기를 한 팬에서 차례로 볶아 볼게요.' },
      { at: 4, name: '퇴근후부엌', text: '설거지가 줄어드는 메뉴라 좋아요.' },
      { at: 8, name: '살림노트', type: '질문', text: '팬 지름은 어느 정도인가요?' },
      { at: 11, name: '엔쇼라 진행', type: '진행', text: '이 시연에 소개한 팬은 24cm예요.' },
      { at: 16, name: '집밥한그릇', text: '버섯을 도톰하게 썰어서 같이 구워 봐야겠어요.' },
      { at: 20, name: '엔쇼라 진행', type: '진행', text: '버섯과 채소를 따로 볶으면 익는 정도를 맞추기 쉬워요.' },
    ],
  },
]

export function formatPrice(price) {
  return `${new Intl.NumberFormat('ko-KR').format(price)}원`
}

export function formatTime(seconds) {
  const time = Math.max(0, Math.floor(seconds))
  const minutes = String(Math.floor(time / 60)).padStart(2, '0')
  const remainder = String(time % 60).padStart(2, '0')
  return `${minutes}:${remainder}`
}
