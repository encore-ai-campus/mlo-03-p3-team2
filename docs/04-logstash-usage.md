# test 계정으로 Logstash 실행하기

Ubuntu에 APT로 설치한 Logstash 9.6.0에서 확인한 콘솔 실습이다.
과일 데이터 세 건을 가공해 터미널에 출력한다. Elasticsearch 연결은 필요 없다.

## 실행 환경 준비

실습 VM에 `test` 계정으로 접속해 Bash에서 실행한다. `sudo`는 사용하지 않는다.

```bash
mkdir -p ~/logstash/{data,logs}
cd ~/logstash
alias logstash='/usr/share/logstash/bin/logstash --path.settings /etc/logstash --path.data "$HOME/logstash/data" --path.logs "$HOME/logstash/logs"'
```

- `--path.settings`로 `logstash.yml`과 `log4j2.properties`가 있는 디렉터리를 지정한다.
- `--path.data`에는 내부 상태를, `--path.logs`에는 실행 로그를 기록한다.
  두 경로 모두 `test` 계정이 쓸 수 있는 홈 디렉터리 아래에 둔다.

다음 접속에서도 같은 명령을 쓰려면 위 `alias` 한 줄을 `~/.bashrc`에 한 번만 추가하고
`source ~/.bashrc`를 실행한다.

## 파이프라인 확인

`cat ~/logstash/pipeline_01.conf`로 기존 파일을 확인한다.
파일이 없으면 아래 내용을 해당 경로에 저장한다.

```conf
input {
  generator {
    lines => ["사과,3,1500", "배,2,3000", "귤,10,500"]
    count => 1
  }
}

filter {
  dissect {
    mapping => { "message" => "%{name},%{qty},%{price}" }
  }
  mutate {
    convert      => { "qty" => "integer" "price" => "integer" }
    remove_field => ["message", "event", "host"]
  }
}

output {
  stdout { codec => rubydebug }
}
```

`generator`가 각 줄을 한 번씩 생성한다. `dissect`는 쉼표를 기준으로 필드를 나누고,
`mutate`는 수량과 가격을 정수로 변환한 뒤 불필요한 필드를 제거한다.

## 문법 검사와 실행

`-f`에는 콘솔 출력용 파일 하나만 지정한다. 디렉터리를 지정하면 다른 출력 설정까지
함께 읽을 수 있다.

```bash
logstash -t -f "$HOME/logstash/pipeline_01.conf"
```

`Configuration OK`가 나오고 파일을 찾지 못했다는 오류가 없는지 확인한 뒤 실행한다.

```bash
logstash -f "$HOME/logstash/pipeline_01.conf"
```

아래 세 건이 출력되면 성공이다. 출력 순서는 달라질 수 있다.
`rubydebug` 출력에는 `@timestamp`와 `@version`도 포함되며 정수에는 따옴표가 없다.

| name | qty | price |
|---|---:|---:|
| 사과 | 3 | 1500 |
| 배 | 2 | 3000 |
| 귤 | 10 | 500 |

`count => 1`이므로 세 건을 처리하면 `Logstash shut down.` 메시지와 함께 자동 종료된다.

## 실행 메시지 해석

- `Ignoring the 'pipelines.yml' file`은 `-f`로 파일을 직접 지정했을 때 나오는 경고다.
- `No config files found`가 보이면 `Configuration OK`가 함께 나와도 경로를 확인한다.
  실습 VM에서는 `-f pipeline_01.conf`를 사용하면 `/usr/share/logstash`에서 파일을 찾았다.
  위 예시처럼 `$HOME`으로 시작하는 절대 경로를 사용한다.
- `logstash.yml`이나 `log4j2.properties`를 찾지 못하면 `type logstash`로
  별칭에 `--path.settings /etc/logstash`가 있는지 확인한다.
- 쓰기 권한 오류가 나면 `type logstash`와 `ls -ld ~/logstash/{data,logs}`로
  실제 사용 경로와 소유자를 확인한다.
- 문법 오류가 나면 `-t` 출력의 행과 열을 기준으로 따옴표와 중괄호 짝을 확인한다.

---

## Elasticsearch 9.6.0 TLS 연동 (`05-es.sh` 자동 구성)

운영·테스트 VM(`192.168.0.170`)에서는 [infra/vm-bootstrap/roles/05-es.sh](../infra/vm-bootstrap/roles/05-es.sh)가 Elasticsearch 9.6.0과 Logstash를 함께 설치합니다. `ES_PASSWORD`를 함께 전달해 실행하면 HTTPS 키스토어 연동과 파이프라인 기동까지 자동으로 구성됩니다(`ES_PASSWORD` 미지정 시 파이프라인 생성·기동은 생략).

- **인증서·비밀번호 관리**:
  - Elasticsearch CA 인증서(`/etc/elasticsearch/certs/http_ca.crt`)를 `/etc/logstash/certs/http_ca.crt`(`logstash:logstash`, `0640`)로 복사합니다.
  - `ES_PASSWORD`를 전달하면 `/etc/logstash/logstash.keystore`(`chmod 600`)에 저장해 파이프라인 설정 파일에 평문 비밀번호가 남지 않습니다.
- **기본 파이프라인 (`/etc/logstash/conf.d/es-ingest.conf`, `ES_PASSWORD` 지정 시 생성)**:
  - `http` 입력(`0.0.0.0:8088`, JSON 코덱)으로 이벤트를 받아 로컬 Elasticsearch(`https://127.0.0.1:9200`, `enshora-logs-%{+YYYY.MM.dd}`)에 적재합니다.
- **동작 확인 (`ES_PASSWORD` 지정 후 기동 완료 기준)**:
  ```bash
  curl -fsS -X POST http://127.0.0.1:8088 \
    -H 'Content-Type: application/json' \
    -d '{"event":"smoke_test","status":"ok"}'
  curl -fsS --cacert /etc/elasticsearch/certs/http_ca.crt \
    -u elastic https://127.0.0.1:9200/enshora-logs-*/_count
  ```
