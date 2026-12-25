-- 테스트 전용. 빈 스키마에 한 번 실행합니다.

SET NAMES utf8mb4;

START TRANSACTION;

INSERT INTO categories (id
                      , code
                      , name
                      , icon_emoji
                      , display_order
                       )
VALUES      (1
           , 'all'
           , '전체'
           , '✨'
           , 0
            )
          , (2
           , 'beauty'
           , '뷰티'
           , '💄'
           , 1
            )
          , (3
           , 'food'
           , '푸드'
           , '🍽️'
           , 2
            )
          , (4
           , 'fashion'
           , '패션'
           , '👗'
           , 3
            )
          , (5
           , 'life'
           , '라이프'
           , '🏠'
           , 4
            )
          , (6
           , 'travel'
           , '여행·체험'
           , '✈️'
           , 5
            )
          , (7
           , 'kids'
           , '키즈'
           , '🧸'
           , 6
            )
          , (8
           , 'tech'
           , '테크'
           , '🎧'
           , 7
            )
          , (9
           , 'hobby'
           , '취미·레저'
           , '⛺'
           , 8
            )
          , (10
           , 'culture'
           , '문화생활'
           , '🎭'
           , 9
            );

INSERT INTO channels (id
                    , name
                    , avatar_emoji
                     )
VALUES      (1
           , '글로우랩'
           , '🌸'
            )
          , (2
           , '한라농원'
           , '🍊'
            )
          , (3
           , '서울클로젯'
           , '🧥'
            )
          , (4
           , '테크마루'
           , '🎧'
            )
          , (5
           , '오늘의주방'
           , '🍳'
            )
          , (6
           , '명품한우마을'
           , '🥩'
            )
          , (7
           , '꼬마숲'
           , '🧸'
            )
          , (8
           , '트립박스'
           , '✈️'
            )
          , (9
           , '캠프우드'
           , '⛺'
            )
          , (10
           , '북앤티'
           , '📚'
            )
          , (11
           , '퓨어문'
           , '🌙'
            )
          , (12
           , '홈카페랩'
           , '☕'
            )
          , (13
           , '펫팔'
           , '🐶'
            )
          , (14
           , 'Enshora'
           , '🎥'
            )
          , (15
           , '핏앤무드'
           , '👟'
            );

INSERT INTO broadcasts (id
                      , route_key
                      , channel_id
                      , category_id
                      , broadcast_type
                      , title
                      , is_featured
                      , theme_color_primary
                      , theme_color_secondary
                      , thumbnail_url
                      , video_url
                      , notice_text
                      , duration_sec
                      , view_count
                       )
VALUES      (115
           , '115'
           , 6
           , 3
           , 'live'
           , '우메종 투쁠 한우 홀리데이 홈파티 라이브 🎅'
           , 1
           , '#ffcab0'
           , '#d63031'
           , '/media/live-loops/shoppinglive-2129391.jpg'
           , '/media/live-loops/shoppinglive-2129391.mp4'
           , NULL
           , NULL
           , 3120
            )
          , (116
           , '116'
           , 5
           , 3
           , 'live'
           , '셰프의 식재료 3화 🥚 계란 with 장희은 셰프님'
           , 1
           , '#ffe8a3'
           , '#e59f3c'
           , '/media/live-loops/shoppinglive-2132373.jpg'
           , '/media/live-loops/shoppinglive-2132373.mp4'
           , NULL
           , NULL
           , 2480
            )
          , (117
           , '117'
           , 12
           , 3
           , 'live'
           , '소담스퀘어 강원 × 2026 BEST 앵콜 LIVE 🎁'
           , 1
           , '#d6ecff'
           , '#5a9bd8'
           , '/media/live-loops/shoppinglive-2131168.jpg'
           , '/media/live-loops/shoppinglive-2131168.mp4'
           , NULL
           , NULL
           , 1930
            )
          , (101
           , '101'
           , 1
           , 2
           , 'live'
           , '겨울 보습 끝판왕 💧 수분크림 라이브'
           , 1
           , '#ffc3d4'
           , '#ff6f9c'
           , 'https://images.pexels.com/photos/9774613/pexels-photo-9774613.jpeg'
           , NULL
           , NULL
           , NULL
           , 12840
            )
          , (102
           , '102'
           , 2
           , 3
           , 'live'
           , '새콤달콤 제주 노지감귤 산지직송! 5kg 한정수량'
           , 1
           , '#ffe08a'
           , '#ff9a3c'
           , 'https://images.pexels.com/photos/2294477/pexels-photo-2294477.jpeg'
           , NULL
           , '오늘 주문 건은 내일 아침 농장에서 바로 수확해 발송해요 🍊'
           , NULL
           , 8420
            )
          , (103
           , '103'
           , 3
           , 4
           , 'live'
           , '롱패딩 핏 비교! 컬러 9종 전부 입어볼게요'
           , 1
           , '#b8c6ff'
           , '#5b6cff'
           , 'https://images.pexels.com/photos/36018377/pexels-photo-36018377.jpeg'
           , NULL
           , '사이즈 문의는 키·몸무게를 남겨주시면 바로 추천드려요!'
           , NULL
           , 21530
            )
          , (104
           , '104'
           , 4
           , 8
           , 'live'
           , '노이즈캔슬링 무선이어폰 언박싱 & 주요 기능 소개'
           , 1
           , '#9ee7ff'
           , '#4a6cf7'
           , 'https://images.pexels.com/photos/15399396/pexels-photo-15399396.jpeg'
           , NULL
           , NULL
           , NULL
           , 6730
            )
          , (105
           , '105'
           , 5
           , 5
           , 'live'
           , '주방이 달라지는 통3중 스텐 냄비 3종 세트 쿡방 라이브'
           , 0
           , '#c9f5d2'
           , '#34c07a'
           , 'https://images.pexels.com/photos/6213723/pexels-photo-6213723.jpeg'
           , NULL
           , '방송 중 직접 요리해 보여드려요. 궁금한 점 편하게 물어보세요!'
           , NULL
           , 4310
            )
          , (106
           , '106'
           , 6
           , 3
           , 'live'
           , '연말 선물 준비 끝! 1++ 한우 등심 선물세트'
           , 1
           , '#ffb6a3'
           , '#e8283f'
           , 'https://images.pexels.com/photos/8934875/pexels-photo-8934875.jpeg'
           , NULL
           , NULL
           , NULL
           , 15320
            )
          , (107
           , '107'
           , 7
           , 7
           , 'live'
           , '크리스마스 선물 고민 끝 🎄 원목 장난감 특집'
           , 0
           , '#ffd1f1'
           , '#a18cd1'
           , 'https://images.pexels.com/photos/7269700/pexels-photo-7269700.jpeg'
           , NULL
           , '12/23(수) 오후 3시까지 주문하면 크리스마스 전에 도착해요!'
           , NULL
           , 3980
            )
          , (108
           , '108'
           , 8
           , 6
           , 'live'
           , '겨울 온천 료칸 2박 패키지 ♨️ 라이브 단독 오픈'
           , 1
           , '#bcd9ff'
           , '#6a8dff'
           , 'https://images.pexels.com/photos/16792627/pexels-photo-16792627.jpeg'
           , NULL
           , NULL
           , NULL
           , 9260
            )
          , (109
           , '109'
           , 9
           , 9
           , 'live'
           , '동계 캠핑 필수템! 쉘터 텐트 & 구스 침낭'
           , 0
           , '#dcf7a8'
           , '#56ab2f'
           , 'https://images.pexels.com/photos/20471945/pexels-photo-20471945.jpeg'
           , NULL
           , NULL
           , NULL
           , 2870
            )
          , (110
           , '110'
           , 10
           , 10
           , 'live'
           , '연말 뮤지컬 티켓 안내 + 배우 미니 토크'
           , 0
           , '#e7d2ff'
           , '#8ec5fc'
           , 'https://images.pexels.com/photos/8994700/pexels-photo-8994700.jpeg'
           , NULL
           , '좌석은 결제 순서대로 자동 배정돼요. 1인 4매까지 구매할 수 있어요.'
           , NULL
           , 1920
            )
          , (111
           , '111'
           , 11
           , 2
           , 'live'
           , '립 메이크업 클래스 💋 신상 틴트 12컬러 전부 발색'
           , 0
           , '#ffb3b8'
           , '#f78ca0'
           , 'https://images.pexels.com/photos/6648498/pexels-photo-6648498.jpeg'
           , NULL
           , NULL
           , NULL
           , 7650
            )
          , (112
           , '112'
           , 12
           , 3
           , 'live'
           , '홈카페 원두 소개! 라떼아트 시연까지'
           , 0
           , '#f3d9b1'
           , '#b07d48'
           , 'https://images.pexels.com/photos/15801079/pexels-photo-15801079.jpeg'
           , NULL
           , NULL
           , NULL
           , 5140
            )
          , (113
           , '113'
           , 13
           , 5
           , 'live'
           , '강아지 겨울 패딩 & 극세사 방석 신상 라이브'
           , 0
           , '#ffd6ea'
           , '#f08bb4'
           , 'https://images.pexels.com/photos/25650399/pexels-photo-25650399.jpeg'
           , NULL
           , NULL
           , NULL
           , 3320
            )
          , (114
           , '114'
           , 15
           , 4
           , 'live'
           , '쿠셔닝 끝판왕 러닝화 첫 공개 & 사이즈 꿀팁'
           , 0
           , '#ffe0a3'
           , '#fd8c5f'
           , 'https://images.pexels.com/photos/8454904/pexels-photo-8454904.jpeg'
           , NULL
           , '정사이즈 추천! 발볼이 넓다면 반 치수 크게 선택해 주세요.'
           , NULL
           , 6040
            )
          , (301
           , '301'
           , 1
           , 2
           , 'clip'
           , '수분크림 바르고 6시간 뒤 피부 실화?'
           , 0
           , '#ffd6e0'
           , '#ff8fab'
           , 'https://images.pexels.com/photos/9774854/pexels-photo-9774854.jpeg'
           , NULL
           , NULL
           , 38
           , 182000
            )
          , (302
           , '302'
           , 2
           , 3
           , 'clip'
           , '감귤 껍질 한 번에 까는 꿀팁 🍊'
           , 0
           , '#ffeaa7'
           , '#fdcb6e'
           , 'https://images.pexels.com/photos/16142330/pexels-photo-16142330.jpeg'
           , NULL
           , NULL
           , 24
           , 94000
            )
          , (303
           , '303'
           , 3
           , 4
           , 'clip'
           , '롱패딩 핏 비교 S vs M vs L'
           , 0
           , '#c7d2fe'
           , '#6366f1'
           , 'https://images.pexels.com/photos/14991031/pexels-photo-14991031.jpeg'
           , NULL
           , NULL
           , 45
           , 311000
            )
          , (304
           , '304'
           , 4
           , 8
           , 'clip'
           , '노캔 켜는 순간 지하철이 조용해짐 🎧'
           , 0
           , '#a5f3fc'
           , '#0891b2'
           , 'https://images.pexels.com/photos/8374253/pexels-photo-8374253.jpeg'
           , NULL
           , NULL
           , 31
           , 128000
            )
          , (305
           , '305'
           , 5
           , 5
           , 'clip'
           , '스텐 냄비 길들이기 30초 정리'
           , 0
           , '#bbf7d0'
           , '#16a34a'
           , 'https://images.pexels.com/photos/13533551/pexels-photo-13533551.jpeg'
           , NULL
           , NULL
           , 30
           , 67000
            )
          , (306
           , '306'
           , 7
           , 7
           , 'clip'
           , '아이가 1시간 동안 집중한 장난감'
           , 0
           , '#fbcfe8'
           , '#a855f7'
           , 'https://images.pexels.com/photos/7269694/pexels-photo-7269694.jpeg'
           , NULL
           , NULL
           , 42
           , 52000
            )
          , (307
           , '307'
           , 8
           , 6
           , 'clip'
           , '료칸 객실 투어 ♨️ 노천탕 딸린 방'
           , 0
           , '#bfdbfe'
           , '#3b82f6'
           , 'https://images.pexels.com/photos/8073161/pexels-photo-8073161.jpeg'
           , NULL
           , NULL
           , 55
           , 205000
            )
          , (308
           , '308'
           , 9
           , 9
           , 'clip'
           , '영하 10도 동계 캠핑 브이로그 ⛺'
           , 0
           , '#d9f99d'
           , '#65a30d'
           , 'https://images.pexels.com/photos/11327495/pexels-photo-11327495.jpeg'
           , NULL
           , NULL
           , 48
           , 88000
            )
          , (309
           , '309'
           , 12
           , 3
           , 'clip'
           , '집에서 만드는 하트 라떼아트 ☕'
           , 0
           , '#fde68a'
           , '#b45309'
           , 'https://images.pexels.com/photos/4913342/pexels-photo-4913342.jpeg'
           , NULL
           , NULL
           , 27
           , 143000
            )
          , (310
           , '310'
           , 15
           , 4
           , 'clip'
           , '러닝화 쿠셔닝 비교 실험 (계란 낙하)'
           , 0
           , '#fed7aa'
           , '#ea580c'
           , 'https://images.pexels.com/photos/12659352/pexels-photo-12659352.jpeg'
           , NULL
           , NULL
           , 36
           , 176000
            )
          , (311
           , '311'
           , 11
           , 2
           , 'clip'
           , '틴트 12컬러 한 번에 발색 💋'
           , 0
           , '#fecdd3'
           , '#e11d48'
           , 'https://images.pexels.com/photos/7810570/pexels-photo-7810570.jpeg'
           , NULL
           , NULL
           , 33
           , 264000
            )
          , (312
           , '312'
           , 13
           , 5
           , 'clip'
           , '강아지 패딩 입히기 성공 🐶'
           , 0
           , '#fce7f3'
           , '#db2777'
           , 'https://images.pexels.com/photos/30185198/pexels-photo-30185198.jpeg'
           , NULL
           , NULL
           , 21
           , 119000
            )
          , (402
           , '402'
           , 6
           , 3
           , 'replay'
           , '우메종 투쁠 한우 홀리데이 홈파티 라이브 🎅'
           , 0
           , '#ffcab0'
           , '#d63031'
           , '/media/replays/shoppinglive-2129391.jpg'
           , '/media/replays/shoppinglive-2129391.mp4'
           , NULL
           , 3697
           , 156000
            )
          , (413
           , '413'
           , 5
           , 3
           , 'replay'
           , '셰프의 식재료 3화 🥚 계란 with 장희은 셰프님'
           , 0
           , '#ffe8a3'
           , '#e59f3c'
           , '/media/replays/shoppinglive-2132373.jpg'
           , '/media/replays/shoppinglive-2132373.mp4'
           , NULL
           , 3874
           , 68000
            )
          , (414
           , '414'
           , 12
           , 3
           , 'replay'
           , '소담스퀘어 강원 × 2026 BEST 앵콜 LIVE 🎁'
           , 0
           , '#d6ecff'
           , '#5a9bd8'
           , '/media/replays/shoppinglive-2131168.jpg'
           , '/media/replays/shoppinglive-2131168.mp4'
           , NULL
           , 3595
           , 47000
            )
          , (415
           , '415'
           , 5
           , 3
           , 'replay'
           , '오늘의윤미담 × 쌀명당 26년 햅쌀 소개 🍚'
           , 0
           , '#ffc1d9'
           , '#f0531c'
           , '/media/replays/shoppinglive-2113071.jpg'
           , '/media/replays/shoppinglive-2113071.mp4'
           , NULL
           , 3708
           , 82000
            )
          , (401
           , '401'
           , 11
           , 2
           , 'replay'
           , '쿠션팩트 인생템 찾기 🌙 커버력 실험 라이브'
           , 0
           , '#ffd1dc'
           , '#e75480'
           , 'https://images.pexels.com/photos/30089117/pexels-photo-30089117.jpeg'
           , NULL
           , NULL
           , 3920
           , 241000
            )
          , (403
           , '403'
           , 15
           , 4
           , 'replay'
           , '겨울 니트 20종 코디 라이브 🧶'
           , 0
           , '#ffe5b4'
           , '#e17055'
           , 'https://images.pexels.com/photos/5789010/pexels-photo-5789010.jpeg'
           , NULL
           , NULL
           , 4210
           , 98000
            )
          , (404
           , '404'
           , 4
           , 8
           , 'replay'
           , '로봇청소기 끝장 비교 라이브 🤖'
           , 0
           , '#d0ebff'
           , '#1c7ed6'
           , 'https://images.pexels.com/photos/7641016/pexels-photo-7641016.jpeg'
           , NULL
           , NULL
           , 5100
           , 187000
            )
          , (405
           , '405'
           , 5
           , 5
           , 'replay'
           , '전기밥솥 vs 압력솥 밥맛 블라인드 테스트 🍚'
           , 0
           , '#e6fcf5'
           , '#20c997'
           , 'https://images.pexels.com/photos/11133944/pexels-photo-11133944.jpeg'
           , NULL
           , NULL
           , 3020
           , 73000
            )
          , (406
           , '406'
           , 7
           , 7
           , 'replay'
           , '유아 겨울 내복 사이즈 가이드 👶'
           , 0
           , '#fff0f6'
           , '#f06595'
           , 'https://images.pexels.com/photos/31380758/pexels-photo-31380758.jpeg'
           , NULL
           , NULL
           , 2650
           , 45000
            )
          , (407
           , '407'
           , 8
           , 6
           , 'replay'
           , '동남아 겨울 휴양지 BEST 5 🏝️'
           , 0
           , '#c3fae8'
           , '#0ca678'
           , 'https://images.pexels.com/photos/1591366/pexels-photo-1591366.jpeg'
           , NULL
           , NULL
           , 3600
           , 132000
            )
          , (408
           , '408'
           , 9
           , 9
           , 'replay'
           , '캠핑 감성 조명 꾸미기 🏮'
           , 0
           , '#fff3bf'
           , '#f08c00'
           , 'https://images.pexels.com/photos/7364484/pexels-photo-7364484.jpeg'
           , NULL
           , NULL
           , 2400
           , 39000
            )
          , (409
           , '409'
           , 10
           , 10
           , 'replay'
           , '연말 공연 티켓 오픈 라이브 🎫'
           , 0
           , '#e5dbff'
           , '#7048e8'
           , 'https://images.pexels.com/photos/1179581/pexels-photo-1179581.jpeg'
           , NULL
           , NULL
           , 2880
           , 61000
            )
          , (410
           , '410'
           , 12
           , 3
           , 'replay'
           , '스페셜티 원두 4종 시음 라이브 ☕'
           , 0
           , '#f8e1c4'
           , '#8d5524'
           , 'https://images.pexels.com/photos/8987828/pexels-photo-8987828.jpeg'
           , NULL
           , NULL
           , 3300
           , 52000
            )
          , (411
           , '411'
           , 1
           , 2
           , 'replay'
           , '백탁 없는 선크림 찾기 실험 🧴'
           , 0
           , '#fff9db'
           , '#fab005'
           , 'https://images.pexels.com/photos/8157145/pexels-photo-8157145.jpeg'
           , NULL
           , NULL
           , 3150
           , 118000
            )
          , (412
           , '412'
           , 13
           , 5
           , 'replay'
           , '고양이 숨숨집 DIY & 신상 소개 🐱'
           , 0
           , '#ffe8cc'
           , '#fd7e14'
           , 'https://images.pexels.com/photos/7725617/pexels-photo-7725617.jpeg'
           , NULL
           , NULL
           , 2760
           , 84000
            );

INSERT INTO broadcast_tags (broadcast_id
                          , tag_name
                          , display_order
                           )
VALUES      (117
           , '앵콜'
           , 0
            )
          , (102
           , '산지직송'
           , 0
            )
          , (102
           , '한정수량'
           , 1
            )
          , (106
           , '선물세트'
           , 0
            )
          , (108
           , '라이브 단독'
           , 0
            )
          , (111
           , '신상'
           , 0
            )
          , (113
           , '신상'
           , 0
            )
          , (114
           , '첫 공개'
           , 0
            )
          , (414
           , '앵콜'
           , 0
            )
          , (412
           , '신상'
           , 0
            );

INSERT INTO products (id
                    , product_key
                    , channel_id
                    , name
                    , image_url
                    , list_price
                    , stock_qty
                     )
VALUES      (1
           , 'P001'
           , 6
           , '1++ 한우 채끝 500g'
           , 'https://images.pexels.com/photos/35077453/pexels-photo-35077453.jpeg'
           , 89000
           , 60
            )
          , (2
           , 'P002'
           , 5
           , '무항생제 특란 바른계란 60구'
           , NULL
           , 24900
           , 150
            )
          , (3
           , 'P003'
           , 5
           , '우포양계 무항생제 초란 60구'
           , NULL
           , 22900
           , 120
            )
          , (4
           , 'P004'
           , 12
           , '잼있는농부 블루베리+ABC주스'
           , NULL
           , 35000
           , 200
            )
          , (5
           , 'P005'
           , 12
           , '잼있는농부 블루베리 누룽지 350g'
           , NULL
           , 12900
           , 180
            )
          , (6
           , 'P006'
           , 12
           , '100% 통밀식빵 900g'
           , NULL
           , 13900
           , 90
            )
          , (7
           , 'P007'
           , 1
           , '딥모이스처 수분크림 50ml'
           , 'https://images.pexels.com/photos/36207011/pexels-photo-36207011.jpeg'
           , 38000
           , 132
            )
          , (8
           , 'P008'
           , 1
           , '시카 진정 토너 300ml'
           , 'https://images.pexels.com/photos/8054400/pexels-photo-8054400.jpeg'
           , 24000
           , 210
            )
          , (9
           , 'P009'
           , 1
           , '수분 앰플 3종 기획세트'
           , 'https://images.pexels.com/photos/4119559/pexels-photo-4119559.jpeg'
           , 52000
           , 48
            )
          , (10
           , 'P010'
           , 2
           , '제주 노지감귤 5kg 로얄과'
           , 'https://images.pexels.com/photos/18255284/pexels-photo-18255284.jpeg'
           , 29900
           , 87
            )
          , (11
           , 'P011'
           , 2
           , '한라봉 3kg 선물용'
           , 'https://images.pexels.com/photos/7703351/pexels-photo-7703351.jpeg'
           , 39900
           , 64
            )
          , (12
           , 'P012'
           , 2
           , '감귤 말랭이 10봉'
           , 'https://images.pexels.com/photos/7703345/pexels-photo-7703345.jpeg'
           , 15900
           , 300
            )
          , (13
           , 'P013'
           , 3
           , '구스다운 오버핏 롱패딩'
           , 'https://images.pexels.com/photos/35027803/pexels-photo-35027803.jpeg'
           , 289000
           , 156
            )
          , (14
           , 'P014'
           , 3
           , '캐시미어 블렌드 머플러'
           , 'https://images.pexels.com/photos/19346997/pexels-photo-19346997.jpeg'
           , 59000
           , 220
            )
          , (15
           , 'P015'
           , 3
           , '울 니트 비니'
           , 'https://images.pexels.com/photos/1734798/pexels-photo-1734798.jpeg'
           , 19000
           , 410
            )
          , (16
           , 'P016'
           , 4
           , 'ANC 무선이어폰 Pro 2세대'
           , 'https://images.pexels.com/photos/16240420/pexels-photo-16240420.jpeg'
           , 159000
           , 95
            )
          , (17
           , 'P017'
           , 4
           , '15W 고속 무선충전 패드'
           , 'https://images.pexels.com/photos/10104285/pexels-photo-10104285.jpeg'
           , 39000
           , 180
            )
          , (18
           , 'P018'
           , 4
           , '이어폰 실리콘 케이스'
           , 'https://images.pexels.com/photos/32940456/pexels-photo-32940456.jpeg'
           , 12900
           , 500
            )
          , (19
           , 'P019'
           , 5
           , '통3중 스텐 냄비 3종 세트'
           , 'https://images.pexels.com/photos/13533551/pexels-photo-13533551.jpeg'
           , 149000
           , 72
            )
          , (20
           , 'P020'
           , 5
           , '논스틱 프라이팬 28cm'
           , 'https://images.pexels.com/photos/29462835/pexels-photo-29462835.jpeg'
           , 45000
           , 140
            )
          , (21
           , 'P021'
           , 5
           , '실리콘 조리도구 5종'
           , 'https://images.pexels.com/photos/3722564/pexels-photo-3722564.jpeg'
           , 29000
           , 260
            )
          , (22
           , 'P022'
           , 6
           , '1++ 한우 등심 선물세트 1.2kg'
           , 'https://images.pexels.com/photos/31313528/pexels-photo-31313528.jpeg'
           , 198000
           , 40
            )
          , (23
           , 'P023'
           , 6
           , '한우 불고기 300g x 4팩'
           , 'https://images.pexels.com/photos/5774159/pexels-photo-5774159.jpeg'
           , 59000
           , 120
            )
          , (24
           , 'P024'
           , 6
           , '한우 사골곰탕 10팩'
           , 'https://images.pexels.com/photos/15876419/pexels-photo-15876419.jpeg'
           , 39000
           , 200
            )
          , (25
           , 'P025'
           , 7
           , '원목 공룡 피규어 6종'
           , 'https://images.pexels.com/photos/3661261/pexels-photo-3661261.jpeg'
           , 49000
           , 30
            )
          , (26
           , 'P026'
           , 7
           , '원목 숫자 블록 세트'
           , 'https://images.pexels.com/photos/311268/pexels-photo-311268.jpeg'
           , 39000
           , 55
            )
          , (27
           , 'P027'
           , 7
           , '원목 헬리콥터 장난감'
           , 'https://images.pexels.com/photos/3662712/pexels-photo-3662712.jpeg'
           , 29000
           , 90
            )
          , (28
           , 'P028'
           , 8
           , '료칸 2박 3일 항공+숙박'
           , 'https://images.pexels.com/photos/34985823/pexels-photo-34985823.jpeg'
           , 899000
           , 25
            )
          , (29
           , 'P029'
           , 8
           , '온천 리조트 1박 + 가이세키'
           , 'https://images.pexels.com/photos/32027904/pexels-photo-32027904.jpeg'
           , 459000
           , 40
            )
          , (30
           , 'P030'
           , 8
           , '교토 전통거리 반나절 투어'
           , 'https://images.pexels.com/photos/18000839/pexels-photo-18000839.jpeg'
           , 59000
           , 100
            )
          , (31
           , 'P031'
           , 9
           , '동계 쉘터 텐트 4인용'
           , 'https://images.pexels.com/photos/11179819/pexels-photo-11179819.jpeg'
           , 389000
           , 22
            )
          , (32
           , 'P032'
           , 9
           , '구스다운 동계 침낭'
           , 'https://images.pexels.com/photos/10772129/pexels-photo-10772129.jpeg'
           , 219000
           , 38
            )
          , (33
           , 'P033'
           , 9
           , 'LED 감성 랜턴'
           , 'https://images.pexels.com/photos/18415303/pexels-photo-18415303.jpeg'
           , 39000
           , 150
            )
          , (34
           , 'P034'
           , 10
           , '뮤지컬 R석 1매'
           , 'https://images.pexels.com/photos/19658083/pexels-photo-19658083.jpeg'
           , 140000
           , 60
            )
          , (35
           , 'P035'
           , 10
           , '뮤지컬 S석 1매'
           , 'https://images.pexels.com/photos/12616962/pexels-photo-12616962.jpeg'
           , 110000
           , 90
            )
          , (36
           , 'P036'
           , 10
           , '공연 굿즈 패키지'
           , 'https://images.pexels.com/photos/3873488/pexels-photo-3873488.jpeg'
           , 35000
           , 200
            )
          , (37
           , 'P037'
           , 11
           , '워터 글로우 틴트 12컬러'
           , 'https://images.pexels.com/photos/28736962/pexels-photo-28736962.jpeg'
           , 18000
           , 520
            )
          , (38
           , 'P038'
           , 11
           , '립 플럼핑 오일'
           , 'https://images.pexels.com/photos/28736967/pexels-photo-28736967.jpeg'
           , 22000
           , 230
            )
          , (39
           , 'P039'
           , 11
           , '립 & 치크 팔레트'
           , 'https://images.pexels.com/photos/4889720/pexels-photo-4889720.jpeg'
           , 32000
           , 80
            )
          , (40
           , 'P040'
           , 12
           , '스페셜티 원두 구독 (월 2회)'
           , 'https://images.pexels.com/photos/29317659/pexels-photo-29317659.jpeg'
           , 39000
           , 999
            )
          , (41
           , 'P041'
           , 12
           , '핸드드립 입문 세트'
           , 'https://images.pexels.com/photos/7658105/pexels-photo-7658105.jpeg'
           , 49000
           , 70
            )
          , (42
           , 'P042'
           , 12
           , '우유 스팀 피처 600ml'
           , 'https://images.pexels.com/photos/31851151/pexels-photo-31851151.jpeg'
           , 19000
           , 160
            )
          , (43
           , 'P043'
           , 13
           , '반려견 경량 패딩'
           , 'https://images.pexels.com/photos/30375593/pexels-photo-30375593.jpeg'
           , 39000
           , 140
            )
          , (44
           , 'P044'
           , 13
           , '극세사 도넛 방석 L'
           , 'https://images.pexels.com/photos/7615529/pexels-photo-7615529.jpeg'
           , 45000
           , 60
            )
          , (45
           , 'P045'
           , 13
           , '반려견 레인코트 옐로우'
           , 'https://images.pexels.com/photos/5993841/pexels-photo-5993841.jpeg'
           , 25000
           , 110
            )
          , (46
           , 'P046'
           , 15
           , '클라우드 쿠션 러닝화'
           , 'https://images.pexels.com/photos/1456733/pexels-photo-1456733.jpeg'
           , 139000
           , 210
            )
          , (47
           , 'P047'
           , 15
           , '러닝 기능성 양말 3족'
           , 'https://images.pexels.com/photos/18368126/pexels-photo-18368126.jpeg'
           , 19000
           , 400
            )
          , (48
           , 'P048'
           , 15
           , '경량 러닝 바람막이'
           , 'https://images.pexels.com/photos/7026516/pexels-photo-7026516.jpeg'
           , 89000
           , 95
            )
          , (49
           , 'P049'
           , 5
           , '쌀명당 26년 햅쌀 10kg'
           , NULL
           , 45900
           , 240
            )
          , (50
           , 'P050'
           , 11
           , '커버 글로우 쿠션'
           , 'https://images.pexels.com/photos/17679435/pexels-photo-17679435.jpeg'
           , 32000
           , 400
            )
          , (51
           , 'P051'
           , 11
           , '쿠션 리필 2입'
           , 'https://images.pexels.com/photos/16212410/pexels-photo-16212410.jpeg'
           , 24000
           , 300
            )
          , (52
           , 'P052'
           , 15
           , '램스울 크루넥 니트'
           , 'https://images.pexels.com/photos/14641437/pexels-photo-14641437.jpeg'
           , 59000
           , 300
            )
          , (53
           , 'P053'
           , 15
           , '케이블 카디건'
           , 'https://images.pexels.com/photos/5603269/pexels-photo-5603269.jpeg'
           , 69000
           , 200
            )
          , (54
           , 'P054'
           , 4
           , '물걸레 로봇청소기'
           , 'https://images.pexels.com/photos/7641488/pexels-photo-7641488.jpeg'
           , 599000
           , 40
            )
          , (55
           , 'P055'
           , 4
           , '자동 먼지비움 스테이션'
           , 'https://images.pexels.com/photos/35147280/pexels-photo-35147280.jpeg'
           , 159000
           , 70
            )
          , (56
           , 'P056'
           , 5
           , 'IH 압력밥솥 6인용'
           , 'https://images.pexels.com/photos/36694553/pexels-photo-36694553.jpeg'
           , 249000
           , 60
            )
          , (57
           , 'P057'
           , 7
           , '오가닉 내복 3종 세트'
           , 'https://images.pexels.com/photos/3875082/pexels-photo-3875082.jpeg'
           , 49000
           , 200
            )
          , (58
           , 'P058'
           , 8
           , '휴양지 리조트 4박 패키지'
           , 'https://images.pexels.com/photos/2259226/pexels-photo-2259226.jpeg'
           , 1290000
           , 30
            )
          , (59
           , 'P059'
           , 9
           , '갈란드 전구 10m'
           , 'https://images.pexels.com/photos/15589677/pexels-photo-15589677.jpeg'
           , 19000
           , 300
            )
          , (60
           , 'P060'
           , 10
           , '콘서트 R석 1매'
           , 'https://images.pexels.com/photos/4218027/pexels-photo-4218027.jpeg'
           , 154000
           , 80
            )
          , (61
           , 'P061'
           , 12
           , '스페셜티 원두 4종 샘플러'
           , 'https://images.pexels.com/photos/16682442/pexels-photo-16682442.jpeg'
           , 32000
           , 250
            )
          , (62
           , 'P062'
           , 1
           , '워터리 선에센스 1+1'
           , 'https://images.pexels.com/photos/16378487/pexels-photo-16378487.jpeg'
           , 26000
           , 500
            )
          , (63
           , 'P063'
           , 13
           , '원목 캣타워 숨숨집'
           , 'https://images.pexels.com/photos/10292640/pexels-photo-10292640.jpeg'
           , 89000
           , 50
            );

INSERT INTO broadcast_products (broadcast_id
                              , product_id
                              , display_order
                               )
VALUES      (115
           , 1
           , 0
            )
          , (116
           , 2
           , 0
            )
          , (116
           , 3
           , 1
            )
          , (117
           , 4
           , 0
            )
          , (117
           , 5
           , 1
            )
          , (117
           , 6
           , 2
            )
          , (101
           , 7
           , 0
            )
          , (101
           , 8
           , 1
            )
          , (101
           , 9
           , 2
            )
          , (102
           , 10
           , 0
            )
          , (102
           , 11
           , 1
            )
          , (102
           , 12
           , 2
            )
          , (103
           , 13
           , 0
            )
          , (103
           , 14
           , 1
            )
          , (103
           , 15
           , 2
            )
          , (104
           , 16
           , 0
            )
          , (104
           , 17
           , 1
            )
          , (104
           , 18
           , 2
            )
          , (105
           , 19
           , 0
            )
          , (105
           , 20
           , 1
            )
          , (105
           , 21
           , 2
            )
          , (106
           , 22
           , 0
            )
          , (106
           , 23
           , 1
            )
          , (106
           , 24
           , 2
            )
          , (107
           , 25
           , 0
            )
          , (107
           , 26
           , 1
            )
          , (107
           , 27
           , 2
            )
          , (108
           , 28
           , 0
            )
          , (108
           , 29
           , 1
            )
          , (108
           , 30
           , 2
            )
          , (109
           , 31
           , 0
            )
          , (109
           , 32
           , 1
            )
          , (109
           , 33
           , 2
            )
          , (110
           , 34
           , 0
            )
          , (110
           , 35
           , 1
            )
          , (110
           , 36
           , 2
            )
          , (111
           , 37
           , 0
            )
          , (111
           , 38
           , 1
            )
          , (111
           , 39
           , 2
            )
          , (112
           , 40
           , 0
            )
          , (112
           , 41
           , 1
            )
          , (112
           , 42
           , 2
            )
          , (113
           , 43
           , 0
            )
          , (113
           , 44
           , 1
            )
          , (113
           , 45
           , 2
            )
          , (114
           , 46
           , 0
            )
          , (114
           , 47
           , 1
            )
          , (114
           , 48
           , 2
            )
          , (301
           , 7
           , 0
            )
          , (302
           , 10
           , 0
            )
          , (303
           , 13
           , 0
            )
          , (304
           , 16
           , 0
            )
          , (305
           , 19
           , 0
            )
          , (306
           , 26
           , 0
            )
          , (307
           , 28
           , 0
            )
          , (308
           , 31
           , 0
            )
          , (309
           , 42
           , 0
            )
          , (310
           , 46
           , 0
            )
          , (311
           , 37
           , 0
            )
          , (312
           , 43
           , 0
            )
          , (402
           , 1
           , 0
            )
          , (413
           , 2
           , 0
            )
          , (413
           , 3
           , 1
            )
          , (414
           , 4
           , 0
            )
          , (414
           , 5
           , 1
            )
          , (414
           , 6
           , 2
            )
          , (415
           , 49
           , 0
            )
          , (401
           , 50
           , 0
            )
          , (401
           , 51
           , 1
            )
          , (403
           , 52
           , 0
            )
          , (403
           , 53
           , 1
            )
          , (404
           , 54
           , 0
            )
          , (404
           , 55
           , 1
            )
          , (405
           , 56
           , 0
            )
          , (406
           , 57
           , 0
            )
          , (407
           , 58
           , 0
            )
          , (408
           , 33
           , 0
            )
          , (408
           , 59
           , 1
            )
          , (409
           , 60
           , 0
            )
          , (410
           , 61
           , 0
            )
          , (411
           , 62
           , 0
            )
          , (412
           , 63
           , 0
            );

INSERT INTO popular_keywords (keyword
                            , display_order
                             )
VALUES      ('수분크림'
           , 0
            )
          , ('감귤'
           , 1
            )
          , ('롱패딩'
           , 2
            )
          , ('무선이어폰'
           , 3
            )
          , ('한우'
           , 4
            )
          , ('원목 장난감'
           , 5
            )
          , ('료칸'
           , 6
            )
          , ('러닝화'
           , 7
            );

COMMIT;
