import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { registerHooks } from 'node:module'
import { setImmediate } from 'node:timers/promises'
import { compileScript, parse } from 'vue/compiler-sfc'
import { createRenderer, markRaw, nextTick } from 'vue'

// 브라우저 없이 실제 Vue 템플릿과 이벤트 핸들러를 실행한다.
const hooks = registerHooks({
  load(url, context, next) {
    if (!url.endsWith('.vue')) return next(url, context)
    const { descriptor } = parse(readFileSync(new URL(url), 'utf8'))
    const { content } = compileScript(descriptor, { id: 'security', inlineTemplate: true })
    return { format: 'module', shortCircuit: true, source: content }
  },
})
const { default: Panel } = await import('./AdminSecurityPanel.vue')
hooks.deregister()
const session = { access_token: 'test', user: { login_id: 'test' }, expires_at: Date.now() + 60000 }
globalThis.sessionStorage = { getItem: () => JSON.stringify(session) }
globalThis.ResizeObserver = class { observe() {} disconnect() {} }

const node = (tag, text = '') => ({ tag, text, children: [] })
const renderer = createRenderer({
  createElement(tag) {
    const element = node(tag)
    element.isConnected = true
    element.focus = () => { element.focused = true }
    element.addEventListener = (type, listener) => { element['on' + type] = listener }
    if (tag === 'select') Object.defineProperty(element, 'options', { get: () => element.children })
    if (tag === 'dialog') {
      element.showModal = () => { element.open = true }
      element.close = () => { element.open = false; element.onClose() }
      element.getBoundingClientRect = () => ({ left: 10, right: 100, top: 10, bottom: 100 })
    }
    return markRaw(element)
  },
  createComment: () => node('comment'),
  createText: text => node('text', text),
  setText(el, text) { el.text = text },
  setElementText(el, text) { el.text = text; el.children = [] },
  patchProp(el, key, previous, value) { el[key] = value },
  insert(el, parent, anchor) {
    if (el.parent) {
      const index = el.parent.children.indexOf(el)
      if (index >= 0) el.parent.children.splice(index, 1)
    }
    el.parent = parent
    const index = anchor ? parent.children.indexOf(anchor) : parent.children.length
    parent.children.splice(index, 0, el)
  },
  remove(el) {
    el.isConnected = false
    const index = el.parent.children.indexOf(el)
    if (index >= 0) el.parent.children.splice(index, 1)
  },
  parentNode: el => el.parent,
  nextSibling: el => el.parent.children[el.parent.children.indexOf(el) + 1],
})
const flatten = el => [el, ...el.children.flatMap(flatten)]
const content = el => flatten(el).map(item => item.text).join('')
const button = (root, label) => flatten(root).find(el => el.tag === 'button' && content(el).trim() === label)
const click = el => el.onClick({ currentTarget: el })
const empty = {
  gold_updated_at: '2026-01-01T00:00:00Z', has_data: true, is_stale: false,
  summary: { total_alerts: 0, total_connections: 0, external_clients: 0, multi_port_clients: 0 },
  hourly: [], sids: [], services: [], inbound_clients: [], pipeline_status: { overall: 'healthy', stages: [] },
}

async function mount(t, respond) {
  const fetch = t.mock.method(globalThis, 'fetch', respond)
  const root = node('root')
  const app = renderer.createApp(Panel)
  app.mount(root)
  t.after(() => app.unmount())
  assert.match(content(root), /보안 관제 데이터를 불러오는 중입니다/)
  await setImmediate()
  return { root, fetch }
}

test('모든 서비스와 유입 IP를 표시하고 규칙을 필터링하며 모달의 포커스를 복귀한다', async t => {
  const { root } = await mount(t, async () => Response.json({
    ...empty,
    is_stale: true,
    summary: { total_alerts: 5, total_connections: 8, external_clients: 3, multi_port_clients: 1 },
    sids: [
      { sid: 1000003, msg: 'QUERY', target_service: 'user', alert_count: 3 },
      { sid: 42, msg: '서버 규칙', target_service: 'media', alert_count: 2 },
    ],
    services: [
      { target_service: 'user', alert_count: 3, conn_count: 5 },
      { target_service: 'media', alert_count: 2, conn_count: 3 },
      { target_service: 'edge', alert_count: 0, conn_count: 0 },
    ],
    inbound_clients: [
      { orig_h: '203.0.113.10', distinct_ports: 2, alert_count: null, orig_bytes: 1024, resp_bytes: 4096 },
      { orig_h: '203.0.113.11', distinct_ports: 1, orig_bytes: 0, resp_bytes: null },
    ],
  }))
  assert.match(content(root), /심각도 높은 경보가 3건/)
  assert.match(content(root), /1시간 넘게 갱신되지/)
  assert.match(content(root), /전체 3개 중 상위 2개/)
  assert.match(content(root), /203\.0\.113\.10.*주의.*1\.0 KB.*4\.0 KB/)
  assert.match(content(root), /203\.0\.113\.11.*0 B.*—/)
  const ipColumns = flatten(root).filter(el => el.tag === 'th' && el.scope === 'col').map(content)
  assert.ok(ipColumns.includes('하루 최대 접근 포트 수'))
  assert.ok(!ipColumns.includes('경보 수'))
  assert.ok(flatten(root).some(el => el['data-status'] === 'degraded' && el.text.trim() === '집계 지연'))
  const services = flatten(root).filter(el => el.class === 'security-service')
  assert.deepEqual(services.map(el => content(el).replace(/\s/g, '')), [
    '이용자API경보3건연결5건', '영상송출경보2건연결3건', '외부진입점경보0건연결0건',
  ])
  click(services[0])
  await nextTick()
  assert.equal(services[0]['aria-pressed'], true)
  assert.equal(button(root, '서버 규칙'), undefined)
  click(button(root, '주의'))
  await nextTick()
  assert.match(content(root), /필터에 맞는 경보가 없습니다/)
  click(button(root, '전체'))
  await nextTick()
  const trigger = button(root, 'SQL 삽입 시도 (주소)')
  click(trigger)
  await setImmediate()
  const dialog = flatten(root).find(el => el.tag === 'dialog')
  assert.equal(dialog.open, true)
  assert.equal(dialog['aria-modal'], 'true')
  assert.equal(button(dialog, '닫기').parent.method, 'dialog')
  assert.match(content(dialog), /1:1000003:1.*8000·8100·8200.*차단하지 않습니다/)
  const backdrop = { target: dialog, clientX: 0, clientY: 0 }
  dialog.onPointerdown(backdrop)
  dialog.onPointerup(backdrop)
  await nextTick()
  assert.equal(dialog.open, false)
  assert.equal(trigger.focused, true)
  assert.doesNotMatch(content(dialog), /1:1000003:1/)
  click(services[0])
  await nextTick()
  assert.equal(services[0]['aria-pressed'], false)
  click(button(root, '서버 규칙'))
  await setImmediate()
  assert.match(content(dialog), /SID 42.*등록되지 않은 규칙.*탐지 포트—/)
})

test('서버 오류의 상세 사유를 표시하고 다시 시도할 수 있다', async t => {
  const { root, fetch } = await mount(t, async () => Response.json({ error: { message: '집계 조회 실패' } }, { status: 500 }))
  assert.match(content(root), /집계 조회 실패/)
  fetch.mock.mockImplementationOnce(async () => Response.json(empty))
  click(button(root, '다시 시도'))
  await setImmediate()
  assert.match(content(root), /선택한 기간에 탐지된 경보가 없습니다/)
})

test('정상 0건과 수집 전을 구분하고 누락 시간은 차트와 표에 표시한다', async t => {
  const { root, fetch } = await mount(t, async () => Response.json(empty))
  assert.match(content(root), /선택한 기간에 탐지된 경보가 없습니다/)
  assert.match(content(root), /표시할 시간대별 추이 데이터가 없습니다/)
  assert.match(content(root), /× 집계 없음/)
  click(button(root, '연결 트래픽'))
  await nextTick()
  assert.equal(flatten(root).find(el => el.tag === 'svg')['aria-label'], '연결 트래픽 추이 (KST)')
  fetch.mock.mockImplementationOnce(async () => Response.json({ ...empty, gold_updated_at: null, has_data: false }))
  click(button(root, '새로고침'))
  await setImmediate()
  assert.match(content(root), /아직 수집된 보안 집계가 없습니다/)
  assert.match(content(root), /수집 전/)
})

test('404에는 배포 안내와 재시도만 표시하고 집계값을 만들지 않는다', async t => {
  const { root } = await mount(t, async () => new Response('', { status: 404 }))
  assert.match(content(root), /보안 관제 API에 연결할 수 없습니다/)
  assert.match(content(root), /배포 후 데이터가 표시됩니다/)
  assert.match(content(root), /다시 시도/)
  assert.doesNotMatch(content(root), /최다 피격 서비스|탐지 규칙별 경보/)
})

test('60초 갱신 오류는 같은 기간 값을 유지하고 기간 변경은 이전 요청을 취소한다', async t => {
  let refresh
  t.mock.method(globalThis, 'setInterval', (callback, ms) => {
    assert.equal(ms, 60000)
    refresh = callback
    return 0
  })
  const { root, fetch } = await mount(t, async () => Response.json(empty))
  let resolveOld
  fetch.mock.mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve }))
  refresh()
  await nextTick()
  assert.match(content(root), /최다 피격 서비스/)
  resolveOld(new Response('', { status: 503 }))
  await setImmediate()
  assert.match(content(root), /새로고침하지 못했습니다/)
  assert.match(content(root), /최다 피격 서비스/)

  fetch.mock.mockImplementationOnce(() => new Promise(resolve => { resolveOld = resolve }))
  click(button(root, '7일'))
  const oldSignal = fetch.mock.calls.at(-1).arguments[1].signal
  fetch.mock.mockImplementationOnce(async () => new Response('', { status: 503 }))
  click(button(root, '30일'))
  assert.equal(oldSignal.aborted, true)
  resolveOld(Response.json(empty))
  await setImmediate()
  assert.match(content(root), /다시 시도/)
  assert.doesNotMatch(content(root), /최다 피격 서비스/)
})

for (const status of [401, 403]) {
  test(`새로고침이 ${status}이면 이전 보안 집계를 비운다`, async t => {
    const { root, fetch } = await mount(t, async () => Response.json(empty))
    assert.match(content(root), /최다 피격 서비스/)
    fetch.mock.mockImplementationOnce(async () => new Response('', { status }))
    click(button(root, '새로고침'))
    await setImmediate()
    assert.match(content(root), /관리자 계정으로 다시 로그인해 주세요/)
    assert.doesNotMatch(content(root), /최다 피격 서비스|마지막 집계/)
  })
}

test('수집 띠는 API 내용을 표시하고 KPI는 Snort와 Spark Gold를 사용한다', async t => {
  const { root } = await mount(t, async () => Response.json({
    ...empty,
    pipeline_status: {
      overall: 'degraded',
      stages: [
        { key: 'snort', label: 'haproxy-01 Snort 3', status: 'degraded', detail: '최근 10분 연결 기록 없음' },
        { key: 'fluent_bit', label: 'Fluent Bit', status: 'healthy', detail: '응답 정상' },
        { key: 'kafka', label: 'Kafka', status: 'unknown', detail: '상태를 조회할 수 없음' },
        { key: 'spark_gold', label: 'Spark Gold', status: 'healthy', detail: '5분 전 실행' },
      ],
    },
  }))
  const steps = flatten(root).find(el => el.class === 'security-steps')
  assert.deepEqual(flatten(steps).filter(el => el.tag === 'li').map(content), [
    'haproxy-01 Snort 3확인 필요최근 10분 연결 기록 없음',
    'Fluent Bit정상응답 정상',
    'Kafka미확인상태를 조회할 수 없음',
    'Spark Gold정상5분 전 실행',
  ])
  const kpi = flatten(root).find(el => el.tag === 'article' && content(el).includes('센서·집계 상태'))
  assert.match(content(kpi), /센서 확인 필요.*집계 정상/)
  assert.match(content(root), /탐지된 경보는 없지만 수집 단계 일부를 확인해야 합니다/)
})
