# Enshora Design System & UI Architecture Specification

> **Category**: E-Commerce & Retail — Food & Supplement Live Commerce. Crisp white canvas, near-black ink, and pink-red reserved for `LIVE`, discounts, purchases, featured/count signals, and focus emphasis.

- **Baseline Date**: 2026-12-22
- **Document Status**: Review Draft (`화면설계서_v2.md` v2.0 is also pending 이자연 final approval)
- **Sources**:
  - Visual & interaction template: `design_templete.zip` (`liveon/index.html`, `css/style.css`, `js/app.js`, `js/data.js`, `README.md`, `CREDITS.md`)
  - Functional & screen specification: `화면설계서_v2.md` (v2.0, Author: 이자연, 11 groups / 28 screens, wireframe reference: `wireframe-v2.html`)
- **Precedence Rule**: Functional scope, policies, and screen hierarchy follow `화면설계서_v2.md`; visual expression follows `design_templete.zip`. Whenever the two conflict, **`화면설계서_v2.md` takes precedence**.

### Notation Legend

| Marker | Meaning |
|---|---|
| `T` | Inherited CSS custom property or implemented behavior directly from `design_templete.zip` (`liveon`) |
| `TL` | Hardcoded literal value in `liveon` newly named/tokenized here for Enshora |
| `N` | Newly proposed in this design specification (not yet an approved requirement) |
| `[Decided]` `[Proposed]` `[TBD]` | Requirement approval status translated from `화면설계서_v2.md` (`[결정]`, `[제안]`, `[확인 필요]`) |

---

## Table of Contents

1. [Product Principles, Policies & Visual Direction](#1-product-principles-policies--visual-direction)
2. [Color System & WCAG Contrast](#2-color-system--wcag-contrast)
3. [Typography](#3-typography)
4. [Components](#4-components)
5. [Layout, Spacing & Page Shells](#5-layout-spacing--page-shells)
6. [Elevation & Motion](#6-elevation--motion)
7. [Do's & Don'ts](#7-dos--donts)
8. [Responsive Behavior](#8-responsive-behavior)
9. [Operational States, Provenance & Copy](#9-operational-states-provenance--copy)
10. [Metrics & Data Visualization](#10-metrics--data-visualization)
11. [Screen-by-Screen Blueprint (28 Screens)](#11-screen-by-screen-blueprint-28-screens)
12. [Accessibility & System Verification](#12-accessibility--system-verification)
13. [Template Migration & Deferred Scope](#13-template-migration--deferred-scope)
14. [Open Questions & Discovered Gaps](#14-open-questions--discovered-gaps)
15. [Implementation Reference](#15-implementation-reference)
- [Appendix A. Recorded Implementation Readiness](#appendix-a-recorded-implementation-readiness-화면설계서_v2md-appendix-b)
- [Appendix B. Requirements Decision Log](#appendix-b-requirements-decision-log-화면설계서_v2md-appendix-c)

---

## 1. Product Principles, Policies & Visual Direction

### 1.1 Product Principles

1. **Live Shopping First `[Decided]`**: The primary Home experience opens with active live broadcasts. Refrigerator inventory and recipe recommendations are optional secondary features and must never sit above live shopping.
2. **Zero-Friction Without Refrigerator Input `[Decided]`**: Users who skip refrigerator registration must still be able to watch live/replays, chat, and purchase (subject to unresolved guest chat/purchase permissions `[TBD]` and real checkout scope `[TBD]`). Unregistered users see only a compact opt-in prompt rather than empty recommendation blocks.
3. **Explainable Recommendations**: Recipe and product recommendations must state *why* they appeared (owned ingredients, expiring-soon ingredients, missing ingredients, or linked live broadcast context).
4. **Honest Featured-Product Ranking `[Decided]`**: Featured products (`대표상품`) are pinned to the top **only within results that match the search query**. Unrelated featured products are never injected into non-matching or empty search results.
5. **Demo Looks Like Demo `[Decided]`**: Illustrative images, prices, discounts, and unintegrated statistics must always be clearly marked so they never masquerade as live production data.

### 1.2 Policy & Permission Matrix (`화면설계서_v2.md`)

#### Core Policies (9 Items)

| Policy | Specification | Status |
|---|---|---|
| Feature Hierarchy | Live shopping is primary; users without fridge input can still use watching, chatting, and purchasing flows | `[Decided]` |
| Admin Access | `/admin` requires additional authentication and blocks regular users | `[Decided]` |
| Admin Scope | Currently divided into full-visibility admins (viewing all broadcasts) and regular users | `[Decided]` |
| Video Streaming | Prioritize MediaMTX and 720p, including replay streaming | `[Decided]` |
| Real-Time Chat | Uses WebSocket; Redis vs. Kafka message transport is under review | `[TBD]` |
| Featured Product Search | Pin `대표상품` to the top only within query-matching results | `[Decided]` |
| Search Demo Disclosure | Explicitly label images, prices, and discounts as illustrative examples | `[Decided]` |
| Metric Presentation | Display ratios alongside numerator, denominator, and aggregation timestamp | `[Proposed]` |
| Demo Data Labeling | Clearly mark demo data so it never appears as live production data | `[Decided]` |

#### Permission Matrix (6 Capabilities)

| Capability | Guest | Regular User | Admin | Status |
|---|---:|---:|---:|---|
| Live & Replay Viewing | ○ | ○ | ○ | `[Proposed]` |
| Chat Participation | TBD | ○ | ○ | `[TBD]` |
| Product Purchasing | TBD | ○ | ○ | `[TBD]` |
| Refrigerator Input | × | ○ | ○ | `[Proposed]` |
| Admin Console Screens | × | × | ○ | `[Decided]` |
| Video / Product / Recipe Management | × | × | ○ | `[Decided]` |

#### Candidate KPIs `[TBD]`
Live-entry-to-product CTR, product-click-to-cart/purchase conversion rate, chat participation rate, chat keyword & sentiment ratios, featured-product search CTR, and recommendation conversion lift by refrigerator-input status.

### 1.3 Visual Direction: Consumer vs. Admin

| Dimension | Consumer Surface | Admin Console (`/admin`) |
|---|---|---|
| **Character** | Video & product photography lead; lively and approachable | Calm, dense, scannable for rapid comparison and operational judgment |
| **Canvas** | Pure white (`#ffffff`), selective soft-gray bands (`#f5f6f8`) | Soft gray workspace (`#f5f6f8`) with crisp white bordered panels |
| **Pink-Red Accent** | `LIVE`, discount rates, purchase actions, featured/count badges, focus ring | `LIVE` status, product-response chart series, and at most one primary accent per view |
| **Corners** | `14px` cards, `22px` player & bottom sheet | `10px` panels, `8px` controls |
| **Motion** | Playback, transitions, chat arrival | State changes only; zero decorative motion |

Both surfaces share the same `Pretendard` font stack, color tokens, linear icon geometry, and semantic status colors.

---

## 2. Color System & WCAG Contrast

### 2.1 Base Neutral Palette

| Token | Value | Origin | Role |
|---|---|---|---|
| `--text` | `#111214` | `T` | Headings, body copy, selected chips, primary dark buttons |
| `--text-2` | `#4e5159` | `T` | Secondary copy, channel names, inactive icons |
| `--text-muted` | `#6b6f78` | `N` | Captions, timestamps, inactive tabs, placeholders (WCAG AA replacement for small `--text-3` text) |
| `--text-3` | `#8b8f97` | `T` | Non-text graphics and decorative borders on `#ffffff` (`3.24:1`) only — **do not use for text or on `--bg-soft`** (`2.9999:1`, below `3:1`); use `--text-muted` for form control borders on `--bg-soft` (`N`) |
| `--line` | `#ebecef` | `T` | Dividers, card borders, scrolled header border |
| `--bg` | `#ffffff` | `TL` | Default page canvas, cards, panels, drawers |
| `--bg-soft` | `#f5f6f8` | `T` | Soft section bands, product mini-cards, search input fill, admin workspace canvas |

### 2.2 Brand & Live Accents

| Token | Value | Origin | Role |
|---|---|---|---|
| `--brand` | `#ff2e63` | `T` | Focus ring (`:focus-visible`), large graphics, brand accent |
| `--live` | `#ff2e4d` | `T` | Non-text live signals (pulsing `LIVE` dot, icons) |
| `--brand-strong` | `#d6174a` | `N` | Discount percentages, purchase CTAs, `LIVE` & `대표상품` badges, count badges (WCAG AA safe) |
| `--brand-tint` | `#fff0f3` | `TL` | Soft tint background for tags, featured badges, and highlight strips |
| `--brand-2` | `#ff7a45` | `T` | Template logo gradient partner only; evaluate removal once Enshora logo is finalized |
| `--c1` / `--c2` | Dynamic (`#ffd1dc` / `#ff7aa2`) | `T` | Per-broadcast ambient player backdrop and fallback fills (`@property` typed) |
| `--player-bg` / `--stage-bg` | `#0c0c10` / `#000000` | `TL` | Fixed dark viewing stage and ambient backdrop |
| `--highlight-gold` / `--highlight-host` | `#ffd84d` / `#ffd0dc` | `TL` | Pinned notice label, "Me" chat nickname, toast action / Host chat nickname |

### 2.3 Semantic Status Colors (`N`)

Because `design_templete.zip` defines no operational status colors, Enshora adds five WCAG-safe pairs. Always pair color with an icon or text label.

| Status | Ink | Surface | Usage |
|---|---|---|---|
| **Success** (`--success` / `--success-bg`) | `#0f7a4f` | `#e8f6ef` | Connected stream/chat, saved, mapped, owned ingredient |
| **Warning** (`--warning` / `--warning-bg`) | `#8a5a00` | `#fff5dc` | Expiring-soon ingredient, stats delayed, unmapped ingredient, reconnecting |
| **Danger** (`--danger` / `--danger-bg`) | `#b42318` | `#fdecea` | Disconnected, upload/transcode failure, validation error, delete confirmation |
| **Info** (`--info` / `--info-bg`) | `#1f5fd1` | `#eaf1fd` | Demo notice, in-progress processing, pre-save preview indicator |
| **Neutral** (`--neutral` / `--neutral-bg`) | `#4e5159` | `#ebecef` | Private/draft, ended broadcast, pre-connect |

*Disambiguation rule*: Both Danger (`#b42318`) and Brand (`#d6174a`) sit in the red family. Errors must always appear as **tinted surface + icon + explanatory copy**, whereas purchase buttons use **solid `--brand-strong` fill + white text**.

### 2.4 WCAG Contrast Audit (Computed Ratios)

| Pair | Ratio | Verdict |
|---|---|---|
| `--text` (`#111214`) on `#ffffff` | `18.74:1` | Pass (AAA body) |
| `--text-2` (`#4e5159`) on `#ffffff` | `7.94:1` | Pass (AAA body) |
| `--text-muted` (`#6b6f78`) on `#ffffff` | `5.04:1` | Pass (AA body) |
| `--text-muted` (`#6b6f78`) on `--bg-soft` (`#f5f6f8`) | `4.66:1` | Pass (AA body) |
| `--brand-strong` (`#d6174a`) on `#ffffff` | `5.15:1` | Pass (AA body) |
| `--brand-strong` (`#d6174a`) on `--brand-tint` (`#fff0f3`) | `4.66:1` | Pass (AA body) |
| `--brand` (`#ff2e63`) on `#ffffff` | `3.61:1` | Large text / graphics only |
| `--live` (`#ff2e4d`) on `#ffffff` | `3.65:1` | Large text / graphics only |
| `--text-3` (`#8b8f97`) on `#ffffff` | `3.24:1` | Non-text UI graphics / borders only |
| `--brand-2` (`#ff7a45`) on `#ffffff` | `2.59:1` | Do not use for text or meaningful graphics |

*Key adaptation from `liveon`*: Replace small-text uses of `--brand`, `--live`, and `--text-3` in the template with `--brand-strong` and `--text-muted` to satisfy WCAG 2.1 AA (`>= 4.5:1`).

### 2.5 Color Usage Rules
- Solid `--brand-strong` buttons are reserved exclusively for purchase actions; "Watch Live", "Find Recipes", and "Save" use `--text` (`#111214`) solid buttons.
- Broadcast theme variables (`--c1`, `--c2`) are restricted to player ambient backgrounds and fallback surfaces.
- Text overlaid on video must be white over the template's top/bottom dark gradient scrim (with explicit chat-nickname exceptions for `--highlight-gold` `#ffd84d` "Me" and `--highlight-host` `#ffd0dc` Host `T`). On bright video frames or thumbnails, back small white text with at least `rgba(0, 0, 0, .60)` (`>= 4.5:1` even over pure white `N`; template uses `.45` `T` which yields `~3.36:1` over white).
- Dark mode is out of scope (absent from both sources); the dark player backdrop is a fixed viewing surface, not a global theme.

---

## 3. Typography

- **Font Stack (`T`)**: `'Pretendard', -apple-system, BlinkMacSystemFont, 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif` (Pretendard v1.3.9).
- **Korean Readability (`T`)**: Default letter-spacing `-0.01em`, `word-break: keep-all`, `-webkit-font-smoothing: antialiased`.
- **Tabular Numerals**: `liveon` applies `font-variant-numeric: tabular-nums` selectively (`.hero__count`, `.stage__meta`, `.stage__countdown strong`, `.act`). **Enshora Extension (`N`)**: apply `tabular-nums` to all viewer counts, playback timers, prices, and admin KPI/table numbers.

| Role | Desktop / Mobile | Weight | Line Height | Letter Spacing | Origin |
|---|---|---|---|---|---|
| Hero Title | `38px` / `24px` (`<=1023px`: `30px`) | `800` | `1.25` | `-0.045em` | `T` |
| Page H1 | `30px` / `24px` | `800` | `1.30` *(template inherits `1.45`)* | `-0.04em` | Size/weight/tracking `T`; LH `N` |
| Section H2 | `22px` / `19px` | `800` | `1.35` *(template inherits `1.45`)* | `-0.03em` | Size/weight/tracking `T`; LH `N` |
| Admin Page H1 | `24px` / `20px` | `800` | `1.35` | `-0.03em` | `N` |
| Panel / Drawer Heading | `18px` | `800` | `1.40` *(template inherits `1.45`)* | `-0.02em` | Size/weight `T`; LH/tracking `N` |
| Reading Prose | `16px` | `400` | `1.60` | `-0.01em` | `N` |
| Default UI | `15px` / `14px` | `400` | `1.45` | `-0.01em` | `T` |
| Card Title | `15px` / `14px` | `700` | `1.40` | `-0.01em` | `T` |
| Price | `14px`–`17px` | `800` | `1.40` | `-0.01em` | `N` *(normalized from template `13px` mobile mini-price, `900` deal price, inherited `1.45` LH)* |
| Secondary Label | `13px` | `600` | `1.45` | `0` | Size `T`; rest `N` |
| Caption / Meta | `12px` | `400`–`600` | `1.45` | `0` | Size `T`; rest `N` |
| Badge | `11px` | `800` | `1.00` | `0.05em` (`LIVE` only) | Size/`LIVE` `T`; `1.00` LH & unified `800` weight `N` *(template non-LIVE badges use `700`)* |
| Admin KPI Metric | `28px` / `24px` | `800` | `1.20` | `-0.03em` | `N` |

- **Reading Measure (`N`)**: Cooking steps, product descriptions, and long guidance use `16px / 1.6` with line lengths constrained to `65–75` chars on desktop and `35–60` chars on mobile. Reserve `14–15px` for UI chrome and lists.
- **Mobile Inputs (`N`)**: Set text input `font-size: 16px` on mobile to prevent iOS Safari auto-zoom.
- **Minimum Size (`N`)**: `11px` is badge-only. Upgrade the template's `10px` micro-text (count badge, host chip, featured corner tag) to `11px`.
- **Truncation & Non-Breaking Units**: Clamp card titles to 2 lines and product mini-card names to 1 line (exposing full text via detail view or accessible name). Keep number+unit pairs (`12,900원`, `35%`, `3개`) unbroken (`white-space: nowrap`).

---

## 4. Components

### 4.1 Buttons

| Variant | Height | Radius | Visual Style | Usage | Origin |
|---|---|---|---|---|---|
| Primary | `52px` (mobile `48px` `N`, hero `48px` `T`) | `999px` (`N`; template `26px`) | `--text` fill, white `16/700` | Watch Live, Find Recipes | Adapted from `T` |
| Purchase | `54px` (inline list `44px`) | `14px` / `10px` | `--brand-strong` fill, white `800` | Buy Now, Order | Shape `T`; color & `44px` `N` |
| Secondary | `44px` | `10px` | White fill, `--line` border, `14/700` | Add to Cart, Load More, Skip | Adapted from `T` |
| Admin Primary | `40px` | `8px` | `--text` fill, white `14/700` | Save, Upload Video | `N` |
| Admin Secondary | `40px` | `8px` | White fill, `--line` border | Preview, Cancel | `N` |
| Danger | `40px` | `8px` | White fill, `--danger` ink & border (solid `--danger` fill only inside final confirmation modal) | Delete | `N` |

- **States**: Hover darkens fill one step or shifts border to `#cfd2d8` (never dims text); Focus uses `2px solid var(--brand)` with `2px` offset (white on dark player); Busy locks width, swaps label (e.g., `"저장 중"`), and prevents double-submit; Disabled uses `--bg-soft` + `--text-muted` with an adjacent reason.

### 4.2 Badges

Height `22px`, horizontal padding `7px`, radius `5px`, `11px` text (`T`).

| Badge | Style | Rule |
|---|---|---|
| `LIVE` | `--brand-strong` fill, white text | Active live broadcasts only |
| Viewers | `rgba(0,0,0,.60)` (`N`; template `.45` `T`) fill + eye icon | Active live broadcasts only |
| Replay (`다시보기`) | Dark translucent fill | Never combined with `LIVE` |
| Featured (`대표상품`) | `--brand-tint` fill, `--brand-strong` text | Consistent `"대표상품"` label across cards, search, panels, and admin (compact `"대표"` only on tight player thumbnails) |
| Demo (`데모`) | `--info-bg` fill, `--info` text | Adjacent to section headings; see Section 9 for full banner text |
| Operational Status | Status pair + icon/dot + label | Never color-only |

### 4.3 Icons

Follow the template's linear SVG spec (`T`): `24×24` viewBox, `stroke-width: 2–2.2`, `stroke-linecap: round`, `stroke-linejoin: round`, `currentColor`. Author new domain icons (fridge, camera, upload, connection, warning) to the same grid. Filled shapes are permitted only for Play and Heart. Replace functional emojis from `liveon` (categories, channels, empty states, fallback placeholders) with linear icons or text (`N`), while preserving user-typed chat emojis.

### 4.4 Header

- Sticky top bar: `64px` desktop / `56px` mobile logo-utility bar + wrapped `44px` horizontal GNB row, `rgba(255,255,255,.92)` + `backdrop-filter: saturate(180%) blur(14px)`, revealing `1px solid var(--line)` when scrolled (`>4px`) (`T`).
- Slots `[Proposed]`: Brand wordmark, Search (`340px` desktop / `240px` tablet `T`, `44px` height `N` adapted from `42px`, `--bg-soft` fill; collapsible icon trigger on mobile), Cart with count badge, Login / My Page (add mobile account icon since template hides `.btn-login` on `<=767px` `N`).
- Proposed GNB (`N`): `홈 · 상품 · 냉장고 · 레시피` (active item bold + `3px` bottom indicator).
- Temporary Brand Mark (`N`): Until an Enshora logo is designed, render `"Enshora"` in `20px / 800` typography only—do **not** carry over the LiveOn `ON` mark.

### 4.5 Broadcast & Replay Cards

- Width `228px` desktop / `164px` mobile in horizontal rows (auto in grids), `9:16` thumbnail, `14px` radius (`T`).
- Stack: Thumbnail (`LIVE` + viewer count) → Channel line → 2-line title → Current product mini-card (`40px` desktop / `34px` mobile thumb `T`, 1-line name, discount `%`, sale price).
- Hover lifts thumbnail `translateY(-3px)` with Level-2 shadow.
- Replay cards replace `LIVE` with `다시보기`, show duration at bottom-right, and show original broadcast date (`aired`) under the title (`T`).

### 4.6 Product Card (`N`)

Because `liveon` centers on broadcast cards, Enshora defines a dedicated product card:
- `1:1` image, `14px` radius, `--bg-soft` backing, `object-fit: contain` so packaging is never cropped.
- Stack: Image → `대표상품` badge (when applicable) → 2-line product name → Discount `%` + Sale price → Struck-through original price.
- Omit discount `%` and original price when there is no discount (never display `0%`).
- Sold-out state shows `"품절"` overlay and disables purchase CTA; demo pricing adds `"예시 가격"`.

### 4.7 Live & Replay Player

Desktop pairs a `9:16` stage (`height: min(100dvh - 48px, 860px)`, `22px` radius) with a `380px` right-hand info panel (`24px` gap) (`T`). Below `1024px`, the panel becomes a `68dvh` bottom sheet (`T`).

```text
Desktop                                  Mobile (<=767px)
┌──────────────┐ ┌───────────────────┐   ┌──────────────┐
│ Channel·LIVE │ │ Products | Info   │   │ Channel·LIVE │
│ Title        │ ├───────────────────┤   │ Title        │
│              │ │ Product 1 [대표]   │   │              │
│ Live Chat    │ │ Rec. Reason       │   │ Chat   [Prod]│
│ Current Prod │ │ Product 2         │   │ Current Prod │
│ [Chat Input] │ │                   │   │ [Chat Input] │
└──────────────┘ └───────────────────┘   └──────────────┘
                                          Prod → 68dvh Bottom Sheet
```

- **Aspect Ratio (`N`)**: Default `9:16`. If a landscape 720p stream arrives, display the full frame letterboxed against `--stage-bg` without cropping.
- **Routing (`N`)**: Unlike the template's fullscreen overlay modal, `UI-LIVE-01` and `UI-LIVE-02` are distinct routed pages with unique URLs and browser back-navigation.
- **Current Product Bar**: Bottom white pill (`44px` thumb, name, discount, price `T`; `대표상품` indicator `N`); tapping opens/focuses the product panel.
- **Product Panel**: `76px` thumb, 2-line name, original & sale price `T`, split Cart/Buy actions (`N`; template provides single buy button and marks index-0 as `대표`), ordered strictly by the broadcast's configured display order (`UI-ADMIN-PRODUCT-01`).
- **Recommendation Reason**: Shown **only** to refrigerator-input users `[Decided]` as a single line directly beneath the matching product (e.g., `"냉장고에 없는 재료예요 · 애호박볶음"`).
- **Playback Controls**: Play/pause, mute/volume, and real `<video>` seeking on Replay (replacing template's simulated progress bar); all controls `>= 44×44px` (`N`).

### 4.8 Real-Time Chat

- Consumer overlay (`T`): `13px / 1.4` white text over dark scrim, distinct nickname & message, `"호스트"` badge for host, `#ffd84d` `"나"` for self.
- New messages animate in (`250ms`). If the user scrolls up to read history, pause auto-scroll and display a `"새 채팅 보기"` jump pill (`N`).
- Input bar: `44px` height (`N`; template `42px`) + Send button (template enforces `maxlength="60"`; production limit `[TBD]`).
- Chat connection status renders at the top of the chat region—**never** merged with video stream status.
- Replay (`UI-LIVE-02`) hides the chat input (`N`; template disables it); chat reaction summary exposure is `[TBD]`.

### 4.9 Search Demo (`UI-SEARCH-01`)

- Pre-input: Recommended & recent keyword chips `[Proposed]`.
- Post-input order (`N` layout): Demo Notice Banner (`[Decided]` disclosure; persistent top placement `N`) → Matching Product Results (`대표상품` pinned at top **within matching results only** `[Decided]`) → Related Live Broadcast Results with `대표상품` badge `[Proposed]`.
- Empty result: Show empty-state guidance only; **never** inject unrelated featured products `[Decided]`.

### 4.10 Cart Drawer

- Right-aligned `min(420px, 100%)` slide-over drawer (`0px` panel radius) (`T`).
- Item row: `72px` thumb, channel, product name, price, quantity stepper (`1–99`), delete button.
- Sticky footer: Subtotal, shipping fee, estimated total, full-width `--brand-strong` Order CTA.
- Because `화면설계서_v2.md` defines cart entry points without a dedicated cart/coupon screen, omit template coupon rows until scoped.

### 4.11 Refrigerator & Ingredients (`N`)

- Inventory summary: Single-line strip (`"재료 12개 · 임박 3개"`) with warning color + clock icon for expiring-soon count.
- Ingredient row: Name, quantity, storage zone (`냉장`/`냉동`/`실온`), expiry showing both `D-day` and calendar date (`YYYY-MM-DD`).
- Expiry status: Distinguish `여유 / 임박 / 지남` with text (threshold days `[TBD]`, do not hardcode an unapproved threshold as final).
- Registration (`UI-FRIDGE-02`): Equal-weight choice between `"사진으로 등록"` and `"직접 입력"`.
- Candidate verification: Single-row editable checklist (checkbox, name, quantity, date). Label AI output `"인식한 후보"`—never auto-commit; save only checked items, showing count on CTA (`"재료 5개 저장"`).

### 4.12 Recipe Recommendations (`N`)

- Recommendation card: `4:3` image, title, cook time, `"보유 6 · 부족 2"`, 1-line recommendation reason.
- Match ratio: Lead with text (`"8개 중 6개 보유"`) with a progress bar as secondary visual cue.
- Ingredient groups: Split into Owned (check icon) and Missing (Product Detail, Add to Cart, Linked Live CTAs).
- Cooking steps: Numbered `16px / 1.6` list separated by whitespace and hairlines (no heavy per-step cards).

### 4.13 Forms & Inputs (`N`)

- Height `48px` consumer / `40px` admin (`>= 44px` expanded hit area on touch devices); radius `10px` / `8px`; border `--text-muted` on `--bg-soft` (or `--text-3` on `#ffffff`), focus border `--text`.
- Persistent top labels always visible (never placeholder-only).
- Field-adjacent validation errors state both cause and fix.
- Optional onboarding (`UI-AUTH-03`) marks age/household/diet/goal chips `"선택"` and places `"건너뛰기"` `[Decided]` beside `"저장"`.

### 4.14 Filters, Tabs & Chips

- Category chips: `38px` visual height (`>= 44px` touch target `N`), pill radius, active inverted to `--text` fill / white text (`T`).
- Sort segmented control: `--bg-soft` track, active white `8px`-radius button (`T`).
- Admin filter bar (`N`): Single row above table (search, date range, status) with active-filter count and `"초기화"` reset button.

### 4.15 Admin Common Components (`N`)

- **Navigation Structure**:
  ```text
  전체 라이브 현황              (UI-ADMIN-LIVE-00 — retention pending [Check Point])
  1. 라이브 운영 [Decided]      1-1 방송 송출·실시간 채팅 ↔ 1-2 통계 (preserves broadcast context)
  2. 방송·영상 기록 [Decided]    2-1 스트리밍 영상 관리 / 2-2 지난 통계 (목록·상세·비교)
  3. 상품·라이브 [Proposed]       UI-ADMIN-CATALOG-01/02 · UI-ADMIN-PRODUCT-01
  4. 레시피 관리                목록 / 상세·수정 / 재료·상품 매핑 / 추천 미리보기
  ```
- **Panels**: White fill, `1px solid var(--line)`, `10px` radius, `20px` padding, zero shadow.
- **Tables**: Sticky `40px` header, `56px` rows (`72px` with thumbnails), `14px` text, left-aligned text / right-aligned `tabular-nums` numbers.
- **Row Actions**: Expose one primary action + overflow menu; never hide actions behind hover-only triggers.
- **Unsaved Changes Bar**: Sticky bottom bar (`"저장하지 않은 변경 3건 · 취소 · 저장"`) whenever edits are dirty.
- **Confirmation Modal**: `440px` width, `14px` radius; destructive dialogs name the target item and impact.
- **Dual Connection Pills**: Always display two named badges side by side (`송출 · 연결됨`, `채팅 · 재연결 중`)—never collapse into one "OK" badge.
- **Video Upload Pipeline (`2-1`)**: File select → Metadata → Upload → Validate → Transcode → Complete, showing stage & progress; never claim `"저장 완료"` before storage verification.
- **Live Product Ordering (`3`)**: Left catalog search, right linked products with both drag and Up/Down buttons; `대표상품` selectable **only from linked products** `[Decided]`; show quota (e.g., `1/3`) if a limit is decided; pre-save `"저장 전 미리보기"` search ranking pane.
- **Ingredient Mapping (`4`)**: Single row `원본 재료명 → 표준 재료명 → 연결 상품` with explicit `연결됨 / 미연결 / 중복` status.

### 4.16 Toast & Persistent Alerts

- Bottom-center dark toast (`rgba(17,18,20,.94)`, `12px` radius, `14/600`, one at a time) (`T`). Duration `2.4s` (`T`), extended to `>= 5s` when an action button is present (`N`).
- Actionable failures (save failed, connection lost, upload failed) must persist inline at the affected region—never toast-only.

---

## 5. Layout, Spacing & Page Shells

### 5.1 Spacing Scale

Base unit `4px`. New Enshora components use only `4, 8, 12, 16, 20, 24, 32, 40, 48, 64px` (`N`). Reused template components may keep their existing `10, 14, 18, 22px` values without propagating them to new UI.

| Region | Desktop | Mobile (`<=767px`) | Origin |
|---|---|---|---|
| Consumer Max Width (`--max`) | `1280px` | `100%` | `T` |
| Container Horizontal Padding | `40px` (`<=1023px`: `24px`) | `16px` | `T` |
| Section Vertical Spacing | `52px` *(soft sections `.section--soft`: `48px` internal vertical padding)* | `40px` *(soft sections: `36px`)* | `T` |
| Section Heading to Content | `18px` | `18px` | `T` |
| Card Grid Row / Column Gap | `32px` / `16px` | `24px` / `10px` | `T` |
| Horizontal Row Card Gap | `16px` | `10px` | `T` |

### 5.2 Border Radii

| Token | Value | Usage | Origin |
|---|---|---|---|
| `--radius-badge` | `5px` | Badges | `TL` |
| `--radius-sm` | `8px` | Small thumbs, admin buttons & inputs | `TL` |
| `--radius-md` | `10px` | Consumer inputs, secondary buttons, admin panels | `TL` |
| `--radius` | `14px` | Broadcast & product cards, confirmation modals *(Cart drawer panel is `0px`)* | `T` |
| `--radius-lg` | `16px` | Search dropdown, wide feature cards | `TL` |
| `--radius-stage` | `22px` | Player stage, side panel, mobile bottom sheet (`22px 22px 0 0`) | `TL` |
| `--radius-pill` | `999px` | Chips, search input, primary pill buttons (unifies template `15–26px` pills) | `N` |

### 5.3 Page Shells

| Shell | Structure | Screens |
|---|---|---|
| Discovery | Header + `1280px` main + Footer | Home, Products, Search Demo, Fridge, Recipes |
| Viewing | `9:16` stage + `380px` panel | Live Detail, Replay Detail |
| Product Detail | 2-column gallery / info + sticky buy bar on mobile | Product Detail |
| Focused Form | Centered single column, `max-width: 440px` | Sign Up, Login, Optional Onboarding, Admin Login (`UI-ADMIN-AUTH-01`), Admin Unauthorized (`UI-ADMIN-AUTH-02`) |
| Admin Shell (`N`) | `240px` left nav + fluid workspace (`max-width: 1440px`, `24px` gutter) | Authenticated `/admin` screens (excluding `UI-ADMIN-AUTH-01` and `UI-ADMIN-AUTH-02`) |
| Admin Split Ops (`N`) | 2-column operational workspace inside Admin Shell | `1-1`, `3`, Ingredient Mapping, Recommendation Preview |

---

## 6. Elevation & Motion

### 6.1 Elevation & Z-Index

Reserve shadows for floating or interactive elevated layers; separate static cards with whitespace or `1px solid var(--line)`.

| Level | Shadow | Usage | Origin |
|---|---|---|---|
| `0` | None | Default cards (`T`), admin panels (`N`) | `T` / `N` |
| `1` | `0 4px 16px rgba(0, 0, 0, .16)` | Horizontal row scroll arrows | `T` |
| `2` | `0 14px 30px rgba(0, 0, 0, .14)` | Card hover lift | `T` |
| `3` | `0 12px 40px rgba(0, 0, 0, .14)` | Search dropdown, menus | `T` |
| `4` | `0 30px 80px rgba(0, 0, 0, .50)` | Player stage over dark backdrop | `T` |

**Z-Index Stack**: Header `50` (`T`) → Player `100` (`T`) → Cart Drawer `120` (`T`) → Admin Modal `140` (`N`) → Toast `200` (`T`).

### 6.2 Motion

Standard easing: `--ease: cubic-bezier(.2, .8, .2, 1)` (`T`).

| Interaction | Duration | Origin |
|---|---|---|
| Hover & color transitions | `150ms` *(card hover `250ms`, header border `200ms`)* | `T` |
| Chat entry & player fade-in | `250ms` | `T` |
| Drawer & bottom sheet open | `350ms` | `T` |
| Drawer & bottom sheet close | `220ms` (`ease-in`) | `N` |
| Hero card switch | `400ms` *(tightened from template `750ms`)* | `N` |
| Hero auto-advance | `5s` interval (paused on hover/player open `T`) | `T` |

- Add an explicit **Pause/Play button** to the Hero Carousel so keyboard and touch users can pause auto-advance (`N`).
- Thumbnail zoom (Ken Burns) runs only on hover, active hero card, or active playback (`T`).
- Under `@media (prefers-reduced-motion: reduce)`, disable auto-advance, Ken Burns zoom, and live-dot pulse (`T`).
- Admin metric updates must **never** roll or flash numbers; communicate freshness via the aggregation timestamp (`N`).

---

## 7. Do's & Don'ts

### Do
- Open Home (`UI-HOME-01`) with active live broadcasts above all secondary modules.
- Let video and product photography carry color while keeping surrounding UI monochrome.
- Keep consistent price order everywhere: **Discount `%` → Sale Price → Original Price**.
- Display numerator, denominator, and aggregation timestamp alongside ratios `[Proposed]`.
- Keep video stream and chat connection indicators visibly separated.

### Don't
- Gate signup, live viewing, or checkout behind refrigerator registration.
- Insert unrelated featured products into search results or empty states.
- Use pink-red for section headings, standard links, or decorative backgrounds.
- Present simulated viewer spikes, bot chat messages, or fake purchase toasts as real activity.
- Drift into beige/cream backgrounds, purple gradients, full-page gradients, or left-stripe callout boxes.
- Rely on color alone to communicate operational or expiry status.
- Include unverified health or medical efficacy claims in supplement copy.

---

## 8. Responsive Behavior

Consumer breakpoints match `design_templete.zip` (`T`):

| Width | Broadcast / Product Grid | Key Layout Shifts |
|---|---|---|
| `>= 1201px` | 5 columns *(template also uses 6-col clips, 3-col deals)* | Full desktop layout; `40px` container padding |
| `1024–1200px` | 4 columns | Side-by-side desktop player preserved |
| `768–1023px` | 3 columns | 1-col hero (stage above copy); player panel becomes `68dvh` bottom sheet; `24px` padding |
| `<= 767px` | 2 columns | 2-row header (`56px` utility + `44px` GNB), collapsible search, row arrows hidden, fullscreen `100vw × 100dvh` player |

- **Admin Responsive (`N`)**: Desktop-first. At `1024–1200px`, collapse left nav to a `72px` icon + short-label rail. At `<=1023px`, convert nav to a slide-out drawer and stack 2-column ops views vertically (`1-1` stacks as Stream → Chat → Current Product). Tables scroll horizontally with a sticky first column—never silently drop columns.
- **Touch & Safe Areas**: Minimum `44×44px` touch target for all interactive controls (expand hit areas of template `30px` follow, `30×28px` stepper, `28px` delete, and visually `40px` admin buttons/inputs on touch devices `N`). Respect `env(safe-area-inset-top/bottom)` on mobile fullscreen player and sticky mobile buy bar (`UI-PRODUCT-02`), adding matching bottom padding to page content.

---

## 9. Operational States, Provenance & Copy

### 9.1 Six Required Operational States (System Verification Scope)

Every state screen follows **Why this happened → What you can do next** (`32px` icon, `16/700` title, `14px` description, max 2 CTAs).

| State | Visual & Behavioral Rule | Sample Korean Copy (`N`) |
|---|---|---|
| **Loading** | Geometry-matched `--bg-soft` skeleton; add copy if `> 1s` | `"라이브를 불러오고 있어요"` |
| **Empty** | Distinct copy per cause; never trap user | No live: `"지금 진행 중인 라이브가 없어요"` / `다시보기 보기`<br>Empty search: `"'두유' 검색 결과가 없어요"` (no featured injection)<br>No fridge: `"재료를 입력하면 레시피를 추천해 드려요"` / `재료 입력 · 라이브 보기`<br>No recipe: `"지금 재료로 추천할 레시피가 없어요"` / `재료 추가 · 라이브 보기` |
| **Error** | Inline `--danger-bg` alert + retry; preserve user input | Fetch: `"라이브를 불러오지 못했어요"` / `다시 시도`<br>Upload: `"영상 변환에 실패했어요"` / `다시 시도`<br>Save: `"저장하지 못했어요. 입력한 내용은 그대로 있어요"` |
| **Unauthorized (403)** | Dedicated `UI-ADMIN-AUTH-02`; zero admin DOM | `"관리자 권한이 필요해요"` / `홈으로` |
| **Disconnected** | Independent video vs. chat banners; preserve chat draft | Video: `"영상 연결이 끊겼어요. 다시 연결하고 있어요"`<br>Chat: `"채팅에 다시 연결하고 있어요. 영상은 계속 볼 수 있어요"` |
| **Data Delayed** | Retain last snapshot + warning badge & timestamp | `"집계가 늦어지고 있어요. 14:05 기준"` |

**Unified Connection Vocabulary (`N`)**: Use the exact same 5 terms across consumer and admin UIs: `연결 전 · 연결 중 · 연결됨 · 재연결 중 · 연결 끊김`.

### 9.2 Demo Data Provenance Indicator (`[Decided]` Policy, `N` UI Treatment)

Separate from the six runtime states above, demo provenance is a persistent policy indicator (`[Decided]`):
- **Search Demo (`UI-SEARCH-01`)**: Show above results (`N` copy/placement): `"데모 화면이에요. 이미지·가격·할인은 예시입니다."`
- **Admin Statistics (`1-2`, `2-2`)**: Show `"데모"` badge next to title (`N`). When a meaningful demo aggregation timestamp exists, display both the timestamp and `"데모 데이터"` label rather than hiding freshness; if no timestamp exists, show `"데모 데이터"`. Even if an info banner is dismissible, the `"데모"` badge remains visible.

### 9.3 Voice, Tone & Action Labels (`N`)
- **Tone**: Concise Korean `-요`체 on consumer surfaces; noun labels + brief factual guidance on admin surfaces. No urgency/FOMO copy (`"지금 안 사면 끝!"`).
- **Consistent Action Labels**: Always reuse `장바구니 담기`, `바로 구매`, `재료 추가`, `레시피 찾기`, `다시 시도`.
- **Locale Formatting**: `ko-KR` currency (`38,000원`), compact Korean counts (`1.2만`) on consumer cards, exact `tabular-nums` integers in admin analytics.

---

## 10. Metrics & Data Visualization

### 10.1 KPI Display Format

```text
상품 클릭률
12.4%
124명 클릭 / 1,000명 입장
14:05 기준                        ← illustrative format
```

- Display ratios with numerator, denominator, and aggregation timestamp `[Proposed]`.
- Zero denominator renders `"집계 전"` (not `0%`); missing values render `"데이터 없음"` (`N`).
- Show period deltas with sign and unit (`▲ 3.2%p` for ratio differences, always naming the comparison baseline `N`).
- Lay out summary KPIs in a clean horizontal row without decorative gradients or oversized icons.

### 10.2 Official Metric Definitions (`화면설계서_v2.md` Appendix A)

| Metric | Formula | Required Footnote / Rule |
|---|---|---|
| **Chat Keyword Ratio** | `Messages containing keyword / Total chat messages × 100` | Must note: *"한 채팅이 여러 키워드에 집계되어 합계가 100%를 넘을 수 있어요"* |
| **Product CTR** | `Users who clicked a product / Users who entered live × 100` | User-based denominator |
| **Traffic Source Share** | `Product clicks from specific source / Total product clicks × 100` | Click-based denominator; **never** label as "클릭률" (CTR) |

### 10.3 Chart Specifications (`N`)

| Dataset | Visualization | Rules |
|---|---|---|
| Viewer / Chat / Product Trends | Vertically stacked small-multiple line charts sharing one time axis | **No dual Y-axes** (units differ) |
| Keyword Ratios | Sorted horizontal bar chart | **No pie chart** (multi-keyword totals can exceed 100%) |
| Sentiment Ratios | Single 100% stacked horizontal bar + per-item `%` and count | Always pair color with label |
| Product Funnel | Horizontal bars (`입장 → 클릭 → 장바구니 → 구매`) | Show count + step-to-step conversion `%` |
| Broadcast / Period Comparison | Grouped bars or lines (max 3 targets) | Use black/blue/gray + solid/long-dash/dot line styles |

- **Fixed Series Colors**: Viewers `#111214`, Chat `#1f5fd1`, Product Response `#d6174a` (consistent across all screens).
- **Fixed Sentiment Colors**: Positive `#1f5fd1`, Neutral `#8b8f97`, Negative `#b42318`.
- **Chart Chrome**: `2px` strokes, horizontal `--line` gridlines only, `12px --text-muted` axis labels, keyboard-inspectable values, and an accompanying data table.

---

## 11. Screen-by-Screen Blueprint (28 Screens)

### 11.1 Wireframe Authoring Convention (`화면설계서_v2.md`)
Each screen in `wireframe-v2.html` uses grayscale layout boxes (no final colors/photos) ordered as `Page Title | Screen ID | Author | Date`, `Screen Path`, two-column `Wireframe (numbered markers)` + `Description`, and `Check Point`. State variants sit inside each screen's frame. Descriptions follow: display content → input limits → user action & result → conditions/branches → error handling → related screens/policies.

### 11.2 Consumer & Member Screens (14 Screens)

#### `01_사용자_홈`
| Screen ID | Title | Source Path (`Proposed URL`) | Elements & Approval Status | Key States & Check Point |
|---|---|---|---|---|
| `UI-HOME-01` | 홈 | `/` (`/`) | `[1]` 상단 바 `[Proposed]` · `[2]` 진행 중 라이브 `[Decided]` · `[3]` 다시보기·상품 `[Proposed]` · `[4]` 냉장고 맞춤 영역 (입력자만 추천, 미입력자는 입력 안내만) `[Decided]` · `[5]` 상태 화면 `[Proposed]` | States: 라이브 없음, 로딩, 조회 실패. **CP**: 섹션 순서·냉장고 노출 방식 (이자연 확정) |

#### `02_사용자_라이브`
| Screen ID | Title | Source Path (`Proposed URL`) | Elements & Approval Status | Key States & Check Point |
|---|---|---|---|---|
| `UI-LIVE-01` | 라이브 상세 | `홈 > 라이브` (`/live/{id}` `[Proposed]`) | `[1]` 720p 라이브 영상·연결 상태 `[Decided]` · `[2]` 현재 상품·대표상품 배지·구매 `[Proposed]` · `[3]` 방송 상품 목록·순서 `[Proposed]` · `[4]` WebSocket 실시간 채팅·재연결 `[Decided]` · `[5]` 추천 이유 (냉장고 입력자만) `[Decided]` | States: 영상 끊김, 채팅 끊김, 로딩. **CP**: 비로그인 채팅·구매 허용 여부 `[TBD]` |
| `UI-LIVE-02` | 다시보기 상세 | `홈 > 다시보기` (`/replay/{id}` `[Proposed]`) | `[1]` 다시보기 영상·재생 위치·화질 `[Decided]` · `[2]` 방송 정보·상품 목록 `[Proposed]` · `[3]` 채팅 반응 요약 `[TBD]` · `[4]` 상품 클릭·구매 `[Proposed]` | States: 재생 실패, 로딩. **CP**: 공개 기간·채팅 요약 노출 여부 `[TBD]` |

#### `03_사용자_상품`
| Screen ID | Title | Source Path (`Proposed URL`) | Elements & Approval Status | Key States & Check Point |
|---|---|---|---|---|
| `UI-PRODUCT-01` | 상품 목록 | `홈 > 상품` (`/products` `[Proposed]`) | `[1]` 검색 데모 진입 `[Decided]` · `[2]` 카테고리·정렬 `[Proposed]` · `[3]` 상품 카드·대표상품 배지 `[Proposed]` · `[4]` 상태 화면 `[Proposed]` | States: 결과 없음, 조회 실패. **CP**: 실제 상품 목록과 검색 데모 경계 `[TBD]` |
| `UI-SEARCH-01` | 검색 데모 | `홈·상품 > 검색` (`/search?q=` `[Proposed]`) | `[1]` 검색 입력·추천/최근어 `[Proposed]` · `[2]` 데모 안내 `[Decided]` · `[3]` 일치 상품 결과 (일치 결과 내 대표상품 상단) `[Decided]` · `[4]` 연결 방송 결과·대표상품 배지 `[Proposed]` · `[5]` 빈 결과 (무관한 대표상품 미삽입) `[Decided]` | States: 입력 전, 결과 없음. **CP**: 대표상품 수·적용 범위 (이자연 확정) |
| `UI-PRODUCT-02` | 상품 상세 | `상품 목록·라이브·레시피 > 상품` (`/products/{id}` `[Proposed]`) | `[1]` 상품 정보·재고 `[Proposed]` · `[2]` 추천 이유 (레시피 부족 재료 **또는** 라이브 연결 이유) `[Proposed]` · `[3]` 만족도·재구매 `[TBD]` · `[4]` 장바구니·바로 구매 `[Proposed]` | States: 품절, 조회 실패. **CP**: 실제 가격·재고·결제 범위 `[TBD]` |

#### `04_사용자_냉장고`
| Screen ID | Title | Source Path (`Proposed URL`) | Elements & Approval Status | Key States & Check Point |
|---|---|---|---|---|
| `UI-FRIDGE-01` | 내 냉장고 | `홈 > 냉장고` (`/fridge` `[Proposed]`) | `[1]` 재고 요약 (총 수·임박 수) `[Proposed]` · `[2]` 재료 목록 (재료명·수량·보관 위치·유통기한; 임박순 정렬 `N`) `[Proposed]` · `[3]` 재료 추가 진입 `[Proposed]` · `[4]` 레시피 찾기 `[Decided]` | States: 재료 없음, 조회 실패. **CP**: 사진 인식 범위 `[TBD]` |
| `UI-FRIDGE-02` | 재료 등록·후보 확인 | `내 냉장고 > 재료 추가` (`/fridge/add` `[Proposed]`) | `[1]` 사진·직접 입력 선택 `[Proposed]` · `[2]` 후보 목록·수량·날짜 `[Proposed]` · `[3]` 선택 해제·수정 `[Proposed]` · `[4]` 확인 항목만 저장·실패 표시 `[Proposed]` | States: 인식 중, 인식 실패, 저장 실패. **CP**: 사진 인식 정확도·수정 범위 `[TBD]` |

#### `05_사용자_레시피추천`
| Screen ID | Title | Source Path (`Proposed URL`) | Elements & Approval Status | Key States & Check Point |
|---|---|---|---|---|
| `UI-RECIPE-01` | 맞춤 레시피 추천 | `냉장고 > 레시피` (`/recipes` `[Proposed]`) | `[1]` 추천 목록 (시간·보유/부족 수) `[Decided]` · `[2]` 추천 이유 `[Proposed]` · `[3]` 부족 재료 상품·라이브 `[Decided]` · `[4]` 추천 없음 이동 `[Proposed]` | States: `UI-RECIPE-03` 전환. **CP**: 레시피 데이터 출처 `[TBD]` |
| `UI-RECIPE-02` | 레시피 상세 | `추천 목록 > 레시피` (`/recipes/{id}` `[Proposed]`) | `[1]` 레시피 정보·충족도 `[Proposed]` · `[2]` 보유 재료 `[Decided]` · `[3]` 부족 재료 (상품·장바구니) `[Decided]` · `[4]` 조리 순서 `[Proposed]` | States: 연결 상품 없음, 조회 실패. **CP**: 레시피 원문·이미지 사용 범위 `[TBD]` |
| `UI-RECIPE-03` | 추천 없음·냉장고 미입력 | `레시피 > 추천 없음` (`/recipes/empty` `[Proposed]`) | `[1]` 미입력 vs. 추천 없음 구분 문구 `[Proposed]` · `[2]` 재료 입력 이동 `[Decided]` · `[3]` 라이브 보기 이동 `[Decided]` | State screen itself. **CP**: 안내 문구·대체 추천 여부 `[TBD]` |

#### `06_회원`
| Screen ID | Title | Source Path (`Proposed URL`) | Elements & Approval Status | Key States & Check Point |
|---|---|---|---|---|
| `UI-AUTH-01` | 회원가입 | `상단 바 > 회원가입` (`/signup` `[Proposed]`) | `[1]` 아이디 `[TBD]` · `[2]` 비밀번호 `[TBD]` · `[3]` 이메일 `[TBD]` · `[4]` 가입 동작 (온보딩 또는 홈) `[Proposed]` | States: 중복, 형식 오류, 가입 실패. **CP**: 필수 정보·인증 방식 (이자연 확정) |
| `UI-AUTH-02` | 로그인 | `상단 바 > 로그인` (`/login` `[Proposed]`) | `[1]` 아이디·비밀번호·인접 오류 `[Proposed]` · `[2]` 로그인 (이전 화면 또는 홈) `[Proposed]` · `[3]` 가입 진입 `[Proposed]` | States: 로그인 실패. **CP**: 소셜 로그인 여부 `[TBD]` |
| `UI-AUTH-03` | 선택형 온보딩 | `회원가입 > 온보딩` (`/onboarding` `[Proposed]`) | `[1]` 연령대·가구 형태 `[TBD]` · `[2]` 식습관·목표 `[TBD]` · `[3]` 건너뛰기 `[Decided]` · `[4]` 저장 → 홈 `[Proposed]` | States: 저장 실패. **CP**: 수집 항목 (이자연 확정) |

### 11.3 Admin Operations Console (`/admin`, 14 Screens)

**`/admin` Entry Routing Rule**:
- Additional admin auth gate & blocking regular users with zero admin DOM `[Decided]`: Unauthenticated → `UI-ADMIN-AUTH-01`; Authenticated non-admin → `UI-ADMIN-AUTH-02`.
- Post-auth landing `[Proposed]` / `[TBD]`: Authenticated admin → `UI-ADMIN-LIVE-00` (`[Proposed]`; retention of `UI-ADMIN-LIVE-00` is pending 이자연 approval; fallback directly to `UI-ADMIN-LIVE-01` if removed is `N`).

#### `07_관리자_인증`
| Screen ID | Title | Source Path (`Proposed URL`) | Elements & Approval Status | Key States & Check Point |
|---|---|---|---|---|
| `UI-ADMIN-AUTH-01` | 관리자 로그인 | `/admin` (`/admin` `[Decided entry]`) | `[1]` 관리자 추가 인증·실패 이유 `[Decided]` · `[2]` 전체 현황 진입 `[Proposed]` · `[3]` 일반 계정 구분 보안 안내 `[Proposed]` | States: 인증 실패. **CP**: 추가 인증 방식 `[TBD]` |
| `UI-ADMIN-AUTH-02` | 권한 없음 | `/admin > 권한 없음` (`/admin/forbidden` `[Proposed]`) | `[1]` 차단 안내 `[Decided]` · `[2]` 홈 이동 `[Proposed]` · `[3]` 관리자 메뉴·데이터 비노출 `[Decided]` | State screen itself. **CP**: 없음 |

#### `08_관리자_라이브운영`
| Screen ID | Title | Source Path (`Proposed URL`) | Elements & Approval Status | Key States & Check Point |
|---|---|---|---|---|
| `UI-ADMIN-LIVE-00` | 전체 라이브 현황 | `/admin` (`/admin` `[Proposed landing]`) | `[1]` 요약 지표 (방송 수·전체 시청자·전체 채팅·연결 이상 수) `[Proposed]` · `[2]` 방송 목록 (방송명·상태·시청자·현재 상품·연결 상태) `[Proposed]` · `[3]` 방송 선택 → `1-1` `[Proposed]` · `[4]` 통계 진입 → `1-2` `[Proposed]` | States: 방송 없음, 데이터 지연. **CP**: 화면 유지 여부 (이자연 확정) |
| `UI-ADMIN-LIVE-01` | 1-1 방송 송출·실시간 채팅 | `/admin > 1. 라이브 운영 > 1-1` (`/admin/live/{id}/ops` `[Proposed]`) | `[1]` 방송 선택·상태 (방송명·상태·시청자·마지막 갱신 시각; `1-1 ↔ 1-2` 양방향 전환은 프로세스 플로우 기준) `[Decided]` · `[2]` 720p 실제 송출 미리보기·연결 상태 `[Decided]` · `[3]` 현재 상품·**대표상품 여부** `[Proposed]` · `[4]` WebSocket 실시간 채팅·입력·재연결 `[Decided]` · `[5]` 채팅 운영 (공지 고정·숨김/삭제·신고) `[Proposed]` · `[6]` 송출·채팅 연결 상태 분리 `[Proposed]` *(System Verification required)* | States: 송출 끊김, 채팅 끊김. **CP**: 송출 제어·채팅 운영 범위 (이자연 확정) |
| `UI-ADMIN-LIVE-02` | 1-2 통계 | `/admin > 1. 라이브 운영 > 1-2` (`/admin/live/{id}/stats` `[Proposed]`) | `[1]` 핵심 지표 (접속자·누적 입장·채팅·상품 클릭·장바구니·구매) `[Decided]` · `[2]` 시간 구간별 추이 그래프 `[Proposed]` · `[3]` 채팅 분석 (키워드·감성 비율 + 분모) `[Decided]` · `[4]` 상품 퍼널 (입장→클릭→장바구니→구매) `[Proposed]` · `[5]` 데이터 상태 (집계 시각·지연·데모 여부) `[Proposed]` | States: 집계 전, 지연, 데모. **CP**: 갱신 주기·중복 제거 기준 `[TBD]` |

#### `09_관리자_영상기록`
| Screen ID | Title | Source Path (`Proposed URL`) | Elements & Approval Status | Key States & Check Point |
|---|---|---|---|---|
| `UI-ADMIN-STREAM-01` | 2-1 스트리밍 영상 관리 | `/admin > 2. 방송·영상 기록 > 2-1` (`/admin/streams` `[Proposed]`) | `[1]` 영상 목록 `[Decided]` · `[2]` 검색·필터 `[Proposed]` · `[3]` 영상 등록·미리보기·진행률 `[Decided]` · `[4]` 수정·교체·삭제 확인 `[Decided]` · `[5]` 업로드·검증·변환·실패 상태 `[Proposed]` | States: 4단계 처리·실패. **CP**: 형식·용량·길이 상한·저장 경로 `[TBD]` |
| `UI-ADMIN-REPORT-01` | 2-2 지난 방송 목록 | `/admin > 2. 방송·영상 기록 > 2-2` (`/admin/reports` `[Proposed]`) | `[1]` 기간·검색어 `[Decided]` · `[2]` 방송 요약 목록 `[Decided]` · `[3]` 상세 진입 `[Proposed]` · `[4]` 비교 대상 선택 `[Proposed]` | States: 결과 없음, 조회 실패. **CP**: 기간 기준·기본 조회 범위 `[TBD]` |
| `UI-ADMIN-REPORT-02` | 방송 상세 분석 | `지난 방송 목록 > 상세` (`/admin/reports/{id}` `[Proposed]`) | `[1]` 핵심 지표 (**입장·채팅·상품 클릭·구매** + 분모) `[Decided]` · `[2]` 시간 추이 `[Proposed]` · `[3]` 상품별 성과 `[Proposed]` · `[4]` 채팅 분석 (**키워드 비율**·질문 유형) `[Decided]` · `[5]` 다시보기 연결 `[Proposed]` | States: 일부 데이터 없음. **CP**: 지표 정의·누락 표시 방식 `[TBD]` |
| `UI-ADMIN-REPORT-03` | 누적·기간 비교 | `지난 통계 > 비교` (`/admin/reports/compare` `[Proposed]`) | `[1]` 비교 대상 선택 `[Decided]` · `[2]` 비교 지표 `[Proposed]` · `[3]` 추이 그래프 `[Proposed]` · `[4]` 중복 제거·집계 범위 기준 표시 `[Proposed]` | States: 대상 미선택, 데이터 부족. **CP**: 기본 비교 기간 `[TBD]` |

#### `10_관리자_라이브상품`
| Screen ID | Title | Source Path (`Proposed URL`) | Elements & Approval Status | Key States & Check Point |
|---|---|---|---|---|
| `UI-ADMIN-CATALOG-01` | 상품 목록·방송 연결 | `/admin/catalog/products` `[Proposed]` | `[1]` 상품명·코드 검색 `[Proposed]` · `[2]` 채널·판매 상태 필터 `[Proposed]` · `[3]` 상품 코드·이름·채널·판매가·재고·상태 `[Proposed]` · `[4]` 등록 후 목록 이동 `[Proposed]` · `[5]` 기존 상품 방송 연결·재시도 `[Proposed]` · `[6]` 비활성화·복구 확인 `[Proposed]` | States: 결과 없음, 조회 실패, 비활성 상품, 연결 실패. **CP**: 비활성 상품이 현재 방송에 연결된 경우의 표시·판매 규칙 `[TBD]` |
| `UI-ADMIN-CATALOG-02` | 상품 등록·수정 | `/admin/catalog/products/new`, `/admin/catalog/products/{id}/edit` `[Proposed]` | `[1]` 채널·상품 코드·상품명 `[Proposed]` · `[2]` 정가·할인율·서버 판매가 미리보기 `[Proposed]` · `[3]` 등록 때만 초기 재고(0 허용) `[Proposed]` · `[4]` 일반 수정에서 재고 제외 `[Proposed]` · `[5]` 상품 저장 후 별도 방송 연결 `[Proposed]` | States: 저장 전, 저장 성공, 필드 오류, 상품 코드 중복, 연결 재시도. **CP**: 상품 이미지·배송 입력 필수 여부 `[TBD]` |
| `UI-ADMIN-PRODUCT-01` | 3 라이브 상품 등록 | `/admin > 3. 라이브 상품` (`/admin/products` `[Proposed]`) | `[1]` 방송 선택 `[Decided]` · `[2]` 상품 검색·목록 `[Decided]` · `[3]` 연결·제외·노출 순서 `[Decided]` · `[4]` 대표상품 지정 (**연결된 상품 중에서만**) `[Decided]` · `[5]` 저장 전 검색 미리보기 `[Proposed]` · `[6]` 저장 결과·반영 범위 `[Proposed]` | States: 연결 상품 없음, 저장 실패. **CP**: 대표상품 수·마스터 등록 범위 `[TBD]` |

#### `11_관리자_레시피관리`
| Screen ID | Title | Source Path (`Proposed URL`) | Elements & Approval Status | Key States & Check Point |
|---|---|---|---|---|
| `UI-ADMIN-RECIPE-01` | 레시피 목록 | `/admin > 4. 레시피 관리` (`/admin/recipes` `[Proposed]`) | `[1]` 검색·필터 `[Proposed]` · `[2]` 레시피 목록 `[Decided]` · `[3]` 상세 진입 `[Proposed]` | States: 결과 없음, 조회 실패. **CP**: 레시피 데이터 출처 `[TBD]` |
| `UI-ADMIN-RECIPE-02` | 레시피 상세·수정 | `레시피 목록 > 상세` (`/admin/recipes/{id}` `[Proposed]`) | `[1]` 기본 정보 수정 `[Proposed]` · `[2]` 원본·표준 재료 목록 `[Decided]` · `[3]` 필수값·중복 저장 검증 `[Proposed]` | States: 필수값 누락, 중복 재료. **CP**: 수정 권한·원본 보존 방식 `[TBD]` |
| `UI-ADMIN-RECIPE-03` | 재료·상품 매핑 | `레시피 상세 > 매핑` (`/admin/recipes/mapping` `[Proposed]`) | `[1]` 표준 재료·단위 `[Decided]` · `[2]` 상품 검색·연결·해제 `[Decided]` · `[3]` 미연결·중복 상태 `[Proposed]` | States: 미연결, 중복, 저장 실패. **CP**: 매핑 담당·검수 기준 `[TBD]` |
| `UI-ADMIN-RECIPE-04` | 추천 미리보기 | `레시피 관리 > 미리보기` (`/admin/recipes/preview` `[Proposed]`) | `[1]` 테스트 재고 입력 `[Proposed]` · `[2]` 추천 순위·이유 `[Decided]` · `[3]` 부족 재료 상품·라이브 `[Decided]` · `[4]` 기대 불일치 검증 결과 `[Proposed]` | States: 실행 전, 추천 없음. **CP**: 추천 규칙·검증 기준 `[TBD]` |

---

## 12. Accessibility & System Verification

### 12.1 Accessibility Standards
- **Contrast**: Body text `>= 4.5:1`; large text and meaningful UI graphics `>= 3.0:1` (enforced via `--brand-strong` and `--text-muted`).
- **Keyboard & Focus**: Full keyboard access, visible `:focus-visible` ring, `Escape` layered dismissal (`T`: Cart → Bottom Sheet → Search; on routed `UI-LIVE-01`/`02` pages, `Escape` dismisses open overlays only and does not force-leave the route `N`), Up/Down buttons alongside drag-reorder (`N`), focus trap + focus restoration on all modals, drawers, and bottom sheets (upgrading template `#cart` which lacks `aria-modal` and focus restoration `N`).
- **Semantics (`N` upgrades over `T`)**: Render interactive cards as proper `<a>` or `<button>` elements rather than clickable `<article>` containers; label icon-only buttons with state (`"장바구니, 상품 3개"`); sync `aria-selected` on player panel tabs (`[data-ptab]`); add keyboard seeking (`ArrowLeft`/`ArrowRight`) and `aria-valuemin/max/now` to replay progress slider (`#stProgress`).
- **Media & Live Regions**: Do not auto-read every incoming chat message to screen readers (`aria-live="off"` `T`); announce only connection loss/recovery. Provide play/pause/volume controls, forbid unmuted autoplay, and verify replay caption requirements. Provide descriptive `alt` text on product and recipe images, and ensure zero clipping/overlap at `200%` text zoom.

### 12.2 System Verification Checklist (`화면설계서_v2.md`)
1. **Admin Permissions**: Regular users cannot access `/admin` routes or data.
2. **Live & Chat**: Video and chat connection states display separately and recover on reconnect.
3. **Featured Products**: After saving featured products, Admin Search Preview (`UI-ADMIN-PRODUCT-01`) and Consumer Search Demo (`UI-SEARCH-01`) produce identical search rankings.
4. **Search Scope**: Unrelated featured products are never injected into search results or empty states.
5. **Statistics**: Keyword ratio and product CTR denominators match Section 10.2 (`화면설계서_v2.md` Appendix A).
6. **Video Files**: Failed uploads/deletions accurately surface remaining file and metadata state.
7. **Recommendation Linkage**: Fridge ingredients → Recipe ingredients → Linked products/lives resolve end-to-end.
8. **State Screens**: All six operational states (loading, empty, error, unauthorized, disconnected, data delayed) are visually distinct.

---

## 13. Template Migration & Deferred Scope

### 13.1 Inherited Directly (`T`)
Monochrome + pink-red hierarchy, `Pretendard`, `9:16` broadcast cards, hero card layout, player + `380px` panel, mobile `68dvh` bottom sheet, `min(420px, 100%)` cart drawer, chips/sort/toast, responsive breakpoints. *(Legacy `?watch={id}` deep links from `liveon` may redirect to `/live/{id}` if needed `N`.)*

### 13.2 Adapted for Enshora
| Template (`liveon`) | Enshora |
|---|---|
| `라이브온` brand & `ON` mark | `Enshora` wordmark (`20/800`) until logo is finalized |
| 9 general product categories + All (`전체`) | Food & supplements |
| Broadcast-oriented search results (matching titles, products, channels, categories) | Product results first, then linked live broadcasts |
| Small-text `--brand`, `--live`, `--text-3` | `--brand-strong`, `--text-muted` (WCAG AA) |
| Functional UI emojis | Linear 24px icons |
| Emoji + animated gradient fallback | Solid theme fill + linear icon |
| Fullscreen overlay modal player | Routed detail pages (`UI-LIVE-01`, `UI-LIVE-02`) |
| Random simulated chat, viewer jitter, simulated purchase chat events | Real WebSocket/API data or explicit Demo labeling |

### 13.3 Deferred (Present in Template, Excluded from v2.0 Scope)
Do **not** implement until explicitly added to `화면설계서`:
`숏클립` · `라이브 예고/알림` · `혜택/쿠폰` · `할인율 TOP` · `채널 팔로우` · `좋아요/하트 효과` · `공유` · `위아래 방송 넘기기`.

### 13.4 Image Policy
- Real commercial products must use genuine product photos (never generic stock substitutes).
- Demo ingredient/recipe photos must use verified licenses with attribution recorded locally (template Pexels credits are in `CREDITS.md`).
- Self-host assets rather than hotlinking external CDNs in production.
- Aspect ratios: Broadcasts `9:16` (`T`), Products `1:1` (`object-fit: contain` `N`), Recipes `4:3` (`N`).

---

## 14. Open Questions & Discovered Gaps

### 14.1 Carried Over from `화면설계서_v2.md` (`[TBD]` / Check Points)
- **Home**: Section ordering, refrigerator module placement.
- **Live & Replay**: Guest chat/purchase permissions, replay retention period, replay chat summary exposure, Redis vs. Kafka chat transport.
- **Products & Search**: Boundary between real Product List and Search Demo, real pricing/inventory/checkout scope, satisfaction/repurchase display, featured-product count & product master scope.
- **Fridge & Recipes**: Photo recognition scope/accuracy, manual edit scope, recipe data source & original text/image usage scope, empty-state copy & alternative recommendations.
- **Members**: Required signup fields, auth method, social login, optional onboarding fields.
- **Admin**: Additional auth mechanism, overview screen (`UI-ADMIN-LIVE-00`) retention, stream start/stop & chat moderation scope, KPI definitions, refresh interval, deduplication, missing-data rules, default query/comparison periods, video format/size/duration/storage limits, recipe edit permissions/original preservation/mapping QA/recommendation rules.

### 14.2 Gaps Discovered During Design Synthesis (`N`)

| Gap | Reason | Interim Rule Until Decided |
|---|---|---|
| Enshora Logo | Absent from both source files | Text wordmark `"Enshora"` (`20/800`) |
| Video Orientation | Spec defines 720p but not portrait vs. landscape | Default `9:16`; letterbox landscape streams without cropping |
| Cart / Checkout / My Page | Entry points exist, no dedicated Screen IDs | Use template Cart Drawer; do not invent full checkout/My Page screens |
| Live / Replay List Pages | Only detail screens exist | Discover via Home sections |
| Expiry-Soon Threshold | Days-before-expiry rule undefined | Never label an arbitrary threshold as finalized |
| `wireframe-v2.html` | Referenced in spec but absent from workspace | Follow text element lists in `화면설계서_v2.md`; reconcile when file arrives |

---

## 15. Implementation Reference

Preserve `liveon/css/style.css` variable names so migration requires swapping `:root` and replacing small-text `--brand`/`--live`/`--text-3` usages per Section 2.

```css
:root {
  /* Inherited from liveon (T) */
  --brand: #ff2e63;
  --brand-2: #ff7a45;
  --live: #ff2e4d;
  --text: #111214;
  --text-2: #4e5159;
  --text-3: #8b8f97;            /* No text: borders & non-text UI graphics only */
  --line: #ebecef;
  --bg-soft: #f5f6f8;
  --radius: 14px;
  --max: 1280px;
  --header-h: 64px;
  --font: 'Pretendard', -apple-system, BlinkMacSystemFont, 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif;
  --ease: cubic-bezier(.2, .8, .2, 1);

  /* Tokenized from template literals (TL) */
  --bg: #ffffff;
  --brand-tint: #fff0f3;
  --player-bg: #0c0c10;
  --stage-bg: #000000;
  --highlight-gold: #ffd84d;
  --highlight-host: #ffd0dc;
  --radius-badge: 5px;
  --radius-sm: 8px;
  --radius-md: 10px;
  --radius-lg: 16px;
  --radius-stage: 22px;
  --shadow-float: 0 4px 16px rgba(0, 0, 0, .16);
  --shadow-hover: 0 14px 30px rgba(0, 0, 0, .14);
  --shadow-menu: 0 12px 40px rgba(0, 0, 0, .14);
  --shadow-stage: 0 30px 80px rgba(0, 0, 0, .50);
  --dur-fast: 150ms;
  --dur-base: 250ms;
  --dur-panel: 350ms;

  /* Enshora extensions (N) — WCAG AA colors, status, charts, spacing, motion */
  --brand-strong: #d6174a;
  --text-muted: #6b6f78;
  --line-control: var(--text-muted); /* 4.66:1 on --bg-soft; safe on both #fff and #f5f6f8 */
  --success: #0f7a4f;  --success-bg: #e8f6ef;
  --warning: #8a5a00;  --warning-bg: #fff5dc;
  --danger: #b42318;   --danger-bg: #fdecea;
  --info: #1f5fd1;     --info-bg: #eaf1fd;
  --neutral: #4e5159;  --neutral-bg: #ebecef;

  --chart-viewers: #111214;
  --chart-chat: #1f5fd1;
  --chart-product: #d6174a;

  --space-1: 4px;   --space-2: 8px;   --space-3: 12px;  --space-4: 16px;
  --space-5: 20px;  --space-6: 24px;  --space-8: 32px;  --space-10: 40px;
  --space-12: 48px; --space-16: 64px;
  --radius-pill: 999px;

  --dur-exit: 220ms;
  --admin-nav: 240px;
}

@media (max-width: 767px) {
  :root { --header-h: 56px; }
}
```

### Build Workflow
1. Locate the target `Screen ID` in Section 11 and check element statuses (`[Decided]`/`[Proposed]`/`[TBD]`) and Check Points. Never silently finalize `[TBD]` items.
2. Assemble layout from Section 4 components and Section 5 shells using the `:root` tokens above.
3. Implement all applicable operational states from Section 9 alongside the happy path.
4. Add persistent Section 9.2 Demo provenance indicators whenever mock/unintegrated data is displayed.

---

## Appendix A. Recorded Implementation Readiness (`화면설계서_v2.md` Appendix B)

*Reflects status recorded in `화면설계서_v2.md` as of 2026-12-22 (not an independent code audit).*

| Area | Recorded Status | UI Reflection Rule |
|---|---|---|
| Admin Auth | Auth API exists; admin web UI still needed | Implement `UI-ADMIN-AUTH-01` and `UI-ADMIN-AUTH-02` |
| Live Stream & Chat | Admin live ops UI & WebSocket unverified | Explicitly render pre-connect, connecting, disconnected states |
| Statistics | Admin stats UI & API unverified | Prioritize demo labeling and Section 10.2 definitions |
| Streaming Videos | CRUD API & storage unverified | Never show unverified upload as real persisted storage |
| Product Search | Frontend uses mock data; featured sorting unverified | Prioritize Search Demo disclosure & matching-only featured rules |
| Featured Product Persistence | Fields, management API, and sorting unverified | Connect API, DB, and search sorting together after approval |

## Appendix B. Requirements Decision Log (`화면설계서_v2.md` Appendix C)

| Date | Requirement | Decision Maker | Affected Screens | Status |
|---|---|---|---|---|
| 2026-12-22 | Structure admin tabs as `1-1`, `1-2`, `2-1`, `2-2`, `3` | 이자연 | All Admin Screens | `[Decided]` |
| 2026-12-22 | Pin featured products (`대표상품`) to top only within query-matching results | 이자연 | Product Registration, Search Demo | `[Decided]` |
| 2026-12-22 | Design search screen with explicit demo presentation | 이자연 | Search Demo | `[Decided]` |
| 2026-12-22 | Merge Admin v2 into full screen specification and rewrite | 이자연 | All Screens | `[Decided]` |
