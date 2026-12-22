/**
 * Enshora 화면에 사용하는 방송 목업 데이터
 * ------------------------------------------------------------
 * 실제 서비스에서는 이 파일을 API 응답으로 교체하면 됩니다.
 *
 * 이미지: cover(방송 썸네일)와 상품의 마지막 인자(img)는 Pexels 사진 ID입니다.
 *   숫자 대신 'images/my.jpg' 같은 경로나 'https://...' URL을 넣으면 그 이미지를 사용합니다.
 *   이미지를 불러오지 못하면 테마 색상 + 이모지 화면으로 자동 대체됩니다.
 * 영상: 방송 객체에 video: 'https://.../clip.mp4'를 넣으면 카드 미리보기와
 *   플레이어에서 실제 <video>가 재생됩니다 (cover가 포스터로 쓰입니다).
 *   다시보기는 용량이 커서 카드에는 표지만 보이고 플레이어에서만 영상을 불러옵니다.
 */
const demoData = (() => {
  const P = (name, price, discount, emoji, stock, img) => ({ name, price, discount, emoji, stock, img });

  const CATEGORIES = [
    { id: 'all', name: '전체', icon: '✨' },
    { id: 'beauty', name: '뷰티', icon: '💄' },
    { id: 'food', name: '푸드', icon: '🍽️' },
    { id: 'fashion', name: '패션', icon: '👗' },
    { id: 'life', name: '라이프', icon: '🏠' },
    { id: 'travel', name: '여행·체험', icon: '✈️' },
    { id: 'kids', name: '키즈', icon: '🧸' },
    { id: 'tech', name: '테크', icon: '🎧' },
    { id: 'hobby', name: '취미·레저', icon: '⛺' },
    { id: 'culture', name: '문화생활', icon: '🎭' },
  ];

  const CHANNELS = {
    glowlab:     { name: '글로우랩',     avatar: '🌸', color: '#ff7aa2', followers: 182000 },
    hallanong:   { name: '한라농원',     avatar: '🍊', color: '#ff9f43', followers: 64000 },
    seoulcloset: { name: '서울클로젯',   avatar: '🧥', color: '#5b6cff', followers: 241000 },
    techmaru:    { name: '테크마루',     avatar: '🎧', color: '#4a6cf7', followers: 97000 },
    ohkitchen:   { name: '오늘의주방',   avatar: '🍳', color: '#34c07a', followers: 53000 },
    hanwoo:      { name: '명품한우마을', avatar: '🥩', color: '#e8283f', followers: 118000 },
    kidsforest:  { name: '꼬마숲',       avatar: '🧸', color: '#a18cd1', followers: 41000 },
    tripbox:     { name: '트립박스',     avatar: '✈️', color: '#4facfe', followers: 76000 },
    campwood:    { name: '캠프우드',     avatar: '⛺', color: '#56ab2f', followers: 38000 },
    bookntea:    { name: '북앤티',       avatar: '📚', color: '#8e7cc3', followers: 29000 },
    puremoon:    { name: '퓨어문',       avatar: '🌙', color: '#f78ca0', followers: 133000 },
    homecafe:    { name: '홈카페랩',     avatar: '☕', color: '#b07d48', followers: 47000 },
    petpal:      { name: '펫팔',         avatar: '🐶', color: '#f08bb4', followers: 58000 },
    fitmood:     { name: '핏앤무드',     avatar: '👟', color: '#fd8c5f', followers: 88000 },
  };

  /* 지금 라이브 중 (featured: true → 홈 상단 히어로에 노출) */
  const LIVES = [
    { id: 'l1', cover: 9774613, category: 'beauty', channel: 'glowlab', featured: true,
      title: '겨울 보습 끝판왕 💧 수분크림 1+1 단독 라이브', emoji: '🧴', theme: ['#ffc3d4', '#ff6f9c'],
      viewers: 12840, likes: 48210, startedMin: 23, tags: ['단독특가', '1+1'],
      notice: '라이브 중 구매 고객 전원 미니 앰플 증정 🎁 (선착순 500명)',
      products: [P('딥모이스처 수분크림 50ml 1+1', 38000, 45, '🧴', 132, 36207011), P('시카 진정 토너 300ml', 24000, 30, '💧', 210, 8054400), P('수분 앰플 3종 기획세트', 52000, 52, '✨', 48, 4119559)] },
    { id: 'l2', cover: 2294477, category: 'food', channel: 'hallanong', featured: true,
      title: '새콤달콤 제주 노지감귤 산지직송! 5kg 한정수량', emoji: '🍊', theme: ['#ffe08a', '#ff9a3c'],
      viewers: 8420, likes: 21530, startedMin: 41, tags: ['산지직송', '무료배송'],
      notice: '오늘 주문 건은 내일 아침 농장에서 바로 수확해 발송해요 🍊',
      products: [P('제주 노지감귤 5kg 로얄과', 29900, 35, '🍊', 87, 18255284), P('한라봉 3kg 선물용', 39900, 28, '🍊', 64, 7703351), P('감귤 말랭이 10봉', 15900, 20, '🍬', 300, 7703345)] },
    { id: 'l3', cover: 36018377, category: 'fashion', channel: 'seoulcloset', featured: true,
      title: '롱패딩 시즌오프 최대 70%! 컬러 9종 전부 입어볼게요', emoji: '🧥', theme: ['#b8c6ff', '#5b6cff'],
      viewers: 21530, likes: 90320, startedMin: 12, tags: ['최대70%', '시즌오프'],
      notice: '사이즈 문의는 키·몸무게를 남겨주시면 바로 추천드려요!',
      products: [P('구스다운 오버핏 롱패딩', 289000, 70, '🧥', 156, 35027803), P('캐시미어 블렌드 머플러', 59000, 40, '🧣', 220, 19346997), P('울 니트 비니', 19000, 30, '🧢', 410, 1734798)] },
    { id: 'l4', cover: 15399396, category: 'tech', channel: 'techmaru', featured: true,
      title: '노이즈캔슬링 무선이어폰 언박싱 & 라방 단독가 공개', emoji: '🎧', theme: ['#9ee7ff', '#4a6cf7'],
      viewers: 6730, likes: 15400, startedMin: 55, tags: ['단독가', '사은품'],
      notice: '구매 고객 전원 실리콘 케이스 증정! 색상은 랜덤 발송돼요.',
      products: [P('ANC 무선이어폰 Pro 2세대', 159000, 38, '🎧', 95, 16240420), P('15W 고속 무선충전 패드', 39000, 25, '🔋', 180, 10104285), P('이어폰 실리콘 케이스', 12900, 20, '📦', 500, 32940456)] },
    { id: 'l5', cover: 6213723, category: 'life', channel: 'ohkitchen',
      title: '주방이 달라지는 통3중 스텐 냄비 3종 세트 쿡방 라이브', emoji: '🍳', theme: ['#c9f5d2', '#34c07a'],
      viewers: 4310, likes: 9870, startedMin: 34, tags: ['쿡방', '세트할인'],
      notice: '방송 중 직접 요리해 보여드려요. 궁금한 점 편하게 물어보세요!',
      products: [P('통3중 스텐 냄비 3종 세트', 149000, 48, '🍲', 72, 13533551), P('논스틱 프라이팬 28cm', 45000, 35, '🍳', 140, 29462835), P('실리콘 조리도구 5종', 29000, 30, '🥄', 260, 3722564)] },
    { id: 'l6', cover: 8934875, category: 'food', channel: 'hanwoo', featured: true,
      title: '연말 선물 준비 끝! 1++ 한우 등심 선물세트 최대 40%', emoji: '🥩', theme: ['#ffb6a3', '#e8283f'],
      viewers: 15320, likes: 40210, startedMin: 18, tags: ['연말선물', '최대40%'],
      notice: '선물 포장 무료! 배송 메시지에 받는 분 정보를 남겨주세요 🎁',
      products: [P('1++ 한우 등심 선물세트 1.2kg', 198000, 40, '🥩', 40, 31313528), P('한우 불고기 300g x 4팩', 59000, 32, '🍖', 120, 5774159), P('한우 사골곰탕 10팩', 39000, 25, '🍲', 200, 15876419)] },
    { id: 'l7', cover: 7269700, category: 'kids', channel: 'kidsforest',
      title: '크리스마스 선물 고민 끝 🎄 원목 장난감 특집', emoji: '🧸', theme: ['#ffd1f1', '#a18cd1'],
      viewers: 3980, likes: 7720, startedMin: 27, tags: ['크리스마스', '선물포장'],
      notice: '12/23(수) 오후 3시까지 주문하면 크리스마스 전에 도착해요!',
      products: [P('원목 공룡 피규어 6종', 49000, 35, '🦕', 30, 3661261), P('원목 숫자 블록 세트', 39000, 30, '🔢', 55, 311268), P('원목 헬리콥터 장난감', 29000, 25, '🚁', 90, 3662712)] },
    { id: 'l8', cover: 16792627, category: 'travel', channel: 'tripbox', featured: true,
      title: '겨울 온천 료칸 2박 패키지 ♨️ 라이브 단독 오픈', emoji: '♨️', theme: ['#bcd9ff', '#6a8dff'],
      viewers: 9260, likes: 28800, startedMin: 46, tags: ['단독오픈', '조식포함'],
      notice: '출발일 변경은 30일 전까지 무료예요. 객실 수량이 한정되어 있어요.',
      products: [P('료칸 2박 3일 항공+숙박', 899000, 22, '♨️', 25, 34985823), P('온천 리조트 1박 + 가이세키', 459000, 18, '🏯', 40, 32027904), P('교토 전통거리 반나절 투어', 59000, 15, '🏮', 100, 18000839)] },
    { id: 'l9', cover: 20471945, category: 'hobby', channel: 'campwood',
      title: '동계 캠핑 필수템! 쉘터 텐트 & 구스 침낭 특가', emoji: '⛺', theme: ['#dcf7a8', '#56ab2f'],
      viewers: 2870, likes: 5230, startedMin: 62, tags: ['동계캠핑', '무료배송'],
      notice: '텐트 구매 시 동계용 팩·스트링 세트를 함께 보내드려요.',
      products: [P('동계 쉘터 텐트 4인용', 389000, 26, '⛺', 22, 11179819), P('구스다운 동계 침낭', 219000, 35, '🛌', 38, 10772129), P('LED 감성 랜턴', 39000, 30, '🏮', 150, 18415303)] },
    { id: 'l10', cover: 8994700, category: 'culture', channel: 'bookntea',
      title: '연말 뮤지컬 티켓 단독 할인 + 배우 미니 토크', emoji: '🎭', theme: ['#e7d2ff', '#8ec5fc'],
      viewers: 1920, likes: 4410, startedMin: 15, tags: ['단독할인', '좌석한정'],
      notice: '좌석은 결제 순서대로 자동 배정돼요. 1인 4매까지 구매할 수 있어요.',
      products: [P('뮤지컬 R석 1매', 140000, 30, '🎫', 60, 19658083), P('뮤지컬 S석 1매', 110000, 30, '🎟️', 90, 12616962), P('공연 굿즈 패키지', 35000, 20, '🎁', 200, 3873488)] },
    { id: 'l11', cover: 6648498, category: 'beauty', channel: 'puremoon',
      title: '립 메이크업 클래스 💋 신상 틴트 12컬러 전부 발색', emoji: '💋', theme: ['#ffb3b8', '#f78ca0'],
      viewers: 7650, likes: 19320, startedMin: 38, tags: ['신상', '2+1'],
      notice: '틴트 3개 담으면 1개 가격이 자동으로 할인돼요 (2+1)',
      products: [P('워터 글로우 틴트 12컬러', 18000, 33, '💋', 520, 28736962), P('립 플럼핑 오일', 22000, 25, '🫦', 230, 28736967), P('립 & 치크 팔레트', 32000, 40, '🎨', 80, 4889720)] },
    { id: 'l12', cover: 15801079, category: 'food', channel: 'homecafe',
      title: '홈카페 원두 구독 첫 달 반값! 라떼아트 시연까지', emoji: '☕', theme: ['#f3d9b1', '#b07d48'],
      viewers: 5140, likes: 11200, startedMin: 29, tags: ['첫달반값', '구독'],
      notice: '구독은 언제든 해지할 수 있어요. 첫 배송에 드립백 5종을 함께 드려요.',
      products: [P('스페셜티 원두 구독 (월 2회)', 39000, 50, '☕', 999, 29317659), P('핸드드립 입문 세트', 49000, 30, '🫖', 70, 7658105), P('우유 스팀 피처 600ml', 19000, 20, '🥛', 160, 31851151)] },
    { id: 'l13', cover: 25650399, category: 'life', channel: 'petpal',
      title: '강아지 겨울 패딩 & 극세사 방석 신상 라이브', emoji: '🐶', theme: ['#ffd6ea', '#f08bb4'],
      viewers: 3320, likes: 8810, startedMin: 50, tags: ['신상', '사이즈교환무료'],
      notice: '사이즈 교환은 무료예요! 등길이·가슴둘레를 알려주시면 추천드려요.',
      products: [P('반려견 경량 패딩', 39000, 35, '🐕', 140, 30375593), P('극세사 도넛 방석 L', 45000, 40, '🛏️', 60, 7615529), P('반려견 레인코트 옐로우', 25000, 30, '🐾', 110, 5993841)] },
    { id: 'l14', cover: 8454904, category: 'fashion', channel: 'fitmood',
      title: '쿠셔닝 끝판왕 러닝화 첫 공개 & 사이즈 꿀팁', emoji: '👟', theme: ['#ffe0a3', '#fd8c5f'],
      viewers: 6040, likes: 13900, startedMin: 8, tags: ['첫공개', '런칭특가'],
      notice: '정사이즈 추천! 발볼이 넓다면 반 치수 크게 선택해 주세요.',
      products: [P('클라우드 쿠션 러닝화', 139000, 30, '👟', 210, 1456733), P('러닝 기능성 양말 3족', 19000, 25, '🧦', 400, 18368126), P('경량 러닝 바람막이', 89000, 35, '🧥', 95, 7026516)] },
  ];

  /* 라이브 예고 (방송 시간은 app.js에서 현재 시각 기준으로 자동 배정) */
  const SCHEDULE = [
    { id: 'u1', cover: 7290189, category: 'beauty', channel: 'puremoon', title: '연말 파티 메이크업 💄 글리터 섀도우 신상 첫 공개', emoji: '💄', theme: ['#ffc2d6', '#d65db1'],
      benefits: ['신상 첫공개', '최대 50%', '사은품'], notice: '방송 중 구매 고객에게 미니 파우치를 드려요.',
      products: [P('글리터 섀도우 팔레트', 36000, 45, '✨', 300, 15657763), P('롱래스팅 마스카라', 21000, 30, '👁️', 240, 4938457)] },
    { id: 'u2', cover: 5468024, category: 'food', channel: 'homecafe', title: '크리스마스 홈파티 디저트 박스 🎄 라이브 단독 구성', emoji: '🍰', theme: ['#ffe1c6', '#e07a5f'],
      benefits: ['단독구성', '무료배송'], notice: '12/24 도착 보장 상품은 오늘 방송에서만 열려요.',
      products: [P('홈파티 컵케이크 박스 6구', 42000, 25, '🧁', 150, 35227476), P('수제 쿠키 선물세트', 24000, 20, '🍪', 200, 5485121)] },
    { id: 'u3', cover: 35684458, category: 'fashion', channel: 'fitmood', title: '겨울 러닝 기어 총정리 & 방한 레깅스 특가', emoji: '🏃', theme: ['#ffd59e', '#f76b1c'],
      benefits: ['최대 40%', '1+1'], notice: '기모 레깅스는 방송 중에만 1+1로 판매해요.',
      products: [P('기모 방한 러닝 레깅스', 59000, 40, '🩳', 180, 6455591), P('러닝 넥워머', 15000, 20, '🧣', 300, 6720619)] },
    { id: 'u4', cover: 16814787, category: 'tech', channel: 'techmaru', title: '스마트폰 겸용 마그네틱 보조배터리 대란 🔋', emoji: '🔋', theme: ['#b5f0ff', '#3a7bd5'],
      benefits: ['역대최저가', '사은품'], notice: '선착순 300명에게 C타입 케이블을 함께 드려요.',
      products: [P('마그네틱 보조배터리 10000mAh', 49000, 45, '🔋', 300, 3921704), P('C to C 고속 케이블 2m', 12000, 30, '🔌', 500, 37475662)] },
    { id: 'u5', cover: 5237903, category: 'life', channel: 'ohkitchen', title: '에어프라이어로 끝내는 연말 홈쿡 레시피 & 특가', emoji: '🍗', theme: ['#fff1a8', '#f5a623'],
      benefits: ['쿡방', '레시피북 증정'], notice: '방송에서 소개한 레시피는 공지 탭에 올려드려요.',
      products: [P('대용량 에어프라이어 7L', 129000, 42, '🍗', 90, 35285814), P('에어프라이어 스텐 바스켓', 19900, 20, '🍟', 800, 8880745)] },
    { id: 'u6', cover: 16663092, category: 'travel', channel: 'tripbox', title: '봄 제주 렌터카 + 호텔 얼리버드 단독 오픈 🌴', emoji: '🌴', theme: ['#c2f5e9', '#2ec4b6'],
      benefits: ['얼리버드', '무료취소'], notice: '이용일 7일 전까지 무료로 취소할 수 있어요.',
      products: [P('제주 오션뷰 리조트 2박 + 렌터카', 329000, 30, '🏨', 60, 28280064), P('제주 요트 투어 2인', 89000, 25, '⛵', 40, 144024)] },
    { id: 'u7', cover: 8111365, category: 'kids', channel: 'kidsforest', title: '겨울방학 보드게임 BEST 10 🎲 온 가족 플레이', emoji: '🎲', theme: ['#e2d4ff', '#7f5af0'],
      benefits: ['최대 35%', '선물포장'], notice: '연령별 추천 리스트를 공지 탭에서 확인하세요.',
      products: [P('가족 전략 보드게임', 38000, 30, '🎲', 120, 8111357), P('유아 카드 게임 3종', 22000, 35, '🃏', 200, 4691585)] },
    { id: 'u8', cover: 24403633, category: 'food', channel: 'hallanong', title: '설 선물 미리 준비! 제주 레드향 사전예약 특가', emoji: '🍊', theme: ['#ffd3a5', '#fd6585'],
      benefits: ['사전예약', '선물포장 무료'], notice: '사전예약 상품은 1월 2주차부터 순차 발송돼요.',
      products: [P('제주 레드향 3kg 선물세트', 49900, 30, '🍊', 200, 6069708), P('천혜향 3kg', 45900, 25, '🍊', 150, 7703351)] },
    { id: 'u9', cover: 34078477, category: 'hobby', channel: 'campwood', title: '동계 백패킹 입문 세트 🎒 이것만 있으면 출발', emoji: '🎒', theme: ['#d1f2c4', '#2f9e44'],
      benefits: ['세트할인', '무료배송'], notice: '세트로 구매하면 개별 구매보다 20% 더 저렴해요.',
      products: [P('경량 백패킹 텐트 1인', 259000, 28, '⛺', 50, 16186703), P('백패킹 입문 패키지', 119000, 25, '🎒', 70, 7010133)] },
    { id: 'u10', cover: 29509324, category: 'culture', channel: 'bookntea', title: '2027 다이어리 & 작가 북토크 단독 라이브 📔', emoji: '📔', theme: ['#f6e7c1', '#c9a227'],
      benefits: ['사인본', '단독'], notice: '사인본은 선착순 200부 한정이에요.',
      products: [P('2027 데일리 다이어리', 24000, 20, '📔', 300, 7054719), P('작가 사인 에세이', 16800, 10, '📚', 200, 23833967)] },
    { id: 'u11', cover: 9774868, category: 'beauty', channel: 'glowlab', title: '뷰티 에디터와 함께하는 겨울 각질 케어 루틴 🧖', emoji: '🧖', theme: ['#d9f3ff', '#6fb1fc'],
      benefits: ['1+1', '샘플 증정'], notice: '피부 타입별 루틴을 방송에서 알려드려요.',
      products: [P('저자극 필링 젤 120ml 1+1', 28000, 45, '🧖', 260, 8131568), P('세라마이드 바디로션', 19000, 30, '🧴', 330, 10897817)] },
    { id: 'u12', cover: 19099692, category: 'fashion', channel: 'seoulcloset', title: '울코트 끝장 비교! 코트 6종 직접 착용 🧥', emoji: '🧥', theme: ['#e3e3e3', '#8d99ae'],
      benefits: ['최대 60%', '무료반품'], notice: '방송 중 구매 시 반품 배송비가 무료예요.',
      products: [P('핸드메이드 울 롱코트', 259000, 60, '🧥', 80, 31529647), P('울 블렌드 하프코트', 189000, 55, '🧥', 110, 36180266)] },
    { id: 'u13', cover: 10416753, category: 'life', channel: 'petpal', title: '반려견 겨울 산책템 총출동 🐕 패딩부터 발 보호까지', emoji: '🐕', theme: ['#fde2f3', '#e56b9f'],
      benefits: ['최대 40%', '사이즈교환 무료'], notice: '사이즈 교환은 무료로 도와드려요.',
      products: [P('반려견 방수 패딩', 42000, 40, '🐕', 150, 3732377), P('반려견 겨울 후디', 25000, 25, '🐾', 300, 30617539)] },
    { id: 'u14', cover: 18936008, category: 'food', channel: 'hanwoo', title: '신년 한우 갈비 선물세트 사전예약 특가 🥩', emoji: '🍖', theme: ['#ffc1b6', '#c0392b'],
      benefits: ['사전예약', '최대 35%'], notice: '선물 받는 분께 문자로 배송 일정을 안내해 드려요.',
      products: [P('한우 찜갈비 선물세트 2kg', 169000, 35, '🍖', 70, 20036081), P('한우 LA갈비 1.5kg', 129000, 30, '🥩', 90, 8980224)] },
  ];

  /* 숏클립 */
  const CLIPS = [
    { id: 'c1', cover: 9774854, category: 'beauty', channel: 'glowlab', title: '수분크림 바르고 6시간 뒤 피부 실화?', emoji: '💧', theme: ['#ffd6e0', '#ff8fab'], views: 182000, sec: 38, likes: 9200, products: [P('딥모이스처 수분크림 50ml 1+1', 38000, 45, '🧴', 132, 36207011)] },
    { id: 'c2', cover: 16142330, category: 'food', channel: 'hallanong', title: '감귤 껍질 한 번에 까는 꿀팁 🍊', emoji: '🍊', theme: ['#ffeaa7', '#fdcb6e'], views: 94000, sec: 24, likes: 5100, products: [P('제주 노지감귤 5kg 로얄과', 29900, 35, '🍊', 87, 18255284)] },
    { id: 'c3', cover: 14991031, category: 'fashion', channel: 'seoulcloset', title: '롱패딩 핏 비교 S vs M vs L', emoji: '🧥', theme: ['#c7d2fe', '#6366f1'], views: 311000, sec: 45, likes: 18800, products: [P('구스다운 오버핏 롱패딩', 289000, 70, '🧥', 156, 35027803)] },
    { id: 'c4', cover: 8374253, category: 'tech', channel: 'techmaru', title: '노캔 켜는 순간 지하철이 조용해짐 🎧', emoji: '🎧', theme: ['#a5f3fc', '#0891b2'], views: 128000, sec: 31, likes: 7300, products: [P('ANC 무선이어폰 Pro 2세대', 159000, 38, '🎧', 95, 16240420)] },
    { id: 'c5', cover: 13533551, category: 'life', channel: 'ohkitchen', title: '스텐 냄비 길들이기 30초 정리', emoji: '🍲', theme: ['#bbf7d0', '#16a34a'], views: 67000, sec: 30, likes: 3900, products: [P('통3중 스텐 냄비 3종 세트', 149000, 48, '🍲', 72, 13533551)] },
    { id: 'c6', cover: 7269694, category: 'kids', channel: 'kidsforest', title: '아이가 1시간 동안 집중한 장난감', emoji: '🧩', theme: ['#fbcfe8', '#a855f7'], views: 52000, sec: 42, likes: 2800, products: [P('원목 숫자 블록 세트', 39000, 30, '🔢', 55, 311268)] },
    { id: 'c7', cover: 8073161, category: 'travel', channel: 'tripbox', title: '료칸 객실 투어 ♨️ 노천탕 딸린 방', emoji: '♨️', theme: ['#bfdbfe', '#3b82f6'], views: 205000, sec: 55, likes: 12400, products: [P('료칸 2박 3일 항공+숙박', 899000, 22, '♨️', 25, 34985823)] },
    { id: 'c8', cover: 11327495, category: 'hobby', channel: 'campwood', title: '영하 10도 동계 캠핑 브이로그 ⛺', emoji: '⛺', theme: ['#d9f99d', '#65a30d'], views: 88000, sec: 48, likes: 4700, products: [P('동계 쉘터 텐트 4인용', 389000, 26, '⛺', 22, 11179819)] },
    { id: 'c9', cover: 4913342, category: 'food', channel: 'homecafe', title: '집에서 만드는 하트 라떼아트 ☕', emoji: '☕', theme: ['#fde68a', '#b45309'], views: 143000, sec: 27, likes: 8800, products: [P('우유 스팀 피처 600ml', 19000, 20, '🥛', 160, 31851151)] },
    { id: 'c10', cover: 12659352, category: 'fashion', channel: 'fitmood', title: '러닝화 쿠셔닝 비교 실험 (계란 낙하)', emoji: '👟', theme: ['#fed7aa', '#ea580c'], views: 176000, sec: 36, likes: 9900, products: [P('클라우드 쿠션 러닝화', 139000, 30, '👟', 210, 1456733)] },
    { id: 'c11', cover: 7810570, category: 'beauty', channel: 'puremoon', title: '틴트 12컬러 한 번에 발색 💋', emoji: '💋', theme: ['#fecdd3', '#e11d48'], views: 264000, sec: 33, likes: 15600, products: [P('워터 글로우 틴트 12컬러', 18000, 33, '💋', 520, 28736962)] },
    { id: 'c12', cover: 30185198, category: 'life', channel: 'petpal', title: '강아지 패딩 입히기 성공 🐶', emoji: '🐶', theme: ['#fce7f3', '#db2777'], views: 119000, sec: 21, likes: 10300, products: [P('반려견 경량 패딩', 39000, 35, '🐕', 140, 30375593)] },
  ];

  /* 다시보기 (daysAgo: 며칠 전 방송) */
  // 영상과 표지 파일은 저장소에 두지 않는다. 로컬은 Vite, 운영은 Nginx가 이 경로를 제공한다.
  const REPLAY_MEDIA = '/media/replays';
  const REPLAYS = [
    { id: 'r2', cover: `${REPLAY_MEDIA}/shoppinglive-2129391.jpg`, category: 'food', channel: 'hanwoo', title: '우메종 투쁠 한우 홀리데이 홈파티 특가 라이브 🎅', emoji: '🥩', theme: ['#ffcab0', '#d63031'], views: 156000, sec: 3697, video: `${REPLAY_MEDIA}/shoppinglive-2129391.mp4`, daysAgo: 1, likes: 21000, products: [P('1++ 한우 채끝 500g', 89000, 30, '🥩', 60, 35077453)] },
    { id: 'r13', cover: `${REPLAY_MEDIA}/shoppinglive-2132373.jpg`, category: 'food', channel: 'ohkitchen', title: '셰프의 식재료 3화 🥚 계란 with 장희은 셰프님', emoji: '🥚', theme: ['#ffe8a3', '#e59f3c'], views: 68000, sec: 3874, video: `${REPLAY_MEDIA}/shoppinglive-2132373.mp4`, daysAgo: 1, likes: 7400, products: [P('무항생제 특란 바른계란 60구', 24900, 20, '🥚', 150), P('우포양계 무항생제 초란 60구', 22900, 15, '🐣', 120)] },
    { id: 'r14', cover: `${REPLAY_MEDIA}/shoppinglive-2131168.jpg`, category: 'food', channel: 'homecafe', title: '소담스퀘어 강원 × 2026 BEST 앵콜 LIVE 🎁', emoji: '🍞', theme: ['#d6ecff', '#5a9bd8'], views: 47000, sec: 3595, video: `${REPLAY_MEDIA}/shoppinglive-2131168.mp4`, daysAgo: 2, likes: 5300, products: [P('잼있는농부 블루베리+ABC주스', 35000, 30, '🫐', 200), P('잼있는농부 블루베리 누룽지 350g', 12900, 20, '🍘', 180), P('100% 통밀식빵 900g', 13900, 15, '🍞', 90)] },
    { id: 'r15', cover: `${REPLAY_MEDIA}/shoppinglive-2113071.jpg`, category: 'food', channel: 'ohkitchen', title: '오늘의윤미담 × 쌀명당 26년 햅쌀 특가 🍚', emoji: '🍚', theme: ['#ffc1d9', '#f0531c'], views: 82000, sec: 3708, video: `${REPLAY_MEDIA}/shoppinglive-2113071.mp4`, daysAgo: 2, likes: 8600, products: [P('쌀명당 26년 햅쌀 10kg', 45900, 25, '🍚', 240)] },
    { id: 'r1', cover: 30089117, category: 'beauty', channel: 'puremoon', title: '쿠션팩트 인생템 찾기 🌙 커버력 실험 라이브', emoji: '💄', theme: ['#ffd1dc', '#e75480'], views: 241000, sec: 3920, daysAgo: 1, likes: 32000, products: [P('커버 글로우 쿠션', 32000, 40, '💄', 400, 17679435), P('쿠션 리필 2입', 24000, 30, '🪞', 300, 16212410)] },
    { id: 'r3', cover: 5789010, category: 'fashion', channel: 'fitmood', title: '겨울 니트 20종 코디 라이브 🧶', emoji: '🧶', theme: ['#ffe5b4', '#e17055'], views: 98000, sec: 4210, daysAgo: 2, likes: 11000, products: [P('램스울 크루넥 니트', 59000, 45, '🧶', 300, 14641437), P('케이블 카디건', 69000, 40, '🧥', 200, 5603269)] },
    { id: 'r4', cover: 7641016, category: 'tech', channel: 'techmaru', title: '로봇청소기 끝장 비교 라이브 🤖', emoji: '🤖', theme: ['#d0ebff', '#1c7ed6'], views: 187000, sec: 5100, daysAgo: 2, likes: 16400, products: [P('물걸레 로봇청소기', 599000, 32, '🤖', 40, 7641488), P('자동 먼지비움 스테이션', 159000, 20, '🗑️', 70, 35147280)] },
    { id: 'r5', cover: 11133944, category: 'life', channel: 'ohkitchen', title: '전기밥솥 vs 압력솥 밥맛 블라인드 테스트 🍚', emoji: '🍚', theme: ['#e6fcf5', '#20c997'], views: 73000, sec: 3020, daysAgo: 3, likes: 6200, products: [P('IH 압력밥솥 6인용', 249000, 35, '🍚', 60, 36694553)] },
    { id: 'r6', cover: 31380758, category: 'kids', channel: 'kidsforest', title: '유아 겨울 내복 사이즈 가이드 👶', emoji: '👶', theme: ['#fff0f6', '#f06595'], views: 45000, sec: 2650, daysAgo: 3, likes: 3800, products: [P('오가닉 내복 3종 세트', 49000, 40, '👶', 200, 3875082)] },
    { id: 'r7', cover: 1591366, category: 'travel', channel: 'tripbox', title: '동남아 겨울 휴양지 BEST 5 특가 🏝️', emoji: '🏝️', theme: ['#c3fae8', '#0ca678'], views: 132000, sec: 3600, daysAgo: 4, likes: 14800, products: [P('휴양지 리조트 4박 패키지', 1290000, 25, '🏝️', 30, 2259226)] },
    { id: 'r8', cover: 7364484, category: 'hobby', channel: 'campwood', title: '캠핑 감성 조명 꾸미기 🏮', emoji: '🏮', theme: ['#fff3bf', '#f08c00'], views: 39000, sec: 2400, daysAgo: 4, likes: 2900, products: [P('LED 감성 랜턴', 39000, 30, '🏮', 150, 18415303), P('갈란드 전구 10m', 19000, 25, '💡', 300, 15589677)] },
    { id: 'r9', cover: 1179581, category: 'culture', channel: 'bookntea', title: '연말 공연 티켓 오픈 라이브 🎫', emoji: '🎫', theme: ['#e5dbff', '#7048e8'], views: 61000, sec: 2880, daysAgo: 5, likes: 5100, products: [P('콘서트 R석 1매', 154000, 20, '🎫', 80, 4218027)] },
    { id: 'r10', cover: 8987828, category: 'food', channel: 'homecafe', title: '스페셜티 원두 4종 시음 라이브 ☕', emoji: '☕', theme: ['#f8e1c4', '#8d5524'], views: 52000, sec: 3300, daysAgo: 5, likes: 4300, products: [P('스페셜티 원두 4종 샘플러', 32000, 35, '☕', 250, 16682442)] },
    { id: 'r11', cover: 8157145, category: 'beauty', channel: 'glowlab', title: '백탁 없는 선크림 찾기 실험 🧴', emoji: '🧴', theme: ['#fff9db', '#fab005'], views: 118000, sec: 3150, daysAgo: 6, likes: 12600, products: [P('워터리 선에센스 1+1', 26000, 45, '🧴', 500, 16378487)] },
    { id: 'r12', cover: 7725617, category: 'life', channel: 'petpal', title: '고양이 숨숨집 DIY & 신상 소개 🐱', emoji: '🐱', theme: ['#ffe8cc', '#fd7e14'], views: 84000, sec: 2760, daysAgo: 6, likes: 9900, products: [P('원목 캣타워 숨숨집', 89000, 30, '🐱', 50, 10292640)] },
  ];

  const COUPONS = [
    { id: 'cp1', title: '라이브 첫 구매 쿠폰', amount: '5,000원', desc: '3만원 이상 구매 시 사용', theme: ['#ff2e63', '#ff7a45'] },
    { id: 'cp2', title: '뷰티 라이브 전용', amount: '15%', desc: '최대 1만원 할인 · 뷰티 상품', theme: ['#f75fb4', '#a463f5'] },
    { id: 'cp3', title: '푸드 라이브 무료배송', amount: '무료배송', desc: '산지직송 상품 한정', theme: ['#22c1a3', '#2f80ed'] },
    { id: 'cp4', title: '연말 장바구니 쿠폰', amount: '10%', desc: '5만원 이상 · 최대 2만원 할인', theme: ['#5b5bf6', '#18b4f5'] },
  ];

  const KEYWORDS = ['수분크림', '감귤', '롱패딩', '무선이어폰', '한우', '원목 장난감', '료칸', '러닝화'];

  const NICKS = ['sun***', '도토리**', 'happy_m***', '김*진', 'jjang***', '보리맘**', 'moon***', '이*아', 'coffee***', '하늘**',
    'mint***', '최*호', 'bbang***', '귤귤**', 'snow***', '박*연', 'yeon***', '쿠키**', 'run***', '정*우', 'luna***', '라떼**', 'star***', '한*수'];

  const CHAT_POOL = [
    '와 가격 실화인가요?', '방금 구매했어요!! 🙌', '색감 너무 예뻐요', '배송은 언제 시작돼요?', '재고 얼마나 남았나요?',
    '작년에 사고 좋아서 또 왔어요', '쿠폰이랑 같이 적용되나요?', '👍👍👍', '❤️❤️❤️', '선물 포장도 되나요?',
    '지금 들어왔어요~ 뭐 팔아요?', '목소리 너무 좋으세요 ㅎㅎ', '사이즈 추천해주세요 ㅠㅠ', '오늘 라방가가 제일 싸네요', '장바구니에 담았어요',
    '구성 다시 한 번만 보여주세요!', '친정엄마 선물로 딱이네요', '품절 임박이래요 서두르세요', '실물 보니까 더 좋아 보여요', '언박싱 너무 기다렸어요',
    '2개 샀어요 😊', '반품은 어떻게 하나요?', '할인 언제까지예요?', '퇴근길에 보는 중 🚌', '이거 진짜 좋아요 추천!',
    '혹시 다른 색상도 있나요?', '와 대박', '방송 너무 재밌어요 ㅋㅋ', '결제 완료~', '오늘 사은품 뭐예요?',
    '설명 진짜 꼼꼼하시다', '맛있어 보여요 🤤', '아이 선물로 샀어요', '친구한테 링크 보냈어요', '라이브 알림 받고 왔어요!',
    '두 번째 구매예요', '확대해서 보여주세요!', '배송비 무료 맞죠?', '가격 보고 바로 결제', '다음 방송도 기대할게요',
  ];

  const HOST_TALK = [
    '지금 들어오신 분들 반가워요! 하트 한 번씩 눌러주세요 ❤️', '현재 대표 상품 재고가 빠르게 줄고 있어요!',
    '질문 남겨주시면 바로 답변드릴게요 😊', '라이브 혜택은 방송 종료와 함께 사라져요!',
    '쿠폰 받기 먼저 하시고 구매하시면 더 저렴해요', '구성 한 번 더 보여드릴게요~', '오늘 구매하시면 내일 바로 출고돼요 🚚',
  ];

  const HOST_REPLY = [
    '좋은 질문 감사해요! 😊 화면으로 바로 보여드릴게요', '네~ 오늘 주문 건은 내일 바로 출고돼요!',
    '쿠폰은 중복 적용 가능해요 🙆', '사이즈는 정사이즈로 추천드려요!', '재고는 아직 넉넉해요, 천천히 고르세요~',
    '네 맞아요! 라이브 중에만 이 가격이에요', '반품·교환은 수령 후 7일 이내 가능해요',
  ];

  // 저장된 알림과 장바구니에서 쓰는 기존 키를 유지하고 주소에는 숫자 ID를 사용합니다.
  const BROADCASTS = new Map();
  const groups = [[100, LIVES], [200, SCHEDULE], [300, CLIPS], [400, REPLAYS]];
  for (const [base, items] of groups) {
    for (const item of items) {
      item.routeId = base + Number(item.id.slice(1));
      BROADCASTS.set(String(item.routeId), item);
    }
  }

  return {
    CATEGORIES, CHANNELS, LIVES, SCHEDULE, CLIPS, REPLAYS, BROADCASTS,
    COUPONS, KEYWORDS, NICKS, CHAT_POOL, HOST_TALK, HOST_REPLY,
  };
})();

export default demoData
