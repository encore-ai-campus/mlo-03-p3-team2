const image = (name) => `/enshora/assets/stock/${name}`

export const broadcasts = [
  {
    id: 'market',
    kind: 'live',
    status: 'LIVE',
    category: '시장 한 바퀴',
    title: '제철 토마토 고르는 법',
    summary: '방울토마토를 고르고 보관하는 요령',
    image: image('market.jpg'),
    imageAlt: '소쿠리에 담긴 붉은 방울토마토',
    runtime: null,
  },
  {
    id: 'pasta',
    kind: 'replay',
    status: '다시보기',
    category: '오늘의 밀키트',
    title: '버섯 크림 파스타',
    summary: '버섯을 먼저 볶아 풍미를 살리는 한 접시',
    image: image('pasta.jpg'),
    imageAlt: '접시에 담은 크림 파스타',
    runtime: '00:24',
  },
  {
    id: 'kitchen',
    kind: 'replay',
    status: '종료 · 다시보기',
    category: '우리 집 주방',
    title: '무쇠 팬으로 차리는 저녁',
    summary: '채소와 고기를 한 팬에 볶는 순서',
    image: image('kitchen-show.jpg'),
    imageAlt: '팬에 볶은 채소와 소고기',
    runtime: '00:24',
  },
]
