import { connectChat } from '../features/chat/api/chatSocket.js';
import marketProduce from '../features/live/assets/product-demo/market-produce.jpg';
import mealKit from '../features/live/assets/product-demo/meal-kit.jpg';
import kitchenShow from '../features/live/assets/product-demo/kitchen-show.jpg';
import demoData from '../features/live/data/demoBroadcasts.js';

/* =========================================================
 * Enshora – 라이브 커머스 화면 (Vanilla JS)
 *
 * 화면   : Enshora 홈 / DB 상품 검색 / 방송 시청(/live/{방송 번호})
 * 기능   : 홈 템플릿 캐러셀·목록, DB 상품 조회, 계정 API 연결
 * ========================================================= */
(() => {
  'use strict';

  const D = demoData;
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));

  /* ---------------- 아이콘 ---------------- */
  const svg = (d, { fill = false, sw = 2 } = {}) => fill
    ? `<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">${d}</svg>`
    : `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const ICONS = {
    search: svg('<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>'),
    bell: svg('<path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>'),
    bag: svg('<path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z"/><path d="M3 6h18"/><path d="M16 10a4 4 0 0 1-8 0"/>'),
    heart: svg('<path d="M12 21s-7.4-4.5-9.5-9C1 8.7 2.8 4.5 6.7 4.5c2.2 0 3.6 1.2 5.3 3.2 1.7-2 3.1-3.2 5.3-3.2 3.9 0 5.7 4.2 4.2 7.5-2.1 4.5-9.5 9-9.5 9Z"/>', { fill: true }),
    share: svg('<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/>'),
    eye: svg('<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>', { sw: 2.2 }),
    play: svg('<path d="M7 4.5v15a1 1 0 0 0 1.5.86l12.5-7.5a1 1 0 0 0 0-1.72L8.5 3.64A1 1 0 0 0 7 4.5Z"/>', { fill: true }),
    chevL: svg('<path d="m15 18-6-6 6-6"/>', { sw: 2.2 }),
    chevR: svg('<path d="m9 18 6-6-6-6"/>', { sw: 2.2 }),
    chevU: svg('<path d="m18 15-6-6-6 6"/>', { sw: 2.2 }),
    chevD: svg('<path d="m6 9 6 6 6-6"/>', { sw: 2.2 }),
    close: svg('<path d="M18 6 6 18M6 6l12 12"/>', { sw: 2.2 }),
    check: svg('<path d="M20 6 9 17l-5-5"/>', { sw: 2.6 }),
    download: svg('<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>'),
  };
  const icon = n => ICONS[n] || '';
  const HOST_SVG = '<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="30" r="15" fill="currentColor"/><path d="M14 100c0-30 15-52 36-52s36 22 36 52Z" fill="currentColor"/></svg>';

  /* ---------------- 유틸 ---------------- */
  const fmt = n => Number(n).toLocaleString('ko-KR');
  const compact = n => {
    if (n >= 1e8) return (n / 1e8).toFixed(1).replace(/\.0$/, '') + '억';
    if (n >= 1e4) return (n / 1e4).toFixed(n >= 1e5 ? 0 : 1).replace(/\.0$/, '') + '만';
    return fmt(n);
  };
  const sale = p => Math.round((p.price * (100 - p.discount)) / 100 / 10) * 10;
  const rand = (a, b) => Math.floor(Math.random() * (b - a + 1)) + a;
  const pick = arr => arr[Math.floor(Math.random() * arr.length)];
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const PRODUCT_DEMO_IMAGES = Object.freeze({
    tomatoes: marketProduce,
    herbs: marketProduce,
    pastaKit: mealKit,
    mushrooms: mealKit,
    skillet: kitchenShow,
  });
  const DEFAULT_PRODUCT_DEMO_IMAGE = PRODUCT_DEMO_IMAGES.tomatoes;
  const productDemoImage = productKey =>
    Object.prototype.hasOwnProperty.call(PRODUCT_DEMO_IMAGES, productKey)
      ? PRODUCT_DEMO_IMAGES[productKey]
      : DEFAULT_PRODUCT_DEMO_IMAGE;
  const pad = n => String(n).padStart(2, '0');
  const mmss = s => {
    s = Math.max(0, Math.floor(s));
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
    return h ? `${h}:${pad(m)}:${pad(sec)}` : `${m}:${pad(sec)}`;
  };
  // 이미지: 숫자면 Pexels 사진 ID, 그 외('images/a.jpg', 'https://...')는 그대로 사용
  const PEXELS = 'https://images.pexels.com/photos/';
  const imgUrl = (src, w, h) => /^\d+$/.test(String(src))
    ? `${PEXELS}${src}/pexels-photo-${src}.jpeg?auto=compress&cs=tinysrgb&fit=crop&w=${w}&h=${h}`
    : String(src);
  const DOW = ['일', '월', '화', '수', '목', '금', '토'];
  const midnight = d => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const dayDiff = ts => Math.round((midnight(new Date(ts)) - midnight(new Date())) / 864e5);
  const dayName = ts => {
    const k = dayDiff(ts), d = new Date(ts);
    if (k === 0) return '오늘';
    if (k === 1) return '내일';
    return `${d.getMonth() + 1}.${d.getDate()}(${DOW[d.getDay()]})`;
  };
  const hm = ts => { const d = new Date(ts); return `${pad(d.getHours())}:${pad(d.getMinutes())}`; };
  const ampm = ts => { const d = new Date(ts), h = d.getHours(); return `${h < 12 ? '오전' : '오후'} ${h % 12 || 12}:${pad(d.getMinutes())}`; };
  const startLabel = ts => {
    const min = Math.ceil((ts - Date.now()) / 60000);
    if (min <= 0) return '곧 시작';
    if (min < 60) return `${min}분 후 시작`;
    return `${dayName(ts)} ${hm(ts)}`;
  };
  const airedLabel = daysAgo => { const d = new Date(Date.now() - daysAgo * 864e5); return `${d.getMonth() + 1}.${d.getDate()}`; };

  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* 저장 불가 환경 무시 */ } },
  };

  /* ---------------- 상태 ---------------- */
  const state = {
    route: 'home',
    category: 'all',
    sort: 'popular',
    replayLimit: 10,
    alarms: new Set(store.get('lo.alarms', [])),
    follows: new Set(store.get('lo.follows', [])),
    coupons: new Set(store.get('lo.coupons', [])),
    cart: store.get('lo.cart', []), // [{ key, itemId, idx, qty }]
  };
  let productRequestController = null;
  const persist = () => {
    store.set('lo.alarms', [...state.alarms]);
    store.set('lo.follows', [...state.follows]);
    store.set('lo.coupons', [...state.coupons]);
    store.set('lo.cart', state.cart);
  };

  /* ---------------- 데이터 준비 ---------------- */
  // 예고 방송 시간: 현재 시각 다음 정각부터 순서대로 배정 (00~09시는 건너뜀)
  (() => {
    const t = new Date();
    t.setMinutes(0, 0, 0);
    t.setHours(t.getHours() + 1);
    D.SCHEDULE.forEach((it, i) => {
      while (t.getHours() < 10) t.setHours(t.getHours() + 1);
      it.startAt = t.getTime();
      t.setMinutes(t.getMinutes() + (i % 3 === 2 ? 90 : 60));
    });
  })();

  const ITEMS = new Map();
  const reg = (arr, type) => arr.forEach(x => { x.type = type; ITEMS.set(x.id, x); });
  reg(D.LIVES, 'live');
  reg(D.SCHEDULE, 'upcoming');
  reg(D.CLIPS, 'clip');
  reg(D.REPLAYS, 'replay');
  D.REPLAYS.forEach(r => { r.aired = airedLabel(r.daysAgo); });

  const ch = it => D.CHANNELS[it.channel];
  const catName = id => (D.CATEGORIES.find(c => c.id === id) || {}).name || '';
  const filterCat = list => (state.category === 'all' ? list : list.filter(x => x.category === state.category));
  const sortedLives = () => [...D.LIVES].sort((a, b) => (state.sort === 'latest' ? a.startedMin - b.startedMin : b.viewers - a.viewers));

  /* ---------------- 공통 템플릿 ---------------- */
  // size: 썸네일 요청 크기 (9:16). 카드 480, 히어로 600, 플레이어 720, 검색 120
  function media(it, { play = false, size = 480 } = {}) {
    const h = Math.round(size * 16 / 9);
    const cover = it.cover ? imgUrl(it.cover, size, h) : '';
    const isReplay = it.type === 'replay';
    if (it.video && (play || !isReplay)) {
      return `<video class="media media--video" src="${esc(it.video)}" ${cover ? `poster="${esc(cover)}"` : ''} muted ${isReplay ? '' : 'loop'} playsinline preload="metadata" ${play ? 'autoplay' : ''}></video>`;
    }
    return `<div class="media${cover ? ' media--photo' : ''}${play ? ' is-playing' : ''}" style="--c1:${it.theme[0]};--c2:${it.theme[1]}" aria-hidden="true">
      ${cover ? `<img class="media__img" src="${esc(cover)}" alt="" loading="lazy" decoding="async">` : ''}
      <span class="media__blob media__blob--1"></span><span class="media__blob media__blob--2"></span>
      <span class="media__host">${HOST_SVG}</span>
      <span class="media__emoji">${it.emoji}</span><span class="media__shine"></span>
    </div>`;
  }
  // 상품 썸네일 (사진이 없거나 못 불러오면 이모지)
  const thumb = (p, size = 160) => p.img
    ? `<img class="pimg" src="${esc(imgUrl(p.img, size, size))}" alt="" loading="lazy" decoding="async" data-emoji="${p.emoji}">`
    : p.emoji;
  const avatar = (c, size = '') => `<span class="avatar ${size}" style="--ac:${c.color}">${c.avatar}</span>`;
  const chLine = it => `<p class="card__ch">${avatar(ch(it))}<span>${esc(ch(it).name)}</span></p>`;
  const prodMini = p => `<div class="pmini"><span class="pmini__thumb">${thumb(p, 120)}</span><div class="pmini__info"><p class="pmini__name">${esc(p.name)}</p><p class="pmini__price"><em>${p.discount}%</em><b>${fmt(sale(p))}원</b></p></div></div>`;
  const viewersBadge = it => `<span class="badge-dim">${icon('eye')}<b data-viewers="${it.id}">${compact(it.viewers)}</b></span>`;
  const empty = (msg = '조건에 맞는 방송이 없어요') => `<div class="empty"><div class="empty__icon">📺</div><p>${msg}</p><span>다른 카테고리를 선택해 보세요</span></div>`;

  const liveCard = it => `
    <article class="card card--live" data-open="${it.id}" tabindex="0" aria-label="${esc(it.title)}">
      <div class="card__thumb">${media(it)}
        <div class="card__badges"><span class="badge-live">LIVE</span>${viewersBadge(it)}</div>
        ${it.tags ? `<div class="card__tags">${it.tags.map(t => `<span>${esc(t)}</span>`).join('')}</div>` : ''}
      </div>
      <div class="card__body">${chLine(it)}<h3 class="card__title">${esc(it.title)}</h3>${prodMini(it.products[0])}</div>
    </article>`;

  const replayCard = it => `
    <article class="card card--replay" data-open="${it.id}" tabindex="0" aria-label="${esc(it.title)}">
      <div class="card__thumb">${media(it)}
        <div class="card__badges"><span class="badge-dim">다시보기</span></div>
        <span class="card__views">${icon('play')}${compact(it.views)}</span><span class="card__dur">${mmss(it.sec)}</span>
      </div>
      <div class="card__body">${chLine(it)}<h3 class="card__title">${esc(it.title)}</h3><p class="card__sub">${it.aired} 방송</p>${prodMini(it.products[0])}</div>
    </article>`;

  const clipCard = it => `
    <article class="card card--clip" data-open="${it.id}" tabindex="0" aria-label="${esc(it.title)}">
      <div class="card__thumb">${media(it)}
        <span class="card__views">${icon('play')}${compact(it.views)}</span><span class="card__dur">${mmss(it.sec)}</span>
      </div>
      <div class="card__body"><h3 class="card__title">${esc(it.title)}</h3>${chLine(it)}</div>
    </article>`;

  const alarmBtn = (id, cls = '') => {
    const on = state.alarms.has(id);
    return `<button class="btn-alarm ${cls} ${on ? 'is-on' : ''}" data-alarm="${id}" aria-pressed="${on}">${icon('bell')}<span>${on ? '알림 신청 완료' : '알림받기'}</span></button>`;
  };

  const upcomingCard = it => `
    <article class="card card--live" data-open="${it.id}" tabindex="0" aria-label="${esc(it.title)}">
      <div class="card__thumb">${media(it)}
        <div class="card__badges"><span class="badge-brand">예고</span></div>
        <span class="card__when" data-starts="${it.startAt}">${startLabel(it.startAt)}</span>
      </div>
      <div class="card__body">${chLine(it)}<h3 class="card__title">${esc(it.title)}</h3>${alarmBtn(it.id)}</div>
    </article>`;

  const schedCard = (it, wide = false) => `
    <article class="sched ${wide ? 'sched--wide' : ''}">
      <div class="sched__thumb" data-open="${it.id}">${media(it)}<span class="sched__when" data-starts="${it.startAt}">${startLabel(it.startAt)}</span></div>
      <div class="sched__body">
        <p class="sched__time">${dayName(it.startAt)} ${ampm(it.startAt)}</p>
        ${chLine(it)}
        <h3 class="sched__title" data-open="${it.id}">${esc(it.title)}</h3>
        <ul class="sched__benefits">${it.benefits.map(b => `<li>${esc(b)}</li>`).join('')}</ul>
        ${wide ? prodMini(it.products[0]) : ''}
        ${alarmBtn(it.id)}
      </div>
    </article>`;

  const couponCard = c => {
    const own = state.coupons.has(c.id);
    return `<div class="coupon ${own ? 'is-owned' : ''}" style="--c1:${c.theme[0]};--c2:${c.theme[1]}">
      <p class="coupon__title">${esc(c.title)}</p><p class="coupon__amount">${esc(c.amount)}</p><p class="coupon__desc">${esc(c.desc)}</p>
      <button class="coupon__btn" data-coupon="${c.id}">${own ? `${icon('check')}받기 완료` : `${icon('download')}쿠폰 받기`}</button>
    </div>`;
  };

  const chipBar = () => `<div class="chips" role="tablist" aria-label="카테고리">${D.CATEGORIES.map(c =>
    `<button class="chip ${state.category === c.id ? 'is-active' : ''}" data-cat="${c.id}" role="tab" aria-selected="${state.category === c.id}"><span>${c.icon}</span>${c.name}</button>`).join('')}</div>`;

  const head = (title, href, extra = '', desc = '') => `
    <div class="section__head">
      <div><h2>${title}${extra}</h2>${desc ? `<p>${desc}</p>` : ''}</div>
      ${href ? `<a href="${href}" class="more">전체보기${icon('chevR')}</a>` : ''}
    </div>`;

  const row = (list, kind, top) => `
    <div class="row row--${kind}" style="--arrow-top:${top}px">
      <button class="row__arrow row__arrow--prev" data-row="-1" aria-label="이전">${icon('chevL')}</button>
      <div class="row__track" data-list="${list}" data-ctx></div>
      <button class="row__arrow row__arrow--next" data-row="1" aria-label="다음">${icon('chevR')}</button>
    </div>`;

  /* ---------------- 리스트 (카테고리/정렬 변경 시 이 부분만 다시 그림) ---------------- */
  const LISTS = {
    'live-row': () => filterCat(sortedLives()).map(liveCard).join('') || empty('지금 이 카테고리의 라이브가 없어요'),
    'replay': () => {
      const arr = filterCat(D.REPLAYS);
      const more = $('#replayMore');
      if (more) more.hidden = arr.length <= state.replayLimit;
      return arr.slice(0, state.replayLimit).map(replayCard).join('') || empty();
    },
    'sched-row': () => D.SCHEDULE.slice(0, 8).map(x => schedCard(x)).join(''),
    'clip-row': () => D.CLIPS.map(clipCard).join(''),
  };

  function refreshLists() {
    $$('[data-cat]').forEach(b => {
      const on = b.dataset.cat === state.category;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-selected', on);
    });
    $$('[data-list]').forEach(el => {
      const fn = LISTS[el.dataset.list];
      if (fn) { el.innerHTML = fn(); el.scrollLeft = 0; }
    });
    bindVideoHover();
    updateRows();
  }

  /* ---------------- 화면(View) ---------------- */
  function heroHTML() {
    const items = D.LIVES.filter(x => x.featured);
    return `
    <section class="hero" id="hero">
      <div class="hero__bg"></div>
      <div class="hero__inner container">
        <div class="hero__copy">
          <p class="hero__eyebrow"><span class="live-dot"></span>지금 가장 핫한 라이브</p>
          <div id="heroDyn">
            <h1 class="hero__title" id="heroTitle"></h1>
            <p class="hero__ch" id="heroCh"></p>
            <div class="hero__prod" id="heroProd"></div>
          </div>
          <button class="btn-primary" data-action="hero-open">${icon('play')}라이브 보러가기</button>
          <div class="hero__ctrl">
            <button data-action="hero-prev" aria-label="이전 라이브">${icon('chevL')}</button>
            <span class="hero__count" id="heroCount"></span>
            <button data-action="hero-next" aria-label="다음 라이브">${icon('chevR')}</button>
            <span class="hero__timer"><i id="heroTimer"></i></span>
          </div>
        </div>
        <div class="hero__stage" id="heroStage">
          ${items.map((it, i) => `
            <div class="hcard" data-hidx="${i}" tabindex="0" role="button" aria-label="${esc(it.title)}">
              ${media(it, { size: 600 })}
              <div class="hcard__top"><span class="badge-live">LIVE</span>${viewersBadge(it)}</div>
              <span class="hcard__play">${icon('play')}</span>
            </div>`).join('')}
        </div>
      </div>
    </section>`;
  }

  const VIEWS = {
    home: () => `
      ${heroHTML()}
      <section class="section container">
        ${head('Enshora 상품', null, '', '백엔드 DB에서 불러온 상품')}
        <div id="dbHomeProducts" class="db-product-grid" aria-live="polite"><p class="db-product-state">상품을 불러오는 중이에요.</p></div>
      </section>
      <section class="section container">
        ${head('지금 라이브 중', null, ' <span class="live-dot"></span>')}
        ${chipBar()}
        ${row('live-row', 'live', 202)}
      </section>
      <section class="section container">
        ${head('라이브 혜택', null, '', '라이브에서만 쓸 수 있는 쿠폰을 먼저 받아두세요')}
        <div class="coupons">${D.COUPONS.map(couponCard).join('')}</div>
      </section>
      <section class="section section--soft">
        <div class="container">
          ${head('라이브 예고', null, '', '알림을 신청하면 방송 시작 전에 알려드려요')}
          ${row('sched-row', 'sched', 103)}
        </div>
      </section>
      <section class="section container">
        ${head('숏클립', null, '', '짧게 보고 바로 쇼핑하세요')}
        ${row('clip-row', 'clip', 160)}
      </section>
      <section class="section container">
        ${head('다시보기', null, '', '놓친 라이브도 혜택 그대로')}
        <div class="grid" data-list="replay" data-ctx></div>
        <div class="more-wrap"><button class="btn-more" id="replayMore" data-action="replay-more">더보기${icon('chevD')}</button></div>
      </section>`,

    search: params => {
      const q = (params.get('q') || '').trim();
      return `
      <section class="page container">
        <div class="page__head"><div><h1>${q ? `‘${esc(q)}’ 검색 결과` : '상품·방송 검색'}</h1></div></div>
        <section class="db-search-section" aria-labelledby="dbSearchTitle">
          <div class="section__head section__head--sub"><div><h2 id="dbSearchTitle">상품 검색 결과 <span id="dbSearchCount" style="color:var(--text-3);font-weight:600">0개</span></h2><p>Enshora 상품 DB에서 찾은 결과</p></div></div>
          <div id="dbSearchProducts" class="db-product-grid" aria-live="polite"><p class="db-product-state">상품을 검색하고 있어요.</p></div>
        </section>
        <section class="db-search-section" aria-labelledby="dbBroadcastSearchTitle">
          <div class="section__head section__head--sub"><h2 id="dbBroadcastSearchTitle">라이브·다시보기 검색 결과</h2></div>
          <div id="dbSearchBroadcasts" class="db-product-grid" aria-live="polite"></div>
          <button id="dbBroadcastMore" class="btn-more" type="button" hidden>방송 더 보기</button>
        </section>
      </section>`;
    },
  };

  /* ---------------- 라우터 ---------------- */
  const app = $('#app');
  function route() {
    productRequestController?.abort();
    const legacySearch = location.hash.match(/^#\/?search(?=\?|$)(.*)$/);
    if (location.pathname === '/') {
      if (legacySearch) {
        history.replaceState(null, '', '/search' + legacySearch[1]);
      } else if (/^#\/?(?:home)?$/.test(location.hash) || location.href.endsWith('#')) {
        history.replaceState(null, '', '/' + location.search);
      }
    }
    const params = new URLSearchParams(location.search);
    state.route = location.pathname === '/search' ? 'search' : 'home';
    $('#searchInput').value = state.route === 'search' ? (params.get('q') || '').trim() : '';
    app.innerHTML = VIEWS[state.route](params);
    $$('.gnb a').forEach(a => a.classList.toggle('is-active', a.dataset.route === state.route));
    $('#header').classList.remove('is-search');
    hideSearchPanel();
    refreshLists();
    initHero();
    bindRows();
    if (state.route === 'home') {
      void loadDbProductCards('dbHomeProducts', '/api/products?limit=10');
    } else if (state.route === 'search') {
      const query = (params.get('q') || '').trim();
      if (query) {
        void loadDbProductCards(
          'dbSearchProducts',
          `/api/products/search?q=${encodeURIComponent(query)}&limit=20`,
          'dbSearchCount',
        );
        void loadDbBroadcastCards(query, productRequestController.signal);
      } else {
        $('#dbSearchProducts').innerHTML = '<p class="db-product-state">검색어를 입력해 주세요.</p>';
      }
    }
    window.scrollTo(0, 0);
  }

  async function loadDbBroadcastCards(query, signal, afterId = null) {
    const container = $('#dbSearchBroadcasts');
    const more = $('#dbBroadcastMore');
    const params = new URLSearchParams({ q: query });
    if (afterId !== null) params.set('after_id', String(afterId));
    more.disabled = true;
    if (afterId === null) container.textContent = '방송을 검색하고 있어요.';

    try {
      const response = await fetch(`/api/live/broadcasts/search?${params}`, { signal });
      const page = await response.json();
      if (!response.ok || !Array.isArray(page.items)) throw new Error('방송 검색 실패');
      if (signal.aborted || !container.isConnected) return;
      if (afterId === null) container.replaceChildren();
      container.insertAdjacentHTML('beforeend', page.items.length ? page.items.map(video => `
        <article class="db-product-card">
          <span class="db-product-card__label">${video.playback_type === 'live' ? '라이브' : '다시보기'}</span>
          <h3>${esc(video.video_title)}</h3>
          ${video.broadcast_title !== video.video_title ? `<p>${esc(video.broadcast_title)}</p>` : ''}
        </article>`).join('') : '<p class="db-product-state">조건에 맞는 방송이 없어요.</p>');
      more.hidden = page.next_after_id === null;
      more.onclick = () => void loadDbBroadcastCards(query, signal, page.next_after_id);
    } catch {
      if (signal.aborted || !container.isConnected) return;
      if (afterId === null) container.textContent = '방송을 불러오지 못했어요.';
      more.hidden = false;
      more.onclick = () => void loadDbBroadcastCards(query, signal, afterId);
    } finally {
      if (!signal.aborted) more.disabled = false;
    }
  }

  async function loadDbProductCards(containerId, url, countId = null) {
    const container = document.getElementById(containerId);
    if (!container) return;
    const controller = new AbortController();
    productRequestController = controller;
    container.innerHTML = '<p class="db-product-state">상품을 불러오는 중이에요.</p>';
    if (countId) document.getElementById(countId).textContent = '조회 중';

    try {
      const response = await fetch(url, { cache: 'no-store', signal: controller.signal });
      const result = await response.json().catch(() => null);
      if (!response.ok || !Array.isArray(result?.items)) {
        throw new Error('상품 정보를 불러오지 못했어요. 백엔드와 DB 실행 상태를 확인해 주세요.');
      }
      if (controller.signal.aborted || !container.isConnected) return;
      if (countId) {
        document.getElementById(countId).textContent = `${result.total_count.toLocaleString('ko-KR')}개`;
      }
      container.innerHTML = result.items.length
        ? result.items.map(product => {
          const imagePath = productDemoImage(product.product_key);
          return `
            <article class="db-product-card">
              <div class="db-product-card__media">
                <img
                  class="db-product-card__image"
                  src="${esc(imagePath)}"
                  alt="${esc(product.name)} 예시 이미지"
                  loading="lazy"
                  decoding="async"
                >
                <span class="db-product-card__image-badge">데모 이미지</span>
              </div>
              <span class="db-product-card__label">Enshora 상품</span>
              <h3>${esc(product.name)}</h3>
              <p class="db-product-card__price">${fmt(product.price)}원</p>
              <p class="db-product-card__meta">상품 ${esc(product.product_key)} · 방송 ${esc(product.broadcast_key)}</p>
            </article>`;
        }).join('')
        : '<p class="db-product-state">조건에 맞는 상품이 없어요.</p>';
    } catch (error) {
      if (controller.signal.aborted || !container.isConnected) return;
      if (countId) document.getElementById(countId).textContent = '조회 실패';
      container.innerHTML = `<p class="db-product-state">${esc(error instanceof Error ? error.message : '상품 정보를 불러오지 못했어요.')}</p>`;
    }
  }

  /* ---------------- 히어로 캐러셀 ---------------- */
  const hero = { idx: 0, items: [], cards: [] };
  function initHero() {
    const root = $('#hero');
    if (!root) return;
    hero.items = D.LIVES.filter(x => x.featured);
    hero.cards = $$('.hcard', root);
    $('#heroTimer').addEventListener('animationend', () => goHero(hero.idx + 1));
    goHero(0, true);
  }
  function goHero(i, instant = false) {
    const root = $('#hero');
    const n = hero.items.length;
    if (!root || !n) return;
    hero.idx = (i + n) % n;
    const it = hero.items[hero.idx], c = ch(it);
    root.style.setProperty('--c1', it.theme[0]);
    root.style.setProperty('--c2', it.theme[1]);
    layoutHero();
    $('#heroTitle').textContent = it.title;
    $('#heroCh').innerHTML = `${avatar(c)}<b>${esc(c.name)}</b><span class="sep"></span><span>${icon('eye')}<b data-viewers="${it.id}">${compact(it.viewers)}</b>명 시청 중</span>`;
    $('#heroProd').innerHTML = prodMini(it.products[0]);
    $('#heroCount').innerHTML = `<b>${hero.idx + 1}</b> / ${n}`;
    if (!instant && $('#heroDyn').animate) {
      $('#heroDyn').animate([{ opacity: 0, transform: 'translateY(10px)' }, { opacity: 1, transform: 'none' }], { duration: 450, easing: 'ease-out' });
    }
    const tm = $('#heroTimer');
    tm.style.animation = 'none';
    void tm.offsetWidth; // 타이머 애니메이션 재시작
    tm.style.animation = '';
  }
  function layoutHero() {
    const n = hero.cards.length;
    if (!n || !hero.cards[0].isConnected) return;
    const W = hero.cards[0].offsetWidth || 290;
    const X = [0, W * 0.86, W * 1.58, W * 2.2, W * 2.75];
    const S = [1, 0.86, 0.74, 0.64, 0.56];
    hero.cards.forEach((el, i) => {
      const off = (i - hero.idx + n) % n;
      let x, s, o;
      if (off === n - 1 && n > 2) { x = -W * 0.35; s = 0.92; o = 0; } // 지나간 카드는 왼쪽으로 사라짐
      else if (off <= 3) { x = X[off]; s = S[off]; o = 1; }
      else { x = X[4]; s = S[4]; o = 0; }
      el.style.transform = `translate3d(${x}px, -50%, 0) scale(${s})`;
      el.style.opacity = o;
      el.style.zIndex = String(10 - off);
      el.style.filter = off === 0 ? 'none' : `brightness(${1 - Math.min(off, 3) * 0.1})`;
      el.style.pointerEvents = o ? '' : 'none';
      el.classList.toggle('is-active', off === 0);
      el.setAttribute('aria-hidden', o ? 'false' : 'true');
    });
  }

  /* ---------------- 가로 스크롤 줄 화살표 ---------------- */
  function updateRows() {
    $$('.row').forEach(r => {
      const t = $('.row__track', r);
      const [prev, next] = $$('.row__arrow', r);
      if (!t || !prev) return;
      prev.disabled = t.scrollLeft <= 4;
      next.disabled = t.scrollLeft + t.clientWidth >= t.scrollWidth - 4;
    });
  }
  function bindRows() {
    $$('.row__track').forEach(t => t.addEventListener('scroll', updateRows, { passive: true }));
    updateRows();
  }

  // 실제 영상(video 필드)이 있으면 카드에 마우스를 올릴 때만 미리보기 재생
  function bindVideoHover() {
    $$('.card video, .sched video').forEach(v => {
      const host = v.closest('.card, .sched');
      if (host.dataset.vbound) return;
      host.dataset.vbound = '1';
      host.addEventListener('mouseenter', () => v.play().catch(() => {}));
      host.addEventListener('mouseleave', () => { v.pause(); v.currentTime = 0; });
    });
  }

  /* ---------------- 토스트 ---------------- */
  let toastTimer;
  function toast(msg, action) {
    const el = $('#toast');
    el.innerHTML = `<span>${esc(msg)}</span>${action ? `<button data-action="${action.action}">${esc(action.label)}</button>` : ''}`;
    el.classList.add('is-show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('is-show'), 2400);
  }

  /* ---------------- 알림 · 팔로우 · 쿠폰 ---------------- */
  function syncAlarm(id) {
    const on = state.alarms.has(id);
    $$(`[data-alarm="${id}"]`).forEach(b => {
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-pressed', on);
      const s = $('span', b);
      if (s) s.textContent = on ? '알림 신청 완료' : '알림받기';
    });
  }
  function toggleAlarm(id) {
    if (!id) return;
    const it = ITEMS.get(id);
    if (state.alarms.has(id)) { state.alarms.delete(id); toast('알림 신청을 취소했어요'); }
    else { state.alarms.add(id); toast(`${dayName(it.startAt)} ${ampm(it.startAt)} 방송 시작 전에 알려드릴게요 ⏰`); }
    persist(); syncAlarm(id); updateBadges();
    const total = $('#alarmTotal');
    if (total) total.textContent = `${state.alarms.size}개`;
  }
  function claimCoupon(id) {
    if (state.coupons.has(id)) return toast('이미 받은 쿠폰이에요');
    state.coupons.add(id);
    persist();
    $$(`[data-coupon="${id}"]`).forEach(b => {
      b.innerHTML = `${icon('check')}받기 완료`;
      b.closest('.coupon, .mini-coupon')?.classList.add('is-owned');
    });
    toast('쿠폰을 받았어요 🎟️ 결제할 때 자동으로 적용돼요');
    if ($('#cart').classList.contains('is-open')) renderCart();
  }
  function syncFollow() {
    if (!P.item) return;
    const on = state.follows.has(P.item.channel);
    $$('[data-action="follow"]').forEach(b => {
      b.classList.toggle('is-on', on);
      b.textContent = on ? '팔로잉' : '+ 팔로우';
    });
  }
  function toggleFollow() {
    const id = P.item.channel, name = ch(P.item).name;
    if (state.follows.has(id)) { state.follows.delete(id); toast(`${name} 팔로우를 취소했어요`); }
    else { state.follows.add(id); toast(`${name} 채널을 팔로우했어요. 새 라이브를 알려드릴게요`); }
    persist(); syncFollow();
  }
  function updateBadges() {
    const a = $('#alarmCount'), c = $('#cartCount');
    const cartQty = state.cart.reduce((s, r) => s + r.qty, 0);
    if (a) { a.textContent = state.alarms.size; a.hidden = !state.alarms.size; }
    if (c) { c.textContent = cartQty > 99 ? '99+' : cartQty; c.hidden = !cartQty; }
  }

  /* ---------------- 장바구니 ---------------- */
  function addToCart(itemId, idx) {
    const key = `${itemId}:${idx}`;
    const r = state.cart.find(x => x.key === key);
    if (r) r.qty = Math.min(99, r.qty + 1);
    else state.cart.push({ key, itemId, idx, qty: 1 });
    persist(); updateBadges();
    toast('장바구니에 담았어요', { label: '보러가기', action: 'open-cart' });
    if ($('#cart').classList.contains('is-open')) renderCart();
  }
  function couponDiscount(subtotal) {
    const opts = [];
    if (state.coupons.has('cp1') && subtotal >= 30000) opts.push({ amount: 5000, name: '첫 구매 쿠폰' });
    if (state.coupons.has('cp4') && subtotal >= 50000) opts.push({ amount: Math.min(20000, Math.round(subtotal * 0.1 / 10) * 10), name: '장바구니 10%' });
    return opts.sort((a, b) => b.amount - a.amount)[0] || { amount: 0, name: '' };
  }
  function renderCart() {
    const body = $('#cartBody'), foot = $('#cartFoot');
    const rows = state.cart.map(r => {
      const it = ITEMS.get(r.itemId);
      return it && it.products[r.idx] ? { r, it, p: it.products[r.idx] } : null;
    }).filter(Boolean);
    if (!rows.length) {
      body.innerHTML = `<div class="empty"><div class="empty__icon">🛍️</div><p>장바구니가 비어 있어요</p><span>라이브에서 마음에 드는 상품을 담아보세요</span></div>`;
      foot.innerHTML = '';
      return;
    }
    body.innerHTML = rows.map(({ r, it, p }) => `
      <div class="citem">
        <span class="citem__thumb">${thumb(p, 160)}</span>
        <div class="citem__info">
          <p class="citem__ch">${esc(ch(it).name)}</p>
          <p class="citem__name">${esc(p.name)}</p>
          <p class="citem__price"><em>${p.discount}%</em><b>${fmt(sale(p) * r.qty)}원</b></p>
          <div class="qty"><button data-qty="${r.key}:-1" aria-label="수량 빼기">−</button><span>${r.qty}</span><button data-qty="${r.key}:1" aria-label="수량 더하기">+</button></div>
        </div>
        <button class="citem__del" data-remove="${r.key}" aria-label="삭제">${icon('close')}</button>
      </div>`).join('');
    const subtotal = rows.reduce((s, x) => s + sale(x.p) * x.r.qty, 0);
    const disc = couponDiscount(subtotal);
    const total = subtotal - disc.amount;
    foot.innerHTML = `
      <dl class="sum">
        <div><dt>상품금액</dt><dd>${fmt(subtotal)}원</dd></div>
        <div><dt>쿠폰할인${disc.name ? `<small>${disc.name}</small>` : ''}</dt><dd class="minus">-${fmt(disc.amount)}원</dd></div>
        <div><dt>배송비</dt><dd>무료</dd></div>
        <div class="sum__total"><dt>결제예정금액</dt><dd>${fmt(total)}원</dd></div>
      </dl>
      <button class="btn-order" data-action="checkout">${fmt(total)}원 주문하기</button>`;
  }
  function changeQty(spec) {
    const parts = spec.split(':');
    const delta = Number(parts.pop());
    const r = state.cart.find(x => x.key === parts.join(':'));
    if (!r) return;
    r.qty = Math.max(1, Math.min(99, r.qty + delta));
    persist(); updateBadges(); renderCart();
  }
  function removeCart(key) {
    state.cart = state.cart.filter(x => x.key !== key);
    persist(); updateBadges(); renderCart();
  }
  function openCart() {
    renderCart();
    const c = $('#cart');
    c.classList.add('is-open'); c.setAttribute('aria-hidden', 'false');
    document.body.classList.add('no-scroll');
  }
  function closeCart() {
    const c = $('#cart');
    c.classList.remove('is-open'); c.setAttribute('aria-hidden', 'true');
    if (!$('#player').classList.contains('is-open')) document.body.classList.remove('no-scroll');
  }

  /* ---------------- 검색 ---------------- */
  function renderSearchPanel() {
    const panel = $('#searchPanel'), q = $('#searchInput').value.trim();
    if (!q) {
      panel.innerHTML = `<p class="sp__label">인기 검색어</p><div class="sp__kw">${D.KEYWORDS.map(k => `<button type="button" data-kw="${esc(k)}">${esc(k)}</button>`).join('')}</div>`;
    } else {
      panel.innerHTML = `<p class="sp__label">상품·방송 검색</p><p class="sp__empty">Enter를 누르면 ‘${esc(q)}’ 검색 결과를 표시해요.</p>`;
    }
    panel.hidden = false;
  }
  function hideSearchPanel() { $('#searchPanel').hidden = true; }
  function goSearch(q) {
    q = (q ?? $('#searchInput').value).trim();
    if (!q) return;
    $('#searchInput').value = q;
    $('#searchInput').blur();
    const destination = `/search?q=${encodeURIComponent(q)}`;
    if (location.pathname + location.search + location.hash !== destination) {
      history.pushState(null, '', destination);
    }
    route();
  }

  /* =========================================================
   * 라이브 플레이어
   * ========================================================= */
  const player = $('#player'), stage = $('#stage'), stageMedia = $('#stageMedia');
  const chatList = $('#chatList'), chatInput = $('#chatInput'), hearts = $('#hearts');
  const panel = $('#panel'), sheetDim = $('.sheet-dim');
  const P = { list: [], idx: 0, item: null, t: {}, likes: new Map(), pos: 0 };
  const chatButton = $('#chatForm button[type="submit"]');
  let chat;
  const isDesktop = () => window.matchMedia('(min-width: 1024px)').matches;

  function stopTimers() {
    Object.values(P.t).forEach(id => { clearTimeout(id); clearInterval(id); });
    P.t = {};
  }

  function openBroadcast(id) {
    const it = ITEMS.get(id);
    if (it) location.assign(`/live/${it.routeId}`);
  }

  function renderBroadcast(routeId) {
    const it = D.BROADCASTS.get(routeId);
    if (!it) {
      $('#header').hidden = true;
      app.innerHTML = `<div class="container page"><h1>방송을 찾을 수 없어요</h1>
        <a href="/">Enshora 홈으로</a></div>`;
      return;
    }
    document.title = `${it.title} | Enshora`;
    P.list = [...ITEMS.values()].filter(item => item.type === it.type).map(item => item.id);
    P.idx = P.list.indexOf(it.id);
    player.classList.add('is-open');
    player.setAttribute('aria-hidden', 'false');
    document.body.classList.add('no-scroll', 'player-open');
    load(it);
  }

  function closePlayer() {
    location.assign('/');
  }

  function go(delta) {
    const n = P.idx + delta;
    if (n < 0) return toast('첫 번째 방송이에요');
    if (n >= P.list.length) return toast('마지막 방송이에요');
    openBroadcast(P.list[n]);
  }

  const BADGE = { live: ['LIVE', 'badge-live'], replay: ['다시보기', 'badge-gray'], clip: ['숏클립', 'badge-gray'], upcoming: ['예고', 'badge-brand'] };
  const PLACEHOLDER = { live: '채팅을 입력해주세요', replay: '다시보기에서는 채팅을 할 수 없어요', clip: '숏클립에서는 채팅을 할 수 없어요', upcoming: '방송이 시작되면 채팅할 수 있어요' };

  function load(it) {
    stopTimers();
    P.item = it;
    const c = ch(it);
    stage.dataset.type = it.type;
    $('#playerBg').style.setProperty('--c1', it.theme[0]);
    $('#playerBg').style.setProperty('--c2', it.theme[1]);

    stageMedia.innerHTML = media(it, { play: true, size: 720 });
    const v = $('video', stageMedia);
    if (v) v.play().catch(() => {});
    P.video = it.type === 'replay' ? v : null;

    $('#stAvatar').innerHTML = avatar(c, 'avatar--lg');
    $('#stChannel').textContent = c.name;
    $('#stFollowers').textContent = `팔로워 ${compact(c.followers)}`;
    syncFollow();
    const [bt, bc] = BADGE[it.type];
    const badge = $('#stBadge');
    badge.textContent = bt; badge.className = bc;
    updateMeta();
    $('#stTitle').textContent = it.title;
    $('#stNotice').innerHTML = it.notice && (it.type === 'live' || it.type === 'upcoming') ? `<b>공지</b><span>${esc(it.notice)}</span>` : '';

    if (!P.likes.has(it.id)) P.likes.set(it.id, it.likes || rand(500, 6000));
    $('#stLikes').textContent = compact(P.likes.get(it.id));

    const p = it.products[0];
    $('#stPill').innerHTML = `
      <span class="product-pill__thumb">${thumb(p, 120)}</span>
      <span class="product-pill__info"><span class="product-pill__name">${esc(p.name)}</span><span class="product-pill__price"><em>${p.discount}%</em><b>${fmt(sale(p))}원</b></span></span>
      <span class="product-pill__more">${it.products.length > 1 ? `상품 ${it.products.length}개` : '구매하기'}${icon('chevR')}</span>`;
    $('#stProdCount').textContent = `상품 ${it.products.length}`;
    $('#pCount').textContent = it.products.length;
    setPanelTab('products');

    chatList.innerHTML = '';
    hearts.innerHTML = '';
    chatInput.value = '';
    setChatStatus(PLACEHOLDER[it.type], false);

    if (it.type === 'live') startChat(it.routeId);
    if (it.type === 'live') startHearts();
    if (P.video) startReplay(P.video);
    else if (it.type === 'replay' || it.type === 'clip') startProgress();
    if (it.type === 'upcoming') startCountdown();

    $('#navPrev').disabled = P.idx === 0;
    $('#navNext').disabled = P.idx >= P.list.length - 1;
  }

  function updateMeta() {
    const it = P.item;
    if (!it) return;
    const el = $('#stMeta');
    if (it.type === 'live') el.innerHTML = `${icon('eye')}${fmt(it.viewers)}명 시청 중`;
    else if (it.type === 'replay') el.innerHTML = `조회 ${compact(it.views)} · ${it.aired} 방송 · <span id="stTime">0:00</span>`;
    else if (it.type === 'clip') el.innerHTML = `${icon('play')}재생 ${compact(it.views)}`;
    else el.textContent = `${dayName(it.startAt)} ${ampm(it.startAt)} 시작`;
  }

  /* 채팅 */
  function setChatStatus(text, canSend) {
    chatInput.placeholder = text;
    chatInput.disabled = chatButton.disabled = !canSend;
  }

  function addChat(message) {
    const line = document.createElement('p');
    line.className = 'chat';
    const author = document.createElement('b');
    author.textContent = message.login_id;
    line.append(author, message.body);
    chatList.appendChild(line);
    while (chatList.children.length > 60) chatList.firstElementChild.remove();
    chatList.scrollTop = chatList.scrollHeight;
  }

  function startChat(broadcastKey) {
    chat = connectChat(broadcastKey, {
      onStatus: setChatStatus,
      onMessage: addChat,
    });
  }

  window.addEventListener('pagehide', () => chat?.close());
  window.addEventListener('pageshow', event => {
    if (event.persisted && P.item?.type === 'live') startChat(P.item.routeId);
  });

  /* 하트 */
  function spawnHeart(mine) {
    if (hearts.childElementCount > 36) return;
    const h = document.createElement('span');
    h.className = `heart-fly${mine ? ' is-mine' : ''}`;
    h.textContent = pick(['❤️', '💖', '💗', '💜', '🧡', '💛']);
    h.style.setProperty('--x', `${rand(-46, 30)}px`);
    h.style.setProperty('--r', `${rand(-30, 30)}deg`);
    h.style.setProperty('--d', `${rand(1800, 2800)}ms`);
    h.addEventListener('animationend', () => h.remove());
    hearts.appendChild(h);
  }
  function startHearts() {
    const loop = () => {
      spawnHeart(false);
      const id = P.item.id;
      P.likes.set(id, P.likes.get(id) + rand(1, 3));
      $('#stLikes').textContent = compact(P.likes.get(id));
      P.t.hearts = setTimeout(loop, rand(350, 1300));
    };
    P.t.hearts = setTimeout(loop, 500);
  }
  function like() {
    if (!P.item) return;
    const id = P.item.id;
    P.likes.set(id, P.likes.get(id) + 1);
    $('#stLikes').textContent = compact(P.likes.get(id));
    for (let i = 0; i < 3; i++) setTimeout(() => spawnHeart(true), i * 90);
    const b = $('#likeBtn');
    b.classList.remove('is-pop'); void b.offsetWidth; b.classList.add('is-pop');
  }

  function renderProgress(pos, total) {
    const bar = $('#stProgress');
    $('i', bar).style.width = `${(pos / total) * 100}%`;
    bar.setAttribute('aria-valuemax', Math.floor(total));
    bar.setAttribute('aria-valuenow', Math.floor(pos));
    bar.setAttribute('aria-valuetext', `${mmss(pos)} / ${mmss(total)}`);
    const tEl = $('#stTime');
    if (tEl) tEl.textContent = `${mmss(pos)} / ${mmss(total)}`;
  }

  /* 실제 영상이 있는 다시보기: 진행바와 버튼을 <video> 상태에 맞춘다 */
  function startReplay(v) {
    const it = P.item, audio = $('#streamAudio'), toggle = $('#replayToggle');
    const total = () => v.duration || it.sec;
    const render = () => renderProgress(v.currentTime, total());
    const syncToggle = () => { toggle.textContent = v.paused ? '재생' : '일시정지'; };
    const syncAudio = () => { audio.textContent = v.muted ? '소리 켜기' : '소리 끄기'; };

    P.seek = pos => { v.currentTime = Math.min(Math.max(0, pos), total()); render(); };
    ['loadedmetadata', 'timeupdate', 'seeking'].forEach(name => v.addEventListener(name, render));
    ['play', 'pause', 'ended'].forEach(name => v.addEventListener(name, syncToggle));
    v.addEventListener('volumechange', syncAudio);
    audio.onclick = () => { v.muted = !v.muted; };
    v.addEventListener('error', () => {
      P.video = P.seek = null;
      audio.hidden = toggle.hidden = true;
      stageMedia.innerHTML = media({ ...it, video: null }, { play: true, size: 720 });
      $('#stNotice').innerHTML = '<b>안내</b><span>다시보기 영상을 불러오지 못했어요.</span>';
    }, { once: true });

    audio.hidden = toggle.hidden = false;
    render(); syncToggle(); syncAudio();
  }
  function toggleReplay() {
    const v = P.video;
    if (!v) return;
    if (v.paused) v.play().catch(() => {});
    else v.pause();
  }

  /* 영상이 없는 다시보기/숏클립의 예시 진행바 */
  function startProgress() {
    const it = P.item, total = it.sec;
    P.pos = it.type === 'replay' ? Math.floor(total * 0.04) : 0;
    P.renderProgress = () => renderProgress(P.pos, total);
    P.seek = pos => { P.pos = Math.floor(pos); P.renderProgress(); };
    P.renderProgress();
    P.t.progress = setInterval(() => {
      P.pos += 1;
      if (P.pos >= total) {
        if (it.type === 'clip' && P.idx < P.list.length - 1) return go(1); // 숏클립은 끝나면 다음 클립으로
        P.pos = it.type === 'clip' ? 0 : total;
      }
      P.renderProgress();
    }, 1000);
  }

  /* 예고 카운트다운 */
  function startCountdown() {
    const it = P.item, el = $('#stCount');
    $('#stAlarm').dataset.alarm = it.id;
    syncAlarm(it.id);
    const tick = () => {
      const s = Math.max(0, Math.floor((it.startAt - Date.now()) / 1000));
      el.textContent = `${pad(Math.floor(s / 3600))}:${pad(Math.floor((s % 3600) / 60))}:${pad(s % 60)}`;
    };
    tick();
    P.t.count = setInterval(tick, 1000);
  }

  /* 우측(모바일은 바텀시트) 패널 */
  function setPanelTab(tab) {
    const it = P.item;
    if (!it) return;
    $$('[data-ptab]').forEach(b => b.classList.toggle('is-active', b.dataset.ptab === tab));
    const body = $('#panelBody');
    if (tab === 'products') {
      body.innerHTML = it.products.map((p, i) => `
        <div class="pitem">
          <span class="pitem__thumb">${i === 0 ? '<small>대표</small>' : ''}${thumb(p, 180)}</span>
          <div class="pitem__info">
            <p class="pitem__name">${esc(p.name)}</p>
            <p class="pitem__orig">${fmt(p.price)}원</p>
            <p class="pitem__price"><em>${p.discount}%</em><b>${fmt(sale(p))}원</b></p>
            <p class="pitem__meta">${p.stock && p.stock < 100 ? `<b>${p.stock}개 남음</b> · ` : ''}무료배송</p>
          </div>
          <button class="btn-buy" data-buy="${it.id}:${i}">${it.type === 'upcoming' ? '미리 담기' : '구매하기'}</button>
        </div>`).join('');
    } else if (tab === 'benefits') {
      const tags = it.benefits || it.tags || [];
      body.innerHTML = `
        ${tags.length ? `<div class="pblock"><h3>이 방송의 혜택</h3><div class="tags">${tags.map(t => `<span>${esc(t)}</span>`).join('')}</div></div>` : ''}
        <div class="pblock"><h3>라이브 쿠폰</h3><div class="mini-coupons">${D.COUPONS.map(cp => {
          const own = state.coupons.has(cp.id);
          return `<div class="mini-coupon ${own ? 'is-owned' : ''}" style="--c1:${cp.theme[0]};--c2:${cp.theme[1]}">
            <div><strong>${esc(cp.amount)}</strong><span>${esc(cp.title)} · ${esc(cp.desc)}</span></div>
            <button class="coupon__btn" data-coupon="${cp.id}">${own ? `${icon('check')}받기 완료` : `${icon('download')}받기`}</button></div>`;
        }).join('')}</div></div>`;
    } else {
      const c = ch(it), on = state.follows.has(it.channel);
      const when = { live: `${it.startedMin}분 전 시작`, replay: `${it.aired} 방송`, clip: `${mmss(it.sec)} 길이`, upcoming: `${dayName(it.startAt)} ${ampm(it.startAt)}` }[it.type];
      body.innerHTML = `
        <div class="pblock"><div class="chinfo">${avatar(c, 'avatar--lg')}<div><strong>${esc(c.name)}</strong><span>팔로워 ${compact(c.followers)}</span></div>
          <button class="btn-follow ${on ? 'is-on' : ''}" data-action="follow">${on ? '팔로잉' : '+ 팔로우'}</button></div></div>
        ${it.notice ? `<div class="pblock"><h3>📢 공지사항</h3><p>${esc(it.notice)}</p></div>` : ''}
        <div class="pblock"><h3>방송 정보</h3><dl class="info-list">
          <dt>카테고리</dt><dd>${catName(it.category)}</dd>
          <dt>방송 시간</dt><dd>${when}</dd>
          <dt>상품 수</dt><dd>${it.products.length}개</dd>
        </dl></div>`;
    }
    body.scrollTop = 0;
  }
  function togglePanel(force) {
    if (force !== false && isDesktop()) {
      setPanelTab('products');
      panel.classList.remove('is-flash'); void panel.offsetWidth; panel.classList.add('is-flash');
      return;
    }
    const open = typeof force === 'boolean' ? force : !panel.classList.contains('is-open');
    panel.classList.toggle('is-open', open);
    sheetDim.classList.toggle('is-open', open);
    if (open) setPanelTab('products');
  }

  function share() {
    const url = `${location.origin}/live/${P.item.routeId}`;
    const done = () => toast('방송 링크를 복사했어요. 친구에게 공유해 보세요!');
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(done, () => toast(url));
    else toast(url);
  }

  // 위/아래로 넘기기 (휠, 터치 스와이프)
  let wheelLock = 0;
  stage.addEventListener('wheel', e => {
    if (e.target.closest('#chatList')) return;
    e.preventDefault();
    const now = Date.now();
    if (now - wheelLock < 800 || Math.abs(e.deltaY) < 24) return;
    wheelLock = now;
    go(e.deltaY > 0 ? 1 : -1);
  }, { passive: false });
  let touchY = null, touchX = null;
  stage.addEventListener('touchstart', e => {
    if (e.target.closest('#chatList, .stage__bottom, .stage__actions, button, input')) { touchY = null; return; }
    touchY = e.touches[0].clientY; touchX = e.touches[0].clientX;
  }, { passive: true });
  stage.addEventListener('touchend', e => {
    if (touchY == null) return;
    const dy = e.changedTouches[0].clientY - touchY, dx = e.changedTouches[0].clientX - touchX;
    if (Math.abs(dy) > 60 && Math.abs(dy) > Math.abs(dx)) go(dy < 0 ? 1 : -1);
    touchY = null;
  });
  stage.addEventListener('dblclick', e => { if (!e.target.closest('button, input, form, #chatList')) like(); }); // 화면 더블탭 = 좋아요

  $('#chatForm').addEventListener('submit', e => {
    e.preventDefault();
    const text = chatInput.value.trim();
    if (text && chat?.send(text)) chatInput.value = '';
  });

  $('#stProgress').addEventListener('click', e => {
    if (!P.seek) return;
    const r = e.currentTarget.getBoundingClientRect();
    P.seek(((e.clientX - r.left) / r.width) * (P.video?.duration || P.item.sec));
  });

  /* ---------------- 이벤트 위임 ---------------- */
  const ACTIONS = {
    'close-player': closePlayer,
    'replay-toggle': toggleReplay,
    'prev-item': () => go(-1),
    'next-item': () => go(1),
    'like': like,
    'share': share,
    'follow': toggleFollow,
    'toggle-panel': () => togglePanel(),
    'close-panel': () => togglePanel(false),
    'open-cart': openCart,
    'close-cart': closeCart,
    'checkout': () => toast('데모 버전이라 실제 결제는 진행되지 않아요 🙂'),
    'login': () => { window.location.href = '/login.html'; },
    'logout': () => {
      sessionStorage.removeItem('enshora.auth');
      window.location.reload();
    },
    'hero-prev': () => goHero(hero.idx - 1),
    'hero-next': () => goHero(hero.idx + 1),
    'hero-open': () => openBroadcast(hero.items[hero.idx].id),
    'replay-more': () => { state.replayLimit += 10; refreshLists(); },
    'search-toggle': () => {
      const h = $('#header');
      h.classList.toggle('is-search');
      if (h.classList.contains('is-search')) { $('#searchInput').focus(); renderSearchPanel(); } else hideSearchPanel();
    },
  };

  function setLoggedInButton(loginId) {
    const loginButton = $('.btn-login');
    if (!loginButton) return;
    loginButton.textContent = loginId;
    loginButton.dataset.action = 'logout';
  }

  async function syncSessionWithApi() {
    let session;
    try {
      session = JSON.parse(sessionStorage.getItem('enshora.auth'));
    } catch {
      sessionStorage.removeItem('enshora.auth');
      return;
    }
    if (
      !session?.access_token
      || !session?.user?.login_id
      || !Number.isFinite(session.expires_at)
      || session.expires_at <= Date.now()
    ) {
      if (session) sessionStorage.removeItem('enshora.auth');
      return;
    }

    setLoggedInButton(session.user.login_id);
    try {
      const response = await fetch('/api/me', {
        headers: { Authorization: `Bearer ${session.access_token}` },
        cache: 'no-store',
      });
      if (!response.ok) {
        sessionStorage.removeItem('enshora.auth');
        const loginButton = $('.btn-login');
        if (loginButton) {
          loginButton.textContent = '로그인';
          loginButton.dataset.action = 'login';
        }
        return;
      }
      const user = await response.json();
      if (user?.login_id) {
        session.user = user;
        sessionStorage.setItem('enshora.auth', JSON.stringify(session));
        setLoggedInButton(user.login_id);
      }
    } catch {
      // API가 잠시 끊겨도 저장된 로그인 표시를 유지하고 다음 페이지 진입 때 다시 확인합니다.
    }
  }

  void syncSessionWithApi();

  document.addEventListener('click', e => {
    const t = e.target;
    let el;
    if (!t.closest('.search') && !t.closest('[data-action="search-toggle"]')) hideSearchPanel();

    if ((el = t.closest('[data-alarm]'))) return toggleAlarm(el.dataset.alarm);
    if ((el = t.closest('[data-buy]'))) { const [id, i] = el.dataset.buy.split(':'); return addToCart(id, Number(i)); }
    if ((el = t.closest('[data-coupon]'))) return claimCoupon(el.dataset.coupon);
    if ((el = t.closest('[data-cat]'))) { state.category = el.dataset.cat; state.replayLimit = 10; return refreshLists(); }
    if ((el = t.closest('[data-row]'))) {
      const track = $('.row__track', el.closest('.row'));
      return track.scrollBy({ left: Number(el.dataset.row) * track.clientWidth * 0.85, behavior: 'smooth' });
    }
    if ((el = t.closest('.hcard'))) {
      const i = Number(el.dataset.hidx);
      return i === hero.idx ? ACTIONS['hero-open']() : goHero(i);
    }
    if ((el = t.closest('[data-ptab]'))) return setPanelTab(el.dataset.ptab);
    if ((el = t.closest('[data-qty]'))) return changeQty(el.dataset.qty);
    if ((el = t.closest('[data-remove]'))) return removeCart(el.dataset.remove);
    if ((el = t.closest('[data-kw]'))) return goSearch(el.dataset.kw);
    if ((el = t.closest('[data-action]'))) { const fn = ACTIONS[el.dataset.action]; return fn && fn(el, e); }
    if ((el = t.closest('[data-open]'))) return openBroadcast(el.dataset.open);
  });

  document.addEventListener('keydown', e => {
    const typing = e.target.matches('input, textarea');
    if (e.key === 'Escape') {
      if ($('#cart').classList.contains('is-open')) return closeCart();
      if (panel.classList.contains('is-open')) return togglePanel(false);
      if (player.classList.contains('is-open')) return closePlayer();
      return hideSearchPanel();
    }
    if (player.classList.contains('is-open') && !typing && !$('#cart').classList.contains('is-open')) {
      if (e.key === 'ArrowDown') { e.preventDefault(); return go(1); }
      if (e.key === 'ArrowUp') { e.preventDefault(); return go(-1); }
      if (e.key.toLowerCase() === 'l') return like();
      if (P.video && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
        e.preventDefault();
        return P.seek(P.video.currentTime + (e.key === 'ArrowRight' ? 10 : -10));
      }
      if (P.video && e.key === ' ' && !e.target.closest('button, a')) { e.preventDefault(); return toggleReplay(); }
    }
    if ((e.key === 'Enter' || e.key === ' ') && !typing && e.target.matches('[data-open][tabindex], .hcard')) {
      e.preventDefault();
      e.target.click();
    }
  });

  // 검색창
  const searchInput = $('#searchInput');
  searchInput.addEventListener('focus', renderSearchPanel);
  searchInput.addEventListener('input', renderSearchPanel);
  $('#searchForm').addEventListener('submit', e => { e.preventDefault(); hideSearchPanel(); goSearch(); });

  // 헤더 그림자 · 리사이즈
  window.addEventListener('scroll', () => $('#header').classList.toggle('is-scrolled', window.scrollY > 4), { passive: true });
  let resizeT;
  window.addEventListener('resize', () => {
    clearTimeout(resizeT);
    resizeT = setTimeout(() => {
      layoutHero(); updateRows();
      if (isDesktop()) { panel.classList.remove('is-open'); sheetDim.classList.remove('is-open'); }
    }, 120);
  });

  /* ---------------- 실시간 갱신 (시청자 수, 예고 시간) ---------------- */
  setInterval(() => {
    D.LIVES.forEach(it => { it.viewers = Math.max(120, it.viewers + rand(-40, 75)); });
    $$('[data-viewers]').forEach(el => {
      const it = ITEMS.get(el.dataset.viewers);
      if (it) el.textContent = compact(it.viewers);
    });
    if (P.item && P.item.type === 'live') updateMeta();
  }, 3000);
  setInterval(() => {
    $$('[data-starts]').forEach(el => { el.textContent = startLabel(Number(el.dataset.starts)); });
  }, 30000);

  /* ---------------- 이미지 실패 시 대체 ---------------- */
  // 방송 사진을 못 불러오면 테마색 + 이모지 화면, 상품 사진을 못 불러오면 이모지로 바꿉니다.
  document.addEventListener('error', e => {
    const img = e.target;
    if (!(img instanceof HTMLImageElement)) return;
    if (img.classList.contains('media__img')) {
      img.parentElement.classList.add('is-fallback');
      img.remove();
    } else if (img.classList.contains('pimg')) {
      img.replaceWith(document.createTextNode(img.dataset.emoji || '🛍️'));
    }
  }, true);

  /* ---------------- 시작 ---------------- */
  $$('[data-icon]').forEach(el => { el.innerHTML = icon(el.dataset.icon); });
  updateBadges();
  const routeId = location.pathname.match(/^\/live\/([^/]+)\/?$/)?.[1];
  if (routeId) {
    renderBroadcast(routeId);
  } else {
    window.addEventListener('hashchange', route);
    window.addEventListener('popstate', route);
    route();
  }
})();
