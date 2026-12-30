export const stages = {
  collect: { title: '변경 수집', tool: 'Debezium · Kafka', cycle: '상시', time: '확인',
    description: '주문·방송·채팅이 바뀌면 가져옵니다' },
  bronze: { title: '원본 저장', tool: 'Spark Bronze · HDFS', cycle: '상시', time: '작업 시작',
    description: '가져온 데이터를 원본 그대로 저장합니다' },
  silver: { title: '데이터 정리', tool: 'Spark Silver', cycle: '30분마다', time: '마지막 성공',
    description: '중복을 없애고 최신 상태만 남깁니다' },
  gold: { title: '통계 계산', tool: 'Spark Gold', cycle: '30분마다', time: '마지막 성공',
    description: '종료된 방송의 매출과 채팅 수를 계산합니다' },
  publish: { title: '화면 반영', tool: 'Admin DB', cycle: '계산 직후', time: '마지막 갱신',
    description: '계산 결과를 통계 화면에 저장합니다' },
}

export const labels = {
  ok: '정상', running: '실행 중', failed: '실패', delayed: '지연', warning: '확인 필요',
  unknown: '기록 없음', unavailable: '조회 실패', succeeded: '성공', not_run: '미실행',
}

const clock = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Seoul', dateStyle: 'short', timeStyle: 'medium' })

export function formatKst(value) {
  return value ? clock.format(new Date(value)) + ' KST' : '—'
}

export function oldestFirst(runs) {
  return [...runs].reverse()
}

export function percent(value) {
  return (Math.floor(value * 10) / 10).toFixed(1) + '%'
}

export function dangerMessage(storages) {
  const names = storages.filter(item => item.status === 'danger')
    .map(item => item.label + ' ' + percent(item.used_percent))
  return names.length ? '저장 공간 위험: ' + names.join(', ') : ''
}
