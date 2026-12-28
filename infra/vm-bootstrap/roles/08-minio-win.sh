#!/usr/bin/env bash
# 역할: Windows 호스트 PC용 네이티브 MinIO(minio.exe) 설치 및 작업 스케줄러 자동 실행 등록
# 실행 환경: Windows Git Bash (부팅 시 자동 실행 및 방화벽 등록을 위해 관리자 권한 실행 권장)
# 필수 환경변수 (기존 start-minio.cmd 가 없을 때):
#   MINIO_ROOT_USER     (예: admin)
#   MINIO_ROOT_PASSWORD (관리자 비밀번호, 8자 이상 권장)
# 선택 환경변수:
#   MINIO_VOLUMES            (기본: ${MINIO_DATA_DIR} 단일 노드, 2노드 분산 예시: http://192.168.0.16{1...2}:9000/C:/minio/data-0{1...2})
#   MINIO_OPTS               (기본: --address :9000 --console-address :9001)
#   MINIO_INSTALL_DIR        (기본: C:\minio)
#   MINIO_DATA_DIR           (기본: C:\minio\data-01)
#   MINIO_TASK_NAME          (기본: Enshora-MinIO)
#   MINIO_VERSION            (기본: latest)
#   MINIO_REINSTALL          (기본: false, true 지정 시 minio.exe 재빌드)
#   MINIO_CONFIGURE_FIREWALL (기본: true, TCP 9000/9001 인바운드 규칙 등록)
#   MINIO_START_NOW          (기본: true, 작업 스케줄러 등록 직후 즉시 실행)

set -euo pipefail

case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) ;;
    *)
        echo "[오류] 이 스크립트는 Windows Git Bash 전용입니다. 리눅스 VM에서는 roles/08-minio.sh를 사용하세요."
        exit 1
        ;;
esac

to_win_path() {
    cygpath -w "$1"
}

to_posix_path() {
    cygpath -u "$1"
}

MINIO_ROOT_USER="${MINIO_ROOT_USER:-}"
MINIO_ROOT_PASSWORD="${MINIO_ROOT_PASSWORD:-}"
MINIO_INSTALL_DIR="${MINIO_INSTALL_DIR:-C:\\minio}"
MINIO_DATA_DIR="${MINIO_DATA_DIR:-${MINIO_INSTALL_DIR}\\data-01}"
MINIO_OPTS="${MINIO_OPTS:---address :9000 --console-address :9001}"
MINIO_TASK_NAME="${MINIO_TASK_NAME:-Enshora-MinIO}"
MINIO_VERSION="${MINIO_VERSION:-latest}"
MINIO_REINSTALL="${MINIO_REINSTALL:-false}"
MINIO_CONFIGURE_FIREWALL="${MINIO_CONFIGURE_FIREWALL:-true}"
MINIO_START_NOW="${MINIO_START_NOW:-true}"

INSTALL_DIR_WIN="$(to_win_path "${MINIO_INSTALL_DIR}")"
INSTALL_DIR_POSIX="$(to_posix_path "${INSTALL_DIR_WIN}")"
DATA_DIR_WIN="$(to_win_path "${MINIO_DATA_DIR}")"
DATA_DIR_POSIX="$(to_posix_path "${DATA_DIR_WIN}")"
MINIO_VOLUMES="${MINIO_VOLUMES:-${DATA_DIR_WIN}}"

START_CMD_POSIX="${INSTALL_DIR_POSIX}/start-minio.cmd"
START_CMD_WIN="${INSTALL_DIR_WIN}\\start-minio.cmd"
MINIO_EXE_POSIX="${INSTALL_DIR_POSIX}/minio.exe"
MINIO_EXE_WIN="${INSTALL_DIR_WIN}\\minio.exe"
LOG_DIR_POSIX="${INSTALL_DIR_POSIX}/logs"
LOG_FILE_WIN="${INSTALL_DIR_WIN}\\logs\\minio.log"

if [ ! -f "${START_CMD_POSIX}" ] && { [ -z "${MINIO_ROOT_USER}" ] || [ -z "${MINIO_ROOT_PASSWORD}" ]; }; then
    echo "[오류] MINIO_ROOT_USER와 MINIO_ROOT_PASSWORD를 지정해 주세요."
    exit 1
fi

IS_ADMIN=false
if MSYS_NO_PATHCONV=1 net.exe session >/dev/null 2>&1; then
    IS_ADMIN=true
fi

echo "============================================================"
echo "  [역할: minio-win] Windows 네이티브 MinIO 설치"
echo "  INSTALL=${INSTALL_DIR_WIN} | DATA=${DATA_DIR_WIN}"
echo "  VOLUMES=${MINIO_VOLUMES}"
echo "  관리자 권한=${IS_ADMIN}"
echo "============================================================"

# 1. Go 확인 및 minio.exe 빌드/설치
echo "[1/5] Go 및 minio.exe(${MINIO_VERSION}) 설치 확인..."
mkdir -p "${INSTALL_DIR_POSIX}" "${DATA_DIR_POSIX}" "${LOG_DIR_POSIX}"

if [ ! -f "${MINIO_EXE_POSIX}" ] || [ "${MINIO_REINSTALL}" = "true" ]; then
    if ! command -v go >/dev/null 2>&1; then
        if [ -x "/c/Program Files/Go/bin/go.exe" ]; then
            export PATH="/c/Program Files/Go/bin:${PATH}"
        elif [ -x "${INSTALL_DIR_POSIX}/tools/go/bin/go.exe" ]; then
            export PATH="${INSTALL_DIR_POSIX}/tools/go/bin:${PATH}"
        elif [ "${IS_ADMIN}" = "true" ] && command -v winget.exe >/dev/null 2>&1; then
            echo "  - Go가 없어 winget으로 GoLang.Go 설치를 시도합니다..."
            MSYS_NO_PATHCONV=1 winget.exe install --id GoLang.Go -e --silent \
                --accept-package-agreements --accept-source-agreements
            export PATH="/c/Program Files/Go/bin:${PATH}"
        else
            echo "  - Go가 없어 공식 포터블 Go(.zip)를 다운로드합니다..."
            GO_VER="$(curl -fsSL 'https://go.dev/VERSION?m=text' | head -n 1 | tr -d '\r')"
            GO_ZIP_POSIX="${INSTALL_DIR_POSIX}/tools/${GO_VER}.windows-amd64.zip"
            mkdir -p "${INSTALL_DIR_POSIX}/tools"
            curl -fsSL -o "${GO_ZIP_POSIX}" "https://go.dev/dl/${GO_VER}.windows-amd64.zip"
            rm -rf "${INSTALL_DIR_POSIX}/tools/go"
            if command -v unzip >/dev/null 2>&1; then
                unzip -q "${GO_ZIP_POSIX}" -d "${INSTALL_DIR_POSIX}/tools"
            else
                GO_ZIP_WIN="$(to_win_path "${GO_ZIP_POSIX}")"
                TOOLS_DIR_WIN="$(to_win_path "${INSTALL_DIR_POSIX}/tools")"
                powershell.exe -NoProfile -Command "Expand-Archive -LiteralPath '${GO_ZIP_WIN}' -DestinationPath '${TOOLS_DIR_WIN}' -Force"
            fi
            rm -f "${GO_ZIP_POSIX}"
            export PATH="${INSTALL_DIR_POSIX}/tools/go/bin:${PATH}"
        fi
    fi

    if ! command -v go >/dev/null 2>&1; then
        echo "[오류] Go가 설치되어 있지 않습니다. https://go.dev/dl/ 에서 설치 후 다시 실행하세요."
        exit 1
    fi

    go install -v "github.com/minio/minio@${MINIO_VERSION}"
    GOPATH_POSIX="$(to_posix_path "$(go env GOPATH)")"
    BUILT_BIN="${GOPATH_POSIX}/bin/minio.exe"
    if [ ! -f "${BUILT_BIN}" ]; then
        echo "[오류] 빌드된 minio.exe를 찾을 수 없습니다: ${BUILT_BIN}"
        exit 1
    fi
    cp -f "${BUILT_BIN}" "${MINIO_EXE_POSIX}"
else
    echo "  - 기존 ${MINIO_EXE_WIN} 확인 완료 (재빌드 생략)"
fi

# 2. 데이터 디렉터리 확인
echo "[2/5] 데이터 디렉터리 확인 (${DATA_DIR_WIN})..."
mkdir -p "${DATA_DIR_POSIX}"
echo "  - 준비 완료: ${DATA_DIR_WIN}"

# 3. 실행 배치 스크립트 생성 (비밀번호 등 환경변수 포함)
echo "[3/5] 실행 스크립트 생성 (${START_CMD_WIN})..."
if [ -n "${MINIO_ROOT_USER}" ] && [ -n "${MINIO_ROOT_PASSWORD}" ]; then
    cat <<EOF > "${START_CMD_POSIX}"
@echo off
setlocal
set "MINIO_ROOT_USER=${MINIO_ROOT_USER}"
set "MINIO_ROOT_PASSWORD=${MINIO_ROOT_PASSWORD}"
set "MINIO_VOLUMES=${MINIO_VOLUMES}"
set "MINIO_OPTS=${MINIO_OPTS}"
"${MINIO_EXE_WIN}" server %MINIO_OPTS% %MINIO_VOLUMES% >> "${LOG_FILE_WIN}" 2>&1
EOF
    # Windows cmd.exe 호환을 위해 CRLF 변환
    sed -i 's/\r$//' "${START_CMD_POSIX}"
    sed -i 's/$/\r/' "${START_CMD_POSIX}"

    if [ "${IS_ADMIN}" = "true" ]; then
        MSYS_NO_PATHCONV=1 icacls.exe "${START_CMD_WIN}" /inheritance:r \
            /grant:r "SYSTEM:(F)" "Administrators:(F)" >/dev/null 2>&1 || true
    fi
else
    echo "  - MINIO_ROOT_USER / MINIO_ROOT_PASSWORD 미지정 — 기존 ${START_CMD_WIN}를 유지합니다."
fi

# 4. Windows 방화벽 인바운드 규칙 등록 (9000 / 9001)
echo "[4/5] Windows 방화벽 포트(9000, 9001) 설정..."
if [ "${MINIO_CONFIGURE_FIREWALL}" = "true" ]; then
    if [ "${IS_ADMIN}" = "true" ]; then
        for PORT in 9000 9001; do
            RULE_NAME="Enshora-MinIO-${PORT}"
            MSYS_NO_PATHCONV=1 netsh.exe advfirewall firewall delete rule name="${RULE_NAME}" >/dev/null 2>&1 || true
            MSYS_NO_PATHCONV=1 netsh.exe advfirewall firewall add rule \
                name="${RULE_NAME}" dir=in action=allow protocol=TCP localport="${PORT}" >/dev/null
        done
        echo "  - 인바운드 허용 완료: TCP 9000 (API), TCP 9001 (Console)"
    else
        echo "  - [경고] 관리자 권한이 없어 방화벽 등록을 건너뜁니다. 관리자 터미널에서 아래 명령을 실행하세요:"
        echo "      netsh advfirewall firewall add rule name=\"Enshora-MinIO-9000\" dir=in action=allow protocol=TCP localport=9000"
        echo "      netsh advfirewall firewall add rule name=\"Enshora-MinIO-9001\" dir=in action=allow protocol=TCP localport=9001"
    fi
else
    echo "  - MINIO_CONFIGURE_FIREWALL=false — 방화벽 설정을 건너뜁니다."
fi

# 5. Windows 작업 스케줄러 등록 (부팅 시 자동 실행) 및 시작
echo "[5/5] 작업 스케줄러(${MINIO_TASK_NAME}) 등록 및 실행..."
if [ "${IS_ADMIN}" = "true" ]; then
    MSYS_NO_PATHCONV=1 schtasks.exe /Create \
        /TN "${MINIO_TASK_NAME}" \
        /TR "cmd.exe /c \"${START_CMD_WIN}\"" \
        /SC ONSTART \
        /RU SYSTEM \
        /RL HIGHEST \
        /F >/dev/null
    echo "  - 작업 스케줄러 등록 완료 (부팅 시 SYSTEM 계정으로 자동 실행)"

    if [ "${MINIO_START_NOW}" = "true" ]; then
        MSYS_NO_PATHCONV=1 schtasks.exe /End /TN "${MINIO_TASK_NAME}" >/dev/null 2>&1 || true
        MSYS_NO_PATHCONV=1 schtasks.exe /Run /TN "${MINIO_TASK_NAME}" >/dev/null
        echo "  - MinIO 작업 즉시 실행 요청 완료"
    fi
else
    echo "  - [경고] 관리자 권한이 없어 작업 스케줄러 등록을 건너뜁니다."
    echo "           Git Bash를 '관리자 권한으로 실행'한 뒤 다시 실행하거나, 수동으로 실행하세요:"
    echo "           cmd.exe /c \"${START_CMD_WIN}\""
fi

echo ""
echo "Windows MinIO 설치 완료!"
echo "  - 바이너리  : ${MINIO_EXE_WIN}"
echo "  - 실행파일  : ${START_CMD_WIN}"
echo "  - 로그파일  : ${LOG_FILE_WIN}"
echo "  - 볼륨      : ${MINIO_VOLUMES}"
echo "  - 포트      : API :9000 / Console :9001"
