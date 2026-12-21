(() => {
  const asset = (name) => `./assets/stock/${name}`;
  const broadcasts = [
    {
      id: "market", kind: "live", channel: "산들마켓", title: "오늘 수확한 토마토로 만드는 10분 파스타", description: "산지에서 온 제철 토마토와 식탁 이야기", image: "market-produce.jpg", width: 1280, height: 958,
      viewers: 2380, likes: 842, duration: 1800, productIds: ["tomato", "olive-oil"],
      messages: [
        { name: "초록식탁", text: "토마토는 오늘 아침 수확한 건가요?", time: 12 },
        { name: "민지", text: "색이 정말 잘 익었네요 🍅", time: 18 },
        { name: "요리하는날", text: "양파 넣고 같이 볶아도 맛있어요", time: 25 },
        { name: "산들마켓", text: "오늘 새벽 밭에서 바로 가져왔어요!", time: 31 },
        { name: "소소한집밥", text: "파스타 소스 레시피도 알려주세요", time: 38 },
      ],
    },
    {
      id: "meal", kind: "replay", channel: "식탁연구소", title: "냉장고 재료로 완성하는 주말 밀키트", description: "재료 손질부터 한 그릇 완성까지", image: "meal-kit.jpg", width: 1280, height: 853,
      viewers: 0, likes: 1260, duration: 1120, productIds: ["pasta-kit"],
      highlights: [
        { time: 0, label: "재료 소개" }, { time: 138, label: "소스 만들기" }, { time: 515, label: "면과 함께 조리" }, { time: 860, label: "완성 플레이팅" },
      ],
      messages: [
        { name: "푸드러버", text: "재료가 간단해서 따라하기 좋네요", time: 70 },
        { name: "하루한끼", text: "소스 농도가 딱 좋아 보여요", time: 164 },
        { name: "식탁연구소", text: "면수 두 숟가락 넣으면 잘 어우러져요", time: 530 },
        { name: "소담", text: "냉장고 토마토도 추가해볼게요", time: 895 },
      ],
    },
    {
      id: "kitchen", kind: "replay", channel: "오래쓰는주방", title: "매일 손이 가는 냄비, 주방에서 직접 써봤어요", description: "크기별 사용법과 관리 팁 다시보기", image: "kitchen-show.jpg", width: 1280, height: 853,
      viewers: 0, likes: 679, duration: 930, productIds: ["cookware"],
      highlights: [
        { time: 0, label: "제품 구성" }, { time: 185, label: "채소 볶기" }, { time: 420, label: "세척과 관리" }, { time: 735, label: "사이즈 비교" },
      ],
      messages: [
        { name: "집밥메이트", text: "손잡이가 뜨겁지는 않나요?", time: 91 },
        { name: "오래쓰는주방", text: "불꽃이 바닥을 넘지 않게 사용해 주세요", time: 210 },
        { name: "정리왕", text: "세척 팁 저장해둘게요", time: 450 },
        { name: "요리초보", text: "2인용은 어떤 크기가 좋을까요?", time: 780 },
      ],
    },
  ];

  const products = {
    tomato: { id: "tomato", name: "완숙 토마토 산지 꾸러미", price: "12,900원", image: "market-produce.jpg", width: 1280, height: 958, reason: "냉장고의 양파와 함께 파스타 소스에 쓰기 좋아요.", description: "제철 토마토를 넉넉히 담은 산지 직송 예시 상품입니다." },
    "olive-oil": { id: "olive-oil", name: "엑스트라버진 올리브오일", price: "18,500원", image: "meal-kit.jpg", width: 1280, height: 853, reason: "토마토와 잘 어울리는 방송 추천 상품이에요.", description: "방송에서 함께 소개하는 예시 상품입니다." },
    "pasta-kit": { id: "pasta-kit", name: "토마토 바질 파스타 밀키트", price: "9,800원", image: "meal-kit.jpg", width: 1280, height: 853, reason: "보유 중인 토마토와 양파를 더해 조리할 수 있어요.", description: "2인분 기준의 조리 예시 상품입니다." },
    cookware: { id: "cookware", name: "데일리 스테인리스 냄비", price: "39,000원", image: "kitchen-show.jpg", width: 1280, height: 853, reason: "방송에서 크기와 관리 방법을 소개했어요.", description: "방송 속 조리 장면에 사용한 예시 상품입니다." },
  };

  const statusProfiles = {
    normal: { label: "정상", video: "연결됨", chat: "연결됨", tone: "ok", message: "" },
    reconnecting: { label: "영상 재연결 중", video: "재연결 중", chat: "연결됨", tone: "warning", message: "영상 연결을 확인하고 있어요." },
    unavailable: { label: "접속 불가", video: "접속 불가", chat: "연결됨", tone: "danger", message: "" },
    "chat-disconnected": { label: "채팅 연결 끊김", video: "연결됨", chat: "연결 끊김", tone: "warning", message: "" },
    ended: { label: "방송 종료", video: "방송 종료", chat: "대화 종료", tone: "muted", message: "" },
  };

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const state = {
    filter: "all", current: null, liked: false, panelPage: "list", selectedProduct: null,
    status: "normal", replayTime: 0, toastTimer: 0, chatMessages: [], authMode: "login",
  };

  const grid = $("#broadcast-grid");
  const watchView = $("#watch-view");
  const player = $("#player");
  const productPanel = $("#product-panel");
  const productHandle = $("#product-handle");
  const authDialog = $("#auth-dialog");
  let previousCard = null;

  function renderCards() {
    const visible = broadcasts.filter((item) => state.filter === "all" || item.kind === state.filter);
    grid.innerHTML = visible.map((item) => `
      <article class="broadcast-card">
        <button class="card-action" type="button" data-open="${item.id}" aria-label="${item.kind === "live" ? "라이브 시청" : "다시보기"}: ${item.title}">
          <span class="card-image-wrap">
            <img class="card-image" src="${asset(item.image)}" alt="${item.channel} 방송을 보여주는 ${item.kind === "live" ? "제철 식재료" : "요리와 주방"} 사진" width="${item.width}" height="${item.height}" />
            <span class="card-label ${item.kind === "replay" ? "is-replay" : ""}">${item.kind === "live" ? '<span class="live-dot" aria-hidden="true"></span> LIVE' : "다시보기"}</span>
            ${item.kind === "replay" ? `<span class="card-duration">${formatTime(item.duration)}</span>` : ""}
          </span>
          <span class="card-copy">
            <span class="card-meta"><span>${item.channel}</span><span>${item.kind === "live" ? `${item.viewers.toLocaleString("ko-KR")}명 시청 중` : "하이라이트 포함"}</span></span>
            <span class="card-title">${item.title}</span>
            <span class="card-description">${item.description}</span>
            <span class="card-product"><span>방송 상품</span><strong>${products[item.productIds[0]].name}</strong></span>
          </span>
        </button>
      </article>`).join("");
  }

  function formatTime(seconds) {
    const safe = Math.max(0, Math.floor(seconds));
    const minutes = Math.floor(safe / 60);
    const remaining = String(safe % 60).padStart(2, "0");
    return `${String(minutes).padStart(2, "0")}:${remaining}`;
  }

  function showToast(message) {
    const toast = $("#toast");
    toast.textContent = message;
    toast.hidden = false;
    window.clearTimeout(state.toastTimer);
    state.toastTimer = window.setTimeout(() => { toast.hidden = true; }, 2600);
  }

  function openBroadcast(id, trigger) {
    const item = broadcasts.find((broadcast) => broadcast.id === id);
    if (!item) return;
    previousCard = trigger || $(`[data-open="${id}"]`);
    state.current = item;
    state.liked = false;
    state.status = "normal";
    state.replayTime = 0;
    state.selectedProduct = products[item.productIds[0]];
    state.chatMessages = [...item.messages];
    renderWatch();
    watchView.hidden = false;
    document.body.classList.add("has-watch");
    $("#close-watch").focus();
  }

  function closeBroadcast() {
    closeProductPanel();
    watchView.hidden = true;
    document.body.classList.remove("has-watch");
    state.current = null;
    if (previousCard?.isConnected) previousCard.focus();
    else $("[data-open]")?.focus();
  }

  function renderWatch() {
    const item = state.current;
    if (!item) return;
    const replay = item.kind === "replay";
    const image = $("#player-image");
    image.src = asset(item.image);
    image.alt = `${item.channel} 방송 장면`;
    image.width = item.width;
    image.height = item.height;
    $("#broadcast-badge").textContent = replay ? "다시보기" : "LIVE";
    $("#broadcast-badge").classList.toggle("is-replay", replay);
    $("#viewer-count").textContent = replay ? "다시보기" : `${item.viewers.toLocaleString("ko-KR")}명 시청 중`;
    $("#player-channel").textContent = item.channel;
    $("#player-title").textContent = item.title;
    $("#player-subtitle").textContent = replay ? "재생 영상은 사진 기반 데모입니다." : "라이브 화면 예시 · 실제 영상 송출은 연결되지 않았어요.";
    $("#status-demo").hidden = replay;
    $("#vod-highlights").hidden = !replay;
    $("#video-progress").hidden = !replay;
    $("#chat-heading-title").textContent = replay ? "방송 채팅 다시보기" : "실시간 채팅";
    $("#chat-footnote").textContent = replay ? "방송 시간에 맞춘 예시 채팅입니다." : "시연용 채팅입니다. 메시지는 서버에 저장되지 않아요.";
    $("#status-select").value = "normal";
    $("#like-button").setAttribute("aria-pressed", "false");
    updateLike();
    renderHighlights();
    renderChat();
    updateStatus("normal");
    renderProductPanel();
  }

  function renderHighlights() {
    const item = state.current;
    if (!item || item.kind !== "replay") return;
    $("#video-total-time").textContent = formatTime(item.duration);
    $("#highlight-list").innerHTML = item.highlights.map((highlight, index) => `
      <button class="highlight-button" type="button" data-highlight="${index}" aria-label="${formatTime(highlight.time)} ${highlight.label}로 이동">
        <strong>${formatTime(highlight.time)}</strong>${highlight.label}
      </button>`).join("");
    updateProgress(0);
  }

  function updateProgress(seconds) {
    const item = state.current;
    if (!item || item.kind !== "replay") return;
    state.replayTime = Math.max(0, Math.min(item.duration, seconds));
    $("#video-current-time").textContent = formatTime(state.replayTime);
    $("#video-progress-bar").style.width = `${(state.replayTime / item.duration) * 100}%`;
  }

  function seekHighlight(index) {
    const item = state.current;
    const highlight = item?.highlights?.[index];
    if (!highlight) return;
    updateProgress(highlight.time);
    $$("[data-highlight]").forEach((button) => button.classList.toggle("is-active", Number(button.dataset.highlight) === index));
    renderChat();
    const current = $("#player-current-moment");
    if (current) current.remove();
    const cue = document.createElement("p");
    cue.id = "player-current-moment";
    cue.className = "player-status";
    cue.textContent = `${formatTime(highlight.time)} · ${highlight.label}`;
    $("#player").append(cue);
    showToast(`${formatTime(highlight.time)} · ${highlight.label} 장면으로 이동했어요`);
  }

  function renderChat() {
    const item = state.current;
    if (!item) return;
    const status = statusProfiles[state.status];
    const disconnected = item.kind === "live" && state.status === "chat-disconnected";
    const ended = item.kind === "live" && state.status === "ended";
    const list = $("#chat-list");
    const messages = item.kind === "replay" ? state.chatMessages.filter((message) => message.time <= state.replayTime) : state.chatMessages;
    list.innerHTML = messages.map((message) => `
      <div class="chat-message"><span class="chat-avatar" aria-hidden="true">${escapeText(message.name.slice(0, 1))}</span><div><strong>${escapeText(message.name)}${item.kind === "replay" ? ` · ${formatTime(message.time)}` : ""}</strong><p>${escapeText(message.text)}</p></div></div>`).join("") || `<p class="chat-empty">${item.kind === "replay" ? "하이라이트 시점의 채팅이 없어요." : "아직 채팅이 없어요. 먼저 인사를 남겨보세요."}</p>`;
    list.scrollTop = list.scrollHeight;
    $("#chat-state").textContent = ended ? "대화 종료" : status.chat;
    $("#chat-state").classList.toggle("is-ended", ended);
    $("#chat-disconnected-note").hidden = !disconnected;
    $("#chat-form").classList.toggle("is-disabled", disconnected || ended || item.kind === "replay");
    $("#chat-input").disabled = disconnected || ended || item.kind === "replay";
    $("#chat-form button").disabled = disconnected || ended || item.kind === "replay";
    $("#chat-input").placeholder = item.kind === "replay" ? "다시보기 채팅은 입력할 수 없어요" : disconnected ? "채팅 연결을 확인하고 있어요" : "방송에 질문을 남겨보세요";
  }

  function updateLike() {
    const item = state.current;
    if (!item) return;
    $("#like-count").textContent = (item.likes + (state.liked ? 1 : 0)).toLocaleString("ko-KR");
    $("#like-button").setAttribute("aria-pressed", String(state.liked));
    $("#like-button").querySelector("span").textContent = state.liked ? "♥" : "♡";
  }

  function updateStatus(key) {
    const item = state.current;
    if (!item || item.kind !== "live") return;
    state.status = statusProfiles[key] ? key : "normal";
    const profile = statusProfiles[state.status];
    const video = $("#video-connection");
    const chat = $("#chat-connection");
    video.textContent = profile.video;
    chat.textContent = profile.chat;
    video.closest(".connection-chip").className = `connection-chip ${profile.tone === "warning" && state.status === "reconnecting" || state.status === "unavailable" ? `is-${profile.tone}` : ""}`;
    chat.closest(".connection-chip").className = `connection-chip ${state.status === "chat-disconnected" ? "is-warning" : state.status === "ended" ? "is-danger" : ""}`;
    $("#player-status").textContent = profile.message || profile.label;
    $("#player-status").hidden = state.status === "normal" || state.status === "unavailable" || state.status === "ended";
    $("#unavailable-message").hidden = state.status !== "unavailable";
    $("#ended-message").hidden = state.status !== "ended";
    $("#player").classList.toggle("has-error", state.status === "unavailable" || state.status === "ended");
    $("#status-select").value = state.status;
    const badge = $("#broadcast-badge");
    badge.textContent = state.status === "ended" ? "방송 종료" : "LIVE";
    renderChat();
  }

  function renderProductPanel() {
    const item = state.current;
    if (!item) return;
    $("#handle-product-name").textContent = products[item.productIds[0]].name;
    $("#product-peek").innerHTML = `<img src="${asset(products[item.productIds[0]].image)}" alt="" width="${products[item.productIds[0]].width}" height="${products[item.productIds[0]].height}" /><div><strong>${products[item.productIds[0]].name}</strong><span>${products[item.productIds[0]].price} · 상품 상세 보기</span></div>`;
    if (state.panelPage === "detail" && state.selectedProduct) renderProductDetail(state.selectedProduct);
    else renderProductList();
  }

  function renderProductList() {
    const item = state.current;
    $("#panel-heading-title").textContent = "방송 상품";
    $("#panel-content").innerHTML = item.productIds.map((id) => {
      const product = products[id];
      return `<article class="product-card"><img src="${asset(product.image)}" alt="${product.name} 상품 사진" width="${product.width}" height="${product.height}" /><div class="product-info"><button class="product-name" type="button" data-product="${product.id}">${product.name}</button><p class="product-price">${product.price}</p><p class="product-reason">냉장고 재료와 함께 활용 가능</p></div><div class="product-actions"><button class="product-detail-button" type="button" data-product="${product.id}">상세 보기</button><button class="button button-coral product-buy" type="button" data-buy="${product.id}">구매하기</button></div></article>`;
    }).join("");
  }

  function renderProductDetail(product) {
    $("#panel-heading-title").textContent = "상품 상세";
    $("#panel-content").innerHTML = `<div class="product-detail"><img src="${asset(product.image)}" alt="${product.name} 상품 사진" width="${product.width}" height="${product.height}" /><div><p class="detail-kicker">ENSHORA PICK</p><h4>${product.name}</h4><p class="detail-price">${product.price}</p><p class="detail-description">${product.description}</p><p class="detail-reason">추천 이유 · ${product.reason}</p></div><div class="detail-actions"><button class="outline-button" type="button" data-action="back-products">상품 목록</button><button class="button button-coral" type="button" data-buy="${product.id}">로그인하고 구매하기</button></div></div>`;
  }

  function openProductPanel(page = "list", product = null) {
    state.panelPage = page;
    if (product) state.selectedProduct = product;
    renderProductPanel();
    productPanel.classList.add("is-open");
    productPanel.setAttribute("aria-hidden", "false");
    productPanel.inert = false;
    productHandle.setAttribute("aria-expanded", "true");
  }

  function closeProductPanel() {
    productPanel.classList.remove("is-open");
    productPanel.setAttribute("aria-hidden", "true");
    productPanel.inert = true;
    productHandle.setAttribute("aria-expanded", "false");
  }

  function openAuth(product) {
    state.selectedProduct = product || state.selectedProduct;
    $("#auth-product").textContent = state.selectedProduct
      ? `선택한 상품 · ${state.selectedProduct.name} · ${state.selectedProduct.price}`
      : "상품 상세에서 구매를 선택하면 상품 정보를 이곳에서 이어볼 수 있어요.";
    setAuthMode("login");
    if (!authDialog.open) authDialog.showModal();
    $("#auth-id").focus();
  }

  function closeAuth() {
    if (authDialog.open) authDialog.close();
    const buyButton = state.selectedProduct ? $(`[data-buy="${state.selectedProduct.id}"]`, productPanel) : null;
    if (buyButton) buyButton.focus();
    else $("#handle-product-name").focus();
  }

  function setAuthMode(mode) {
    state.authMode = mode;
    const signup = mode === "signup";
    $$("[data-auth-mode]").forEach((button) => {
      const active = button.dataset.authMode === mode;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    $("#auth-email-label").hidden = !signup;
    $("#auth-email").hidden = !signup;
    $("#auth-email").required = signup;
    $("#auth-id").autocomplete = signup ? "new-username" : "username";
    $("#auth-password").autocomplete = signup ? "new-password" : "current-password";
    $("#auth-title").textContent = signup ? "Enshora와 함께 시작해요" : "구매하려면 로그인이 필요해요";
    $('#auth-form button[type="submit"]').textContent = signup ? "회원가입하고 이어가기" : "로그인하고 이어가기";
    $("#auth-feedback").textContent = "데모 인증 화면입니다. 실제 계정으로 로그인되지 않습니다.";
  }

  function escapeText(value) {
    return String(value).replace(/[&<>"']/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[character]);
  }

  function sendChat(event) {
    event.preventDefault();
    const input = $("#chat-input");
    const message = input.value.trim();
    if (!message || !state.current || state.current.kind !== "live" || state.status === "chat-disconnected" || state.status === "ended") return;
    state.chatMessages.push({ name: "나(데모)", text: message, time: 0 });
    input.value = "";
    renderChat();
  }

  function handleAction(action, element) {
    if (action === "back-catalog") return closeBroadcast();
    if (action === "toggle-products") return productPanel.classList.contains("is-open") ? closeProductPanel() : openProductPanel("list");
    if (action === "open-pinned-product") return openProductPanel("detail", products[state.current.productIds[0]]);
    if (action === "back-products") return openProductPanel("list");
    if (action === "retry-video") {
      $("#unavailable-message").hidden = true;
      updateStatus("reconnecting");
      showToast("영상 연결을 다시 요청했어요. 복구 여부는 데모에 포함되지 않습니다.");
      return;
    }
    if (action === "like") {
      state.liked = !state.liked;
      updateLike();
      return;
    }
    if (action === "open-auth") return openAuth(state.selectedProduct);
    if (action === "close-auth") return closeAuth();
    if (action === "buy") return openAuth(products[element.dataset.buy]);
  }

  grid.addEventListener("click", (event) => {
    const button = event.target.closest("[data-open]");
    if (button) openBroadcast(button.dataset.open, button);
  });

  document.addEventListener("click", (event) => {
    const filter = event.target.closest("[data-filter]");
    if (filter) {
      state.filter = filter.dataset.filter;
      $$("[data-filter]").forEach((button) => {
        const active = button === filter;
        button.classList.toggle("is-active", active);
        button.setAttribute("aria-pressed", String(active));
      });
      renderCards();
      return;
    }
    const highlight = event.target.closest("[data-highlight]");
    if (highlight) return seekHighlight(Number(highlight.dataset.highlight));
    const product = event.target.closest("[data-product]");
    if (product) return openProductPanel("detail", products[product.dataset.product]);
    const buy = event.target.closest("[data-buy]");
    if (buy) return handleAction("buy", buy);
    const action = event.target.closest("[data-action]");
    if (action) handleAction(action.dataset.action, action);
    const authMode = event.target.closest("[data-auth-mode]");
    if (authMode) setAuthMode(authMode.dataset.authMode);
  });

  $("#status-select").addEventListener("change", (event) => updateStatus(event.target.value));
  $("#chat-form").addEventListener("submit", sendChat);
  $("#auth-form").addEventListener("submit", (event) => {
    event.preventDefault();
    $("#auth-feedback").textContent = state.authMode === "signup" ? "회원가입 시연 입력을 확인했어요. 실제 계정은 생성되지 않았습니다." : "로그인 시연 입력을 확인했어요. 실제 계정으로 로그인되지는 않았습니다.";
  });
  authDialog.addEventListener("click", (event) => {
    if (event.target === authDialog) closeAuth();
  });
  productHandle.addEventListener("mouseenter", () => $("#product-peek").classList.add("is-visible"));
  productHandle.addEventListener("mouseleave", () => $("#product-peek").classList.remove("is-visible"));
  $("#product-peek").addEventListener("mouseenter", () => $("#product-peek").classList.add("is-visible"));
  $("#product-peek").addEventListener("mouseleave", () => $("#product-peek").classList.remove("is-visible"));

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && state.current && productPanel.classList.contains("is-open") && !authDialog.open) {
      closeProductPanel();
      productHandle.focus();
    }
    if ((event.key === "Enter" || event.key === " ") && event.target.matches("[data-open]")) {
      event.preventDefault();
      openBroadcast(event.target.dataset.open, event.target);
    }
  });

  renderCards();
})();
