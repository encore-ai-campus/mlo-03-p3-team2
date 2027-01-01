import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

// 판정 코드를 복사하지 않고 워크플로의 github-script 단계를 모의 실행한다.
const workflow = readFileSync(new URL('../.github/workflows/merge-labels.yml', import.meta.url), 'utf8')
const script = workflow.split('script: |')[1].split('\n      - name:')[0]
const decide = new Function('github', 'context', 'core', 'return (async () => {' + script + '})()')

async function run(paths, { labels = [], events = [], action = 'closed' } = {}) {
  const files = paths.map(path => typeof path === 'string' ? { filename: path } : path)
  const pr = {
    base: { ref: 'main' }, head: { repo: { full_name: 'team/project' } },
    merged: action !== 'synchronize', changed_files: files.length,
    labels: labels.map(name => ({ name })), merge_commit_sha: 'abc',
  }
  const result = { added: [], removed: [] }
  const github = {
    rest: {
      pulls: { get: async () => ({ data: pr }), listFiles: files },
      issues: {
        listEvents: events,
        addLabels: ({ labels }) => result.added.push(...labels),
        removeLabel: ({ name }) => result.removed.push(name),
      },
    },
    paginate: async rows => rows,
  }
  const context = { repo: { owner: 'team', repo: 'project' }, payload: { number: 1, action, label: { name: labels[0] } } }
  await decide(github, context, { setOutput: (key, value) => { result[key] = value } })
  return result
}

const labeled = login => ({ event: 'labeled', actor: { login }, label: { name: 'frontend' } })
const bot = labeled('github-actions[bot]')
const docs = ['frontend/README.md', 'backend/user/docs/schema.png']

test('문서와 테스트만 변경하면 자동 배포하지 않는다', async () => {
  const result = await run([...docs, 'backend/live/tests/data.json', 'backend/admin/test_api.py',
    'frontend/src/cart.test.js', 'frontend/src/app.spec.ts', 'backend/video/asset_test.py'])
  assert.equal(result.scope, 'none')
  assert.deepEqual(result.added, [])
})

test('문서·테스트와 함께 변경한 서비스 코드만 선택한다', async () => {
  const result = await run([...docs, 'backend/live/tests/test_chat.py', 'backend/user/main.py', 'backend/video/app.py'])
  assert.deepEqual(result.added, ['backend', 'video'])
  assert.equal(result.scope, 'backend-video')
})

test('이동 전후 서비스와 삭제한 코드의 배포를 유지한다', async () => {
  const result = await run([
    { previous_filename: 'backend/live/main.py', filename: 'backend/admin/main.py' },
    { previous_filename: 'frontend/src/cart.js', filename: 'frontend/src/cart.test.js' },
    { filename: 'backend/video/main.py', status: 'removed' },
  ])
  assert.equal(result.scope, 'frontend-video-live-admin')
})

test('남은 자동 라벨은 갱신 시 제거하고 머지 시 무시한다', async () => {
  const options = { labels: ['frontend'], events: [bot] }
  const update = await run(docs, { ...options, action: 'synchronize' })
  assert.deepEqual(update.removed, ['frontend'])
  assert.equal(update.record, undefined)
  assert.equal((await run(docs, options)).scope, 'none')
})

test('작업자가 다시 붙인 라벨은 머지 전후 모두 유지한다', async () => {
  const options = { labels: ['frontend'], events: [bot, labeled('developer')] }
  assert.deepEqual((await run(docs, { ...options, action: 'synchronize' })).removed, [])
  for (const action of ['closed', 'labeled']) {
    assert.equal((await run(docs, { ...options, action })).scope, 'frontend')
  }
})
