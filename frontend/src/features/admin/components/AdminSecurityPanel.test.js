import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { registerHooks } from 'node:module'
import { setImmediate } from 'node:timers/promises'
import { compileScript, parse } from 'vue/compiler-sfc'
import { createRenderer, nextTick } from 'vue'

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
    if (tag === 'dialog') element.showModal = () => { element.open = true }
    return element
  },
  createComment: () => node('comment'),
  createText: text => node('text', text),
  setText(el, text) { el.text = text },
  setElementText(el, text) { el.text = text },
  patchProp(el, key, previous, value) { el[key] = value },
  insert(el, parent, anchor) {
    el.parent = parent
    const index = anchor ? parent.children.indexOf(anchor) : parent.children.length
    parent.children.splice(index, 0, el)
  },
  remove(el) { el.parent.children.splice(el.parent.children.indexOf(el), 1) },
  parentNode: el => el.parent,
  nextSibling: el => el.parent.children[el.parent.children.indexOf(el) + 1],
})
const flatten = el => [el, ...el.children.flatMap(flatten)]
const content = el => flatten(el).map(item => item.text).join('')

async function mount(t, response) {
  t.mock.method(globalThis, 'fetch', async () => response)
  const root = node('root')
  const app = renderer.createApp(Panel)
  app.mount(root)
  t.after(() => app.unmount())
  assert.match(content(root), /보안 관제 데이터를 불러오는 중입니다/)
  await setImmediate()
  return root
}

test('경보와 유입 IP를 표시하고 SID 상세를 열고 닫는다', async t => {
  const root = await mount(t, Response.json({
    summary: { total_alerts: 3 },
    sids: [{ sid: 1000001, msg: 'TEST_PROBE', target_service: 'user', alert_count: 3 }],
    services: [{ target_service: 'user', alert_count: 3 }],
    inbound_clients: [{ orig_h: '203.0.113.10', orig_bytes: 1024, resp_bytes: 4096 }],
  }))
  assert.match(content(root), /경보 3건/)
  const headers = flatten(root).filter(el => el.tag === 'th' && el.scope === 'row')
  assert.deepEqual(headers.map(content), ['1000001', '203.0.113.10'])
  assert.match(content(root), /1\.0 KB \/ 4\.0 KB/)
  const services = flatten(root).filter(el => el.class === 'security-service')
  assert.deepEqual(services.map(el => content(el).replace(/\s/g, '')), ['user3건', 'admin0건', 'video0건', 'live0건'])
  const dialog = flatten(root).find(el => el.tag === 'dialog')
  flatten(root).find(el => el.text === '상세 보기').onClick()
  await nextTick()
  assert.equal(dialog.open, true)
  assert.match(content(dialog), /TEST_PROBE/)
  assert.ok(content(dialog).includes('http_raw_uri / 테스트 프로브 (/snort-test)'))
  assert.equal(flatten(dialog).find(el => el.text === '닫기').parent.method, 'dialog')
  dialog.returnValue = 'closed'
  dialog.onClose()
  await nextTick()
  assert.equal(dialog.returnValue, '')
  assert.doesNotMatch(content(dialog), /TEST_PROBE/)
})

test('API 룰 설명을 우선하고 바이트 단위와 누락값을 구분한다', async t => {
  const root = await mount(t, Response.json({
    sids: [{ sid: 1000004, buffer: 'api_buffer', description: '서버 설명' }],
    inbound_clients: [
      { orig_bytes: 0, resp_bytes: null },
      { orig_bytes: 1024 ** 2, resp_bytes: 1024 ** 3 },
    ],
  }))
  assert.ok(content(root).includes('0 B / —'))
  assert.ok(content(root).includes('1.0 MB / 1.0 GB'))
  flatten(root).find(el => el.text === '상세 보기').onClick()
  await nextTick()
  assert.ok(content(flatten(root).find(el => el.tag === 'dialog')).includes('api_buffer / 서버 설명'))
})

test('서버 오류에는 미연동 배지와 상세 사유를 표시한다', async t => {
  const root = await mount(t, Response.json({ error: { message: '집계 조회 실패' } }, { status: 500 }))
  assert.equal(flatten(root).find(el => el.text === '미연동')['data-status'], 'offline')
  assert.match(content(root), /집계 조회 실패/)
})

test('수집 정상 경보 0건은 연결 오류와 구분한다', async t => {
  const root = await mount(t, Response.json({ summary: { total_alerts: 0 }, pipeline_status: { overall: 'healthy' } }))
  assert.match(content(root), /탐지된 침입 경보가 없으며/)
  assert.match(content(root), /표시할 시간대별 추이 데이터가 없습니다/)
  assert.doesNotMatch(content(root), /다시 시도/)
})

test('404에는 배포 안내와 재시도만 표시하고 집계값을 만들지 않는다', async t => {
  const root = await mount(t, new Response('', { status: 404 }))
  assert.match(content(root), /보안 관제 API에 연결할 수 없습니다/)
  assert.match(content(root), /배포 후 데이터가 표시됩니다/)
  assert.match(content(root), /다시 시도/)
  assert.doesNotMatch(content(root), /활성 SID 룰|정상 동작|상세 보기/)
})
