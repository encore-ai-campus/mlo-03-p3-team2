const knownRules = {
  1000001: ['info', '탐지 점검용 요청', '센서가 동작하는지 확인하려고 보내는 /snort-test 요청입니다.'],
  1000002: ['warning', '상위 경로 접근 시도', '주소에 ../ 를 넣어 허용되지 않은 파일에 접근하려는 요청입니다.'],
  1000003: ['danger', 'SQL 삽입 시도 (주소)', '주소에 UNION SELECT 구문을 넣어 DB 정보를 빼내려는 요청입니다.'],
  1000004: ['danger', 'SQL 삽입 시도 (본문)', '요청 본문에 UNION SELECT 구문을 넣어 DB 정보를 빼내려는 요청입니다.'],
}

export const checkItems = [
  '같은 시각의 서비스 접속 로그에서 요청 주소와 응답 코드를 확인합니다.',
  '정상 응답(200)이 나갔다면 해당 API의 입력 검증과 SQL 바인딩을 점검합니다.',
  '같은 IP의 요청이 반복되면 인프라 담당자에게 공유합니다.',
]

export function securityRule({ sid, msg }) {
  const rule = knownRules[sid]
  if (!rule) {
    return {
      severity: 'warning', name: msg || `SID ${sid}`, number: `SID ${sid}`, ports: '—',
      description: '등록되지 않은 규칙입니다. 센서의 규칙 파일에서 내용을 확인해 주세요.',
    }
  }
  const [severity, name, description] = rule
  return { severity, name, description, number: `1:${sid}:1`, ports: '8000·8100·8200' }
}
