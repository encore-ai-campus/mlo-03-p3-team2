import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  formatAired, formatCompact, formatCountdown, formatDayTime, formatDuration, formatStart, imageUrl,
} from './format.js'

const now = new Date(2026, 11, 22, 21, 30).getTime()
const minutes = (count) => now + count * 60000

test('큰 수를 만·억 단위로 줄인다', () => {
  assert.deepEqual(
    [999, 9260, 10000, 12840, 182000, 250000000].map(formatCompact),
    ['999', '9,260', '1만', '1.3만', '18만', '2.5억'],
  )
})

test('재생 시간과 남은 시간을 표시한다', () => {
  assert.equal(formatDuration(65), '1:05')
  assert.equal(formatDuration(3725), '1:02:05')
  assert.equal(formatDuration(-1), '0:00')
  assert.equal(formatCountdown(3725000), '01:02:05')
  assert.equal(formatCountdown(-1), '00:00:00')
})

test('방송 시작 시각을 현재 시각 기준으로 표시한다', () => {
  assert.equal(formatStart(minutes(0), now), '곧 시작')
  assert.equal(formatStart(minutes(30), now), '30분 후 시작')
  assert.equal(formatStart(minutes(120), now), '오늘 23:30')
  assert.equal(formatStart(minutes(180), now), '내일 00:30')
  assert.equal(formatDayTime(minutes(180), now), '내일 오전 12:30')
  assert.equal(formatDayTime(new Date(2026, 11, 25, 13, 0).getTime(), now), '12.25(금) 오후 1:00')
  assert.equal(formatAired(1, now), '12.21')
})

test('숫자는 Pexels 주소로, 나머지는 그대로 사용한다', () => {
  assert.match(imageUrl(123, 10, 20), /photos\/123\/pexels-photo-123\.jpeg\?.*w=10&h=20$/)
  assert.equal(imageUrl('/media/a.jpg', 10, 20), '/media/a.jpg')
})
