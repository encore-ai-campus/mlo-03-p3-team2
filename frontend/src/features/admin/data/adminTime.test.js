import test from 'node:test'
import assert from 'node:assert/strict'
import { formatDate, formatDateTime, formatRunTime, runYearLabel } from './adminTime.js'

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

test('집계 열 시각은 한국 시간의 월·일과 시·분을 표시한다', () => {
  assert.equal(formatRunTime('2026-12-30T14:00:00Z'), '12/30 23:00')
  assert.equal(formatRunTime('2026-12-31T15:00:00Z'), '01/01 00:00')
  assert.equal(formatRunTime(null), '—')
})

test('집계 기준 연도는 한국 시간 연도와 실제 이력 범위를 사용한다', () => {
  const before = { started_at: '2026-12-31T14:59:59Z' }
  const after = { started_at: '2026-12-31T15:00:00Z' }
  assert.equal(runYearLabel([]), '')
  assert.equal(runYearLabel([after]), '(기준 연도: 27년)')
  assert.equal(runYearLabel([after, before]), '(기준 연도: 26~27년)')
})
