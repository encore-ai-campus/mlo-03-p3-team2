#!/usr/bin/env bash
# 역할: 패시브 IDS 센서(Snort 3 및 Fluent Bit) 설치 및 설정 및 기동
# 사용법:
#   sudo bash 19-ids-sensor.sh
#
# 주요 환경변수:
#   SNORT_IFACE             : 감시할 인터페이스 (기본: 기본 경로 자동 감지)
#   SNORT_BUILD_JOBS        : 병렬 빌드 수 (기본: 메모리에 따라 자동 설정)
#   SNORT_SWAP_MB           : 빌드용 임시 스왑 크기 (기본: 2048 MiB)
#   FORCE_SNORT_REBUILD     : 설치된 Snort 재빌드 여부 (기본: false)
#   SENSOR_NAME             : 센서 이름 (기본: VM 호스트명)
#   KAFKA_BOOTSTRAP_SERVERS : Kafka 브로커 주소
#   KAFKA_IDS_TOPIC         : 탐지 및 연결 로그 토픽

set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

if [[ "$(id -u)" -ne 0 ]]; then
    echo "[오류] root 권한으로 실행해 주세요."
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIBDAQ_VERSION="${LIBDAQ_VERSION:-3.0.29}"
SNORT_VERSION="${SNORT_VERSION:-3.13.3.0}"
SNORT_IFACE="${SNORT_IFACE:-}"
SNORT_BUILD_JOBS="${SNORT_BUILD_JOBS:-}"
SNORT_SWAP_MB="${SNORT_SWAP_MB:-2048}"
KAFKA_BOOTSTRAP_SERVERS="${KAFKA_BOOTSTRAP_SERVERS:-192.168.0.180:9092}"
KAFKA_IDS_TOPIC="${KAFKA_IDS_TOPIC:-enshora.security.network.v1}"
SENSOR_NAME="${SENSOR_NAME:-${VM_HOSTNAME:-$(hostname -s)}}"
FORCE_SNORT_REBUILD="${FORCE_SNORT_REBUILD:-false}"

if [[ -z "${SNORT_IFACE}" ]]; then
    SNORT_IFACE="$(ip route show default | awk '/default/ {print $5; exit}')"
fi
if [[ -z "${SNORT_IFACE}" ]] || ! ip link show dev "${SNORT_IFACE}" >/dev/null; then
    echo "[오류] 감시할 인터페이스를 확인할 수 없습니다. SNORT_IFACE를 지정해 주세요."
    exit 1
fi

echo "============================================================"
echo "  [역할: ids-sensor] 패시브 IDS 센서"
echo "============================================================"

# 1. 필수 패키지 및 Snort 3 설치
echo "[1/5] 필수 패키지 및 Snort 3 설치..."
apt-get -o DPkg::Lock::Timeout=120 update
apt-get -o DPkg::Lock::Timeout=120 install -y ca-certificates curl gpg ethtool
if [[ ! -x /usr/local/bin/snort || "${FORCE_SNORT_REBUILD}" == "true" ]]; then
    apt-get -o DPkg::Lock::Timeout=120 install -y build-essential cmake pkg-config \
        autoconf automake libtool flex bison libpcap-dev libdumbnet-dev libluajit-5.1-dev \
        libpcre2-dev libssl-dev zlib1g-dev libhwloc-dev liblzma-dev libunwind-dev uuid-dev

    RAM_MB="$(awk '/^MemTotal:/ {print int($2/1024)}' /proc/meminfo)"
    SWAP_MB="$(awk '/^SwapTotal:/ {print int($2/1024)}' /proc/meminfo)"
    if [[ -z "${SNORT_BUILD_JOBS}" ]]; then
        SNORT_BUILD_JOBS="$(nproc)"
        if (( RAM_MB < 3500 )); then
            SNORT_BUILD_JOBS=1
        fi
    fi

    # 빌드가 끝나면 이번 실행에서 만든 스왑과 소스만 정리합니다.
    (
        BUILD_DIR="$(mktemp -d /var/tmp/snort-build.XXXXXXXX)"
        SWAP_FILE="${BUILD_DIR}/build.swap"
        SWAP_CREATED=false
        cleanup() {
            if [[ "${SWAP_CREATED}" == "true" ]]; then
                if grep -q "^${SWAP_FILE} " /proc/swaps; then
                    swapoff "${SWAP_FILE}" || true
                fi
            fi
            rm -rf -- "${BUILD_DIR}"
        }
        trap cleanup EXIT
        trap 'exit 1' HUP INT TERM
        if (( RAM_MB + SWAP_MB < 3500 )); then
            install -m 0600 /dev/null "${SWAP_FILE}"
            dd if=/dev/zero of="${SWAP_FILE}" bs=1M count="${SNORT_SWAP_MB}" status=none
            mkswap "${SWAP_FILE}"
            swapon "${SWAP_FILE}"
            SWAP_CREATED=true
        fi

        cd "${BUILD_DIR}"
        curl -fsSL "https://github.com/snort3/libdaq/archive/refs/tags/v${LIBDAQ_VERSION}.tar.gz" | tar xz
        cd "libdaq-${LIBDAQ_VERSION}"
        ./bootstrap
        ./configure --prefix=/usr/local
        make -j"${SNORT_BUILD_JOBS}"
        make install
        ldconfig

        cd "${BUILD_DIR}"
        curl -fsSL "https://github.com/snort3/snort3/archive/refs/tags/${SNORT_VERSION}.tar.gz" | tar xz
        cd "snort3-${SNORT_VERSION}"
        PKG_CONFIG_PATH="/usr/local/lib/pkgconfig${PKG_CONFIG_PATH:+:${PKG_CONFIG_PATH}}" \
            ./configure_cmake.sh --prefix=/usr/local
        cmake --build build -j "${SNORT_BUILD_JOBS}"
        cmake --install build
        ldconfig
    )
fi
/usr/local/bin/snort -V

# 2. Snort 설정 및 탐지 규칙 검증
echo "[2/5] Snort 설정 및 탐지 규칙 검증..."
install -d -m 0755 /etc/snort/rules
if [[ -f /tmp/vm-bootstrap/snort.lua ]]; then
    install -m 0644 /tmp/vm-bootstrap/snort.lua /etc/snort/snort.lua
elif [[ -f "${SCRIPT_DIR}/../security/snort/snort.lua" ]]; then
    install -m 0644 "${SCRIPT_DIR}/../security/snort/snort.lua" /etc/snort/snort.lua
else
    cat <<'EOF' > /etc/snort/snort.lua
-- 패시브 탐지 전용으로 HTTP 요청 URI, 헤더, 본문은 기록하지 않습니다.

HOME_NET = 'any'
EXTERNAL_NET = 'any'

daq = {
  modules = {
    {
      name = 'afpacket',
      mode = 'passive',
    }
  }
}

stream = {}
stream_tcp = {}
stream_udp = {}
stream_icmp = {}
http_inspect = {}

wizard = {
  hexes = {},
  spells = {
    { service = 'http', to_server = { 'GET ', 'POST ', 'HEAD ', 'PUT ', 'DELETE ', 'PATCH ', 'OPTIONS ' } }
  }
}

ips = {
  enable_builtin_rules = false,
  rules = [[
    include /etc/snort/rules/local.rules
  ]]
}

alert_json = {
  file = true,
  limit = 100,
  fields = 'timestamp proto src_addr src_port dst_addr dst_port gid sid rev msg action service'
}

file_connector = {
  {
    connector = 'extractor_file',
    name = 'extractor_conn.json',
    direction = 'transmit',
    text_format = true,
  }
}

extractor = {
  formatting = 'json',
  connector = 'extractor_file',
  time = 'unix_s',
  protocols = {
    {
      service = 'conn',
      on_events = 'eof',
      fields = 'ts uid id.orig_h id.orig_p id.resp_h id.resp_p proto service duration orig_bytes resp_bytes conn_state',
    }
  }
}
EOF
fi

if [[ -f /tmp/vm-bootstrap/local.rules ]]; then
    install -m 0644 /tmp/vm-bootstrap/local.rules /etc/snort/rules/local.rules
elif [[ -f "${SCRIPT_DIR}/../security/snort/rules/local.rules" ]]; then
    install -m 0644 "${SCRIPT_DIR}/../security/snort/rules/local.rules" /etc/snort/rules/local.rules
else
    cat <<'EOF' > /etc/snort/rules/local.rules
alert http any any -> any [8000,8100,8200] (msg:"ENSHORA_TEST_PROBE"; http_raw_uri; content:"/snort-test"; sid:1000001; rev:1;)
alert http any any -> any [8000,8100,8200] (msg:"ENSHORA_PATH_TRAVERSAL_PROBE"; http_raw_uri; content:"../"; sid:1000002; rev:1;)
alert http any any -> any [8000,8100,8200] (msg:"ENSHORA_SQLI_UNION_URI_PROBE"; http_uri; content:"UNION SELECT",nocase; sid:1000003; rev:1;)
alert http any any -> any [8000,8100,8200] (msg:"ENSHORA_SQLI_UNION_BODY_PROBE"; http_client_body; content:"UNION SELECT",nocase; sid:1000004; rev:1;)
EOF
fi
/usr/local/bin/snort -T -c /etc/snort/snort.lua

# 3. Snort 실행 스크립트 및 서비스 등록
echo "[3/5] Snort 실행 스크립트 및 서비스 등록..."
install -d -m 0755 /var/log/snort
cat <<'EOF' > /usr/local/bin/snort3-run.sh
#!/usr/bin/env bash
set -euo pipefail

RUN_DIR="/var/log/snort/run-$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir -m 0755 "${RUN_DIR}"
# 현재 실행을 포함해 최근 5회 로그만 보관합니다.
find /var/log/snort -mindepth 1 -maxdepth 1 -type d -name 'run-*' ! -path "${RUN_DIR}" -print0 |
    sort -zr | tail -z -n +5 | xargs -0r rm -rf --
ethtool -K "${SNORT_IFACE}" gro off lro off || true
cd "${RUN_DIR}"
exec /usr/local/bin/snort -c /etc/snort/snort.lua -i "${SNORT_IFACE}" -z 1 -l "${RUN_DIR}" -k none -m 022
EOF
chmod 0755 /usr/local/bin/snort3-run.sh

cat <<EOF > /etc/systemd/system/snort3.service
[Unit]
Description=Snort 3 패시브 IDS 센서
After=network-online.target

[Service]
Environment="SNORT_IFACE=${SNORT_IFACE}"
ExecStart=/usr/local/bin/snort3-run.sh
MemoryMax=256M
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

# 4. Fluent Bit 공식 저장소 등록 및 Kafka 전송 설정
echo "[4/5] Fluent Bit 설치 및 Kafka 전송 설정..."
CODENAME="$(. /etc/os-release && echo "${VERSION_CODENAME}")"
if [[ ! -s /usr/share/keyrings/fluentbit-keyring.gpg ]]; then
    curl -fsSL https://packages.fluentbit.io/fluentbit.key | gpg --dearmor --batch --yes -o /usr/share/keyrings/fluentbit-keyring.gpg
    chmod 0644 /usr/share/keyrings/fluentbit-keyring.gpg
fi
echo "deb [signed-by=/usr/share/keyrings/fluentbit-keyring.gpg] https://packages.fluentbit.io/ubuntu/${CODENAME} ${CODENAME} main" > /etc/apt/sources.list.d/fluent-bit.list
apt-get -o DPkg::Lock::Timeout=120 update
apt-get -o DPkg::Lock::Timeout=120 install -y fluent-bit
install -d -m 0755 /var/lib/fluent-bit
cat <<EOF > /etc/fluent-bit/fluent-bit.conf
[SERVICE]
    Flush         5
    Daemon        Off
    Log_Level     info
    Parsers_File  /etc/fluent-bit/parsers.conf
    HTTP_Server   On
    HTTP_Listen   0.0.0.0
    HTTP_Port     2020

[INPUT]
    Name              tail
    Alias             snort_alert
    Path              /var/log/snort/run-*/*alert_json.txt
    Tag               snort.alert
    Parser            json
    DB                /var/lib/fluent-bit/snort-alert.db
    Read_from_Head    True
    Skip_Long_Lines   On
    Refresh_Interval  5

[INPUT]
    Name              tail
    Alias             snort_conn
    Path              /var/log/snort/run-*/*extractor_conn.json*
    Tag               snort.conn
    Parser            json
    DB                /var/lib/fluent-bit/snort-conn.db
    Read_from_Head    True
    Skip_Long_Lines   On
    Refresh_Interval  5

[FILTER]
    Name   modify
    Match  snort.alert
    Add    sensor ${SENSOR_NAME}
    Add    log_type alert

[FILTER]
    Name   modify
    Match  snort.conn
    Add    sensor ${SENSOR_NAME}
    Add    log_type conn

[OUTPUT]
    Name                           kafka
    Alias                          kafka_security
    Match                          snort.*
    Brokers                        ${KAFKA_BOOTSTRAP_SERVERS}
    Topics                         ${KAFKA_IDS_TOPIC}
    Format                         json
    Timestamp_Key                  @timestamp
    Timestamp_Format               iso8601
    rdkafka.request.required.acks  1
    rdkafka.compression.codec      gzip
EOF
FLUENT_BIT_BIN="$(command -v fluent-bit || echo /opt/fluent-bit/bin/fluent-bit)"
"${FLUENT_BIT_BIN}" --dry-run -c /etc/fluent-bit/fluent-bit.conf

# 5. 서비스 기동 및 상태 확인
echo "[5/5] Snort 3 및 Fluent Bit 기동 확인..."
systemctl daemon-reload
systemctl enable snort3 fluent-bit
systemctl restart snort3 fluent-bit
DEADLINE=$((SECONDS + 10))
until systemctl is-active --quiet snort3 && systemctl is-active --quiet fluent-bit; do
    if (( SECONDS >= DEADLINE )); then
        echo "[오류] 센서 기동에 실패했습니다. journalctl -u snort3 -u fluent-bit를 확인하세요."
        exit 1
    fi
    sleep 1
done

echo ""
echo "패시브 IDS 센서 설정 완료!"
echo "  - 센서 이름       : ${SENSOR_NAME}"
echo "  - 감시 인터페이스 : ${SNORT_IFACE}"
echo "  - Snort 3 상태    : $(systemctl is-active snort3)"
echo "  - Fluent Bit 상태 : $(systemctl is-active fluent-bit)"
echo "  - Kafka 브로커    : ${KAFKA_BOOTSTRAP_SERVERS}"
echo "  - Kafka 토픽      : ${KAFKA_IDS_TOPIC}"
