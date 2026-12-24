"""로컬 쇼츠 편집본(.mp4 + .jpg)을 미디어 호스트로 증분 SFTP 동기화하는 스크립트.

Nginx가 반쪽 파일을 읽지 않도록 .part 임시 파일로 전송한 뒤 rename으로 원자 교체합니다.
접속 정보는 CLI 인자 또는 환경변수(SHORTS_HOST_IP, SHORTS_HOST_USER, SHORTS_HOST_PASSWORD)로 받습니다.
"""

from __future__ import annotations

import argparse
import contextlib
import logging
import os
import sys
import time
from pathlib import Path

import paramiko

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def connect_ssh(host: str, user: str, password: str | None) -> paramiko.SSHClient:
    """대상 호스트에 SSH 연결을 생성한다."""
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(host, username=user, password=password or None, timeout=15)
    return client


def get_remote_free_gb(client: paramiko.SSHClient, drive_letter: str) -> float:
    """Windows 호스트의 지정 드라이브 여유 공간(GiB)을 조회한다."""
    cmd = f"[math]::Round((Get-PSDrive {drive_letter}).Free / 1GB, 2)"
    _, stdout, _ = client.exec_command(cmd, timeout=20)
    return float(stdout.read().decode("utf-8", "replace").strip().splitlines()[-1])


def list_remote_files(sftp: paramiko.SFTPClient, remote_dir: str) -> dict[str, int]:
    """원격 디렉터리의 완료 파일명과 바이트 크기 맵을 반환한다."""
    result: dict[str, int] = {}
    for attr in sftp.listdir_attr(remote_dir):
        if not attr.filename.endswith(".part"):
            result[attr.filename] = int(attr.st_size)
    return result


def atomic_upload(
    sftp: paramiko.SFTPClient, remote_dir: str, local_path: Path, remote_name: str
) -> None:
    """임시 .part 파일로 업로드한 뒤 최종 파일명으로 원자 교체한다."""
    base = remote_dir.rstrip("/")
    tmp_remote = f"{base}/{remote_name}.part"
    final_remote = f"{base}/{remote_name}"
    try:
        sftp.remove(tmp_remote)
    except OSError:
        pass
    sftp.put(str(local_path), tmp_remote)
    try:
        sftp.remove(final_remote)
    except OSError:
        pass
    sftp.rename(tmp_remote, final_remote)


def main() -> int:
    parser = argparse.ArgumentParser(description="쇼츠 편집본 증분 SFTP 동기화")
    parser.add_argument("--host", default=os.environ.get("SHORTS_HOST_IP", ""))
    parser.add_argument("--user", default=os.environ.get("SHORTS_HOST_USER", ""))
    parser.add_argument(
        "--password", default=os.environ.get("SHORTS_HOST_PASSWORD", "")
    )
    parser.add_argument(
        "--remote-dir",
        default=os.environ.get("SHORTS_REMOTE_DIR", "/C:/media/shorts/pixabay"),
    )
    parser.add_argument(
        "--local-dir",
        default=os.environ.get("SHORTS_LOCAL_DIR", "./shorts_output"),
    )
    parser.add_argument("--drive-letter", default="C")
    parser.add_argument("--poll-sec", type=int, default=30)
    parser.add_argument("--min-host-free-gb", type=float, default=15.0)
    parser.add_argument("--once", action="store_true", help="1회 동기화 후 종료")
    args = parser.parse_args()

    if not args.host or not args.user:
        raise RuntimeError(
            "--host/--user 또는 SHORTS_HOST_IP/SHORTS_HOST_USER를 설정하세요."
        )

    local_dir = Path(args.local_dir)
    logger.info(
        "증분 SFTP 동기화 시작: %s -> %s:%s (poll=%ds, min_free=%.1fGiB)",
        local_dir,
        args.host,
        args.remote_dir,
        args.poll_sec,
        args.min_host_free_gb,
    )

    uploaded_pairs = 0
    uploaded_bytes = 0
    client: paramiko.SSHClient | None = None
    sftp: paramiko.SFTPClient | None = None
    remote_files: dict[str, int] = {}
    last_free_check = 0.0
    host_free_gb = 999.0

    while True:
        try:
            if client is None or sftp is None:
                client = connect_ssh(args.host, args.user, args.password)
                sftp = client.open_sftp()
                remote_files = list_remote_files(sftp, args.remote_dir)
                host_free_gb = get_remote_free_gb(client, args.drive_letter)
                last_free_check = time.time()
                logger.info(
                    "원격 연결 완료: 기존 파일 %d개, 호스트 여유 %.2f GiB",
                    len(remote_files),
                    host_free_gb,
                )

            now = time.time()
            if now - last_free_check > 120:
                host_free_gb = get_remote_free_gb(client, args.drive_letter)
                last_free_check = now

            if host_free_gb < args.min_host_free_gb:
                logger.warning(
                    "호스트 여유 공간 부족(%.2f GiB < %.1f GiB). 안전 종료합니다.",
                    host_free_gb,
                    args.min_host_free_gb,
                )
                break

            pending: list[tuple[Path, Path]] = []
            if local_dir.exists():
                for mp4 in sorted(local_dir.glob("*.mp4")):
                    if mp4.name.endswith(".tmp.mp4"):
                        continue
                    jpg = mp4.with_suffix(".jpg")
                    if not jpg.exists():
                        continue
                    try:
                        st_mp4 = mp4.stat()
                        st_jpg = jpg.stat()
                    except OSError:
                        continue
                    if (now - st_mp4.st_mtime) < 3.0 or (now - st_jpg.st_mtime) < 3.0:
                        continue
                    if (
                        remote_files.get(mp4.name) == st_mp4.st_size
                        and remote_files.get(jpg.name) == st_jpg.st_size
                    ):
                        continue
                    pending.append((mp4, jpg))

            if not pending:
                if args.once:
                    logger.info("동기화할 신규 파일이 없어 종료합니다.")
                    break
                time.sleep(args.poll_sec)
                continue

            logger.info(
                "신규 %d쌍 전송 시작 (호스트 여유 %.2f GiB)", len(pending), host_free_gb
            )
            for mp4, jpg in pending:
                if time.time() - last_free_check > 120:
                    host_free_gb = get_remote_free_gb(client, args.drive_letter)
                    last_free_check = time.time()
                    if host_free_gb < args.min_host_free_gb:
                        logger.warning(
                            "호스트 여유 공간 부족(%.2f GiB < %.1f GiB). 중단합니다.",
                            host_free_gb,
                            args.min_host_free_gb,
                        )
                        return 0

                t0 = time.time()
                st_mp4 = mp4.stat().st_size
                st_jpg = jpg.stat().st_size
                if remote_files.get(mp4.name) != st_mp4:
                    atomic_upload(sftp, args.remote_dir, mp4, mp4.name)
                    remote_files[mp4.name] = st_mp4
                if remote_files.get(jpg.name) != st_jpg:
                    atomic_upload(sftp, args.remote_dir, jpg, jpg.name)
                    remote_files[jpg.name] = st_jpg

                uploaded_pairs += 1
                uploaded_bytes += st_mp4 + st_jpg
                dt = max(time.time() - t0, 0.01)
                mb = (st_mp4 + st_jpg) / (1024 * 1024)
                if uploaded_pairs <= 5 or uploaded_pairs % 10 == 0:
                    logger.info(
                        "[synced +%04d] %s (%.1f MB / %.1fs = %.1f MB/s, 누적 %.2f GiB)",
                        uploaded_pairs,
                        mp4.stem,
                        mb,
                        dt,
                        mb / dt,
                        uploaded_bytes / (1024**3),
                    )

            if args.once:
                break

        except (OSError, RuntimeError, paramiko.SSHException) as exc:
            logger.warning(
                "동기화 오류(%s: %s), 15초 후 재연결합니다.", type(exc).__name__, exc
            )
            for handle in (sftp, client):
                if handle is not None:
                    with contextlib.suppress(OSError, paramiko.SSHException):
                        handle.close()
            sftp = None
            client = None
            if args.once:
                return 1
            time.sleep(15)

    return 0


if __name__ == "__main__":
    sys.exit(main())
