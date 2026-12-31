export const stages = {
  collect: { title: '변경 수집', tool: 'Debezium · Kafka', cycle: '상시', time: '확인',
    description: '주문·방송·채팅이 바뀌면 가져옵니다' },
  bronze: { title: '원본 저장', tool: 'Spark Bronze · HDFS', cycle: '상시', time: '작업 시작',
    description: '가져온 데이터를 원본 그대로 저장합니다' },
  silver: { title: '데이터 정리', tool: 'Spark Silver', cycle: '30분마다', time: '마지막 성공',
    description: '중복을 없애고 최신 상태만 남깁니다' },
  gold: { title: '통계 계산', tool: 'Spark Gold', cycle: '30분마다', time: '마지막 성공',
    description: '종료된 방송의 결제금액과 채팅 수를 계산합니다' },
  publish: { title: '화면 반영', tool: 'Admin DB', cycle: '계산 직후', time: '마지막 갱신',
    description: '계산 결과를 통계 화면에 저장합니다' },
}

export const labels = {
  ok: '정상', running: '실행 중', failed: '실패', delayed: '지연', warning: '확인 필요',
  unknown: '기록 없음', unavailable: '조회 실패', succeeded: '성공', not_run: '미실행',
}

export function recentRunsOldestFirst(runs) {
  return runs.slice(0, 12).reverse()
}

export function percent(value) {
  return (Math.floor(value * 10) / 10).toFixed(1) + '%'
}

export function storageDisplayNames(storages) {
  const names = storages.map(({ key, label }) => key === 'recording' ? '녹화 임시 저장' : (label ?? '')
    .replace(/\b(?:\d{1,3}\.){3}\d{1,3}\b|\s+\.\d+\b/g, '')
    .replace(/\s+/g, ' ').trim() || '저장소')
  const totals = new Map()
  const seen = new Map()
  for (const name of names) totals.set(name, (totals.get(name) ?? 0) + 1)
  return storages.map((item, index) => {
    const name = names[index]
    const number = (seen.get(name) ?? 0) + 1
    seen.set(name, number)
    return { ...item, label: totals.get(name) > 1 ? `${name} ${number}` : name }
  })
}

export function dangerMessage(storages) {
  const names = storageDisplayNames(storages).filter(item => item.status === 'danger')
    .map(item => item.label + ' ' + percent(item.used_percent))
  return names.length ? '저장 공간 위험: ' + names.join(', ') : ''
}
