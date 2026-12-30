import test from 'node:test'
import assert from 'node:assert/strict'
import { formatDate, formatDateTime, runTimeTitles, runYearLabel } from './adminTime.js'

test('한국 날짜 경계의 자정은 00:00이다', () => {
  assert.equal(formatDateTime(new Date('2026-12-30T14:59:59Z')), '26. 12. 30. 23:59')
  assert.equal(formatDateTime(Date.parse('2026-12-30T15:00:00Z')), '26. 12. 31. 00:00')
})

test('UTC와 오프셋 시각은 한국 시간으로 표시한다', () => {
  assert.equal(formatDateTime('2026-12-30T15:01:02Z'), '26. 12. 31. 00:01')
  assert.equal(formatDateTime('2026-12-30T16:01:02+01:00'), '26. 12. 31. 00:01')
})

test('날짜 문자열은 달력 날짜를 유지하고 누락된 값은 비운다', () => {
  assert.equal(formatDate('2026-12-30'), '26. 12. 30.')
  assert.equal(formatDate(null), '—')
  assert.equal(formatDateTime(null), '—')
})

const sameDayRuns = ['14:00', '13:30', '13:00'].map(time => ({
  started_at: `2026-12-30T${time}:00Z`,
}))
const midnightRuns = [{ started_at: '2026-12-30T15:00:00Z' }, ...sameDayRuns]

test('같은 한국 날짜의 실행은 첫 열만 날짜를 표시한다', () => {
  assert.deepEqual(runTimeTitles(sameDayRuns, 0, 2), ['12/30 23:00', '22:30', '22:00'])
})

test('한국 자정을 지나면 날짜를 다시 표시한다', () => {
  const runs = ['11:30', '12:00', '12:30', '13:00', '13:30', '14:00', '14:30', '15:00']
    .map(time => ({ started_at: `2026-12-30T${time}:00Z` }))
  assert.deepEqual(runTimeTitles(runs), [
    '12/30 20:30', '21:00', '21:30', '22:00', '22:30', '23:00', '23:30', '12/31 00:00',
  ])
  assert.deepEqual(runTimeTitles(runs, 4, 6).slice(4, 7), ['12/30 22:30', '23:00', '23:30'])
  assert.deepEqual(runTimeTitles(runs, 6, 7).slice(6, 8), ['23:30', '12/31 00:00'])
})

test('한국 연말을 지나거나 연도만 달라도 날짜를 표시한다', () => {
  const runs = ['2026-12-31T15:00:00Z', '2026-12-31T14:30:00Z', '2025-12-31T14:00:00Z']
    .map(started_at => ({ started_at }))
  assert.deepEqual(runTimeTitles(runs), ['01/01 00:00', '12/31 23:30', '12/31 23:00'])
})

test('스크롤로 날짜가 가려지면 온전히 보이는 첫 열에 날짜를 표시한다', () => {
  assert.deepEqual(runTimeTitles(sameDayRuns, 1, 2), ['12/30 23:00', '12/30 22:30', '22:00'])
})

test('보이는 범위에 날짜 변경 열이 있으면 별도 날짜를 붙이지 않는다', () => {
  const runs = [{ started_at: '2026-12-30T15:30:00Z' }, ...midnightRuns]
  assert.deepEqual(runTimeTitles(runs, 1, 2), ['12/31 00:30', '00:00', '12/30 23:00', '22:30', '22:00'])
})

test('실행이 없으면 제목도 없다', () => {
  assert.deepEqual(runTimeTitles([]), [])
})

test('집계 기준 연도는 한국 시간 연도와 실제 이력 범위를 사용한다', () => {
  const before = { started_at: '2026-12-31T14:59:59Z' }
  const after = { started_at: '2026-12-31T15:00:00Z' }
  assert.equal(runYearLabel([]), '')
  assert.equal(runYearLabel([after]), '(기준 연도: 27년)')
  assert.equal(runYearLabel([after, before]), '(기준 연도: 26~27년)')
})
