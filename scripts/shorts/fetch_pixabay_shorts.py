"""Pixabay 식품 쇼츠 수집·9:16 크롭·썸네일 추출·Google Drive 원본 백업 스크립트.

원본(.mp4)은 임시 폴더에 내려받은 뒤 9:16 편집본(.mp4)과 첫 프레임 썸네일(.jpg)을
로컬 폴더에 저장하고, --drive-raw-id가 지정된 경우 원본만 Google Drive에 업로드한 뒤
로컬 임시 원본을 즉시 삭제합니다. 기존 manifest.json의 pixabay_id는 자동으로 건너뜁니다.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

THUMB_WIDTH = 540
THUMB_HEIGHT = 960
THUMB_JPEG_QUALITY = 78

CATEGORIES: list[dict[str, Any]] = [
    {
        "slug": "beef_steak",
        "ko": "소고기·스테이크",
        "queries": [
            "steak grill",
            "beef cooking",
            "bbq meat",
            "ribs meat",
            "barbecue fire meat",
            "roast beef",
            "meat slicing",
            "grill burger",
            "beef stew",
            "wagyu steak",
        ],
    },
    {
        "slug": "pork_chicken",
        "ko": "닭·돼지고기",
        "queries": [
            "roasted chicken",
            "fried chicken",
            "pork meat",
            "bacon cooking",
            "chicken wings",
            "sausage grill",
            "grilled chicken",
            "ham pork",
            "turkey roast",
            "chicken curry",
        ],
    },
    {
        "slug": "seafood",
        "ko": "수산물·해산물",
        "queries": [
            "salmon cooking",
            "shrimp seafood",
            "sushi fish",
            "crab lobster",
            "grilled fish",
            "oyster mussel",
            "squid calamari",
            "tuna sashimi",
            "seafood soup",
            "fish fillet",
        ],
    },
    {
        "slug": "fruits",
        "ko": "과일·청과",
        "queries": [
            "fresh fruit",
            "strawberry berry",
            "orange citrus",
            "apple peach grape",
            "watermelon melon",
            "mango pineapple",
            "cherry blueberry",
            "banana kiwi",
            "fruit cutting",
            "lemon lime",
        ],
    },
    {
        "slug": "vegetables",
        "ko": "채소·샐러드",
        "queries": [
            "fresh vegetables",
            "salad bowl",
            "tomato avocado",
            "broccoli carrot",
            "mushroom cooking",
            "potato cooking",
            "onion garlic",
            "pepper chili",
            "spinach lettuce",
            "corn pumpkin",
        ],
    },
    {
        "slug": "noodles_soup",
        "ko": "면·국물·요리",
        "queries": [
            "ramen noodle",
            "soup stew",
            "pasta cooking",
            "spaghetti",
            "udon soba",
            "noodle soup",
            "lasagna macaroni",
            "pho noodle",
            "hot pot soup",
            "tomato soup",
        ],
    },
    {
        "slug": "rice_meal",
        "ko": "밥·볶음·밀키트",
        "queries": [
            "fried rice",
            "stir fry",
            "asian food",
            "curry meal",
            "paella risotto",
            "rice bowl",
            "bento meal",
            "taco burrito",
            "lunch box",
            "dinner plate",
        ],
    },
    {
        "slug": "korean_asian",
        "ko": "한식·아시안",
        "queries": [
            "korean food",
            "dumpling",
            "kimchi",
            "tofu cooking",
            "bibimbap",
            "dim sum",
            "spring roll",
            "japanese food",
            "chinese food",
            "thai food",
        ],
    },
    {
        "slug": "bakery_dessert",
        "ko": "베이커리·디저트",
        "queries": [
            "bread bakery",
            "cake dessert",
            "chocolate pastry",
            "croissant cookie",
            "cupcake macaron",
            "pie tart",
            "baking dough",
            "brownie fudge",
            "cinnamon roll",
            "baguette loaf",
        ],
    },
    {
        "slug": "icecream_snack",
        "ko": "아이스크림·간식",
        "queries": [
            "ice cream",
            "pancake waffle",
            "donut muffin",
            "pizza burger",
            "french fries",
            "popcorn chips",
            "hot dog",
            "crepe churros",
            "gelato sorbet",
            "candy sweet",
        ],
    },
    {
        "slug": "coffee_tea",
        "ko": "커피·차·음료",
        "queries": [
            "coffee espresso",
            "iced coffee",
            "tea pouring",
            "latte matcha",
            "cappuccino mocha",
            "coffee beans",
            "green tea",
            "cocktail drink",
            "lemonade soda",
            "hot chocolate",
        ],
    },
    {
        "slug": "dairy_cheese",
        "ko": "치즈·유제품·꿀",
        "queries": [
            "cheese melting",
            "milk pouring",
            "honey butter",
            "yogurt cream",
            "mozzarella pizza",
            "cheese slice",
            "whipped cream",
            "ice cream milk",
            "honeycomb syrup",
            "butter melting",
        ],
    },
    {
        "slug": "healthy_nuts",
        "ko": "견과·건강식품",
        "queries": [
            "nuts healthy",
            "olive oil",
            "smoothie juice",
            "oatmeal granola",
            "almond walnut",
            "avocado toast",
            "green smoothie",
            "chia seed",
            "protein bowl",
            "fresh juice",
        ],
    },
    {
        "slug": "eggs_breakfast",
        "ko": "달걀·브런치",
        "queries": [
            "egg cooking",
            "breakfast food",
            "omelette",
            "sandwich toast",
            "fried egg",
            "boiled egg",
            "brunch table",
            "bagel toast",
            "scrambled eggs",
            "french toast",
        ],
    },
    {
        "slug": "kitchen_prep",
        "ko": "식재료·조리",
        "queries": [
            "chopping vegetables",
            "cooking pan",
            "chef kitchen",
            "spices herbs",
            "wok fire",
            "boiling water",
            "sauce pouring",
            "baking oven",
            "flour dough",
            "grilling food",
        ],
    },
]

USER_AGENT = "EnshoraFoodShortsCollector/2.0"


def get_api_key() -> str:
    """환경변수 또는 Windows 사용자 환경변수에서 PIXABAY_API_KEY를 읽는다."""
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if key:
        return key
    if os.name == "nt":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as reg:
                val, _ = winreg.QueryValueEx(reg, "PIXABAY_API_KEY")
                if val and str(val).strip():
                    return str(val).strip()
        except OSError:
            pass
    raise RuntimeError("PIXABAY_API_KEY 환경변수가 설정되지 않았습니다.")


def api_search(
    api_key: str, query: str, page: int = 1, per_page: int = 100
) -> dict[str, Any]:
    """Pixabay Video API를 호출하고 레이트 리밋을 준수한다."""
    params = urllib.parse.urlencode(
        {
            "key": api_key,
            "q": query,
            "video_type": "film",
            "order": "popular",
            "safesearch": "true",
            "page": page,
            "per_page": per_page,
        }
    )
    url = f"https://pixabay.com/api/videos/?{params}"
    for _ in range(4):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                rem = resp.headers.get("X-RateLimit-Remaining")
                reset = resp.headers.get("X-RateLimit-Reset")
                data = json.loads(resp.read().decode("utf-8"))
                if rem is not None and rem.isdigit() and int(rem) <= 15:
                    wait_s = int(reset) + 2 if (reset and reset.isdigit()) else 62
                    logger.info(
                        "Pixabay 레이트 리밋 대기: remaining=%s, sleep=%ss", rem, wait_s
                    )
                    time.sleep(wait_s)
                else:
                    time.sleep(1.0)
                return data
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                retry_after = exc.headers.get("Retry-After")
                wait_s = (
                    int(retry_after) + 2
                    if (retry_after and retry_after.isdigit())
                    else 65
                )
                logger.warning(
                    "Pixabay 429 응답: query=%s p%d, sleep=%ss", query, page, wait_s
                )
                time.sleep(wait_s)
                continue
            if exc.code == 400:
                return {"hits": [], "totalHits": 0}
            raise
    raise RuntimeError(f"Pixabay API 조회 실패: query={query} page={page}")


def pick_best_stream(
    videos_obj: dict[str, Any], max_raw_mb: float
) -> tuple[str, dict[str, Any]] | None:
    """용량 상한 내에서 가장 높은 화질의 스트림을 선택한다."""
    for tier in ("large", "medium", "small", "tiny"):
        info = videos_obj.get(tier)
        if not (isinstance(info, dict) and info.get("url")):
            continue
        size_bytes = int(info.get("size", 0) or 0)
        if tier == "large" and size_bytes > max_raw_mb * 1024 * 1024:
            med = videos_obj.get("medium")
            if isinstance(med, dict) and med.get("url"):
                return "medium", med
        return tier, info
    return None


def download_file(url: str, dest: Path) -> None:
    """임시 .part 파일로 다운로드한 뒤 원자적으로 이름을 바꾼다."""
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as resp, tmp.open("wb") as out:
                shutil.copyfileobj(resp, out, length=1024 * 256)
            tmp.replace(dest)
            time.sleep(0.5)
            return
        except urllib.error.HTTPError as exc:
            tmp.unlink(missing_ok=True)
            if exc.code == 429 and attempt < 4:
                retry_after = exc.headers.get("Retry-After")
                wait_s = (
                    int(retry_after) + 2
                    if (retry_after and retry_after.isdigit())
                    else min(90, 15 * (attempt + 1))
                )
                logger.warning("CDN 429 대기: %s, sleep=%ss", dest.name, wait_s)
                time.sleep(wait_s)
                continue
            raise
        except Exception:
            tmp.unlink(missing_ok=True)
            if attempt == 4:
                raise
            time.sleep(3.0 * (attempt + 1))


def probe_video(ffprobe_bin: str, path: Path) -> dict[str, Any]:
    """ffprobe로 영상 해상도·길이·오디오 정보를 추출한다."""
    cmd = [
        ffprobe_bin,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    info = json.loads(res.stdout)
    streams = info.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = info.get("format", {})
    return {
        "width": int(v_stream.get("width", 0)),
        "height": int(v_stream.get("height", 0)),
        "duration": float(fmt.get("duration", 0.0) or 0.0),
        "video_codec": v_stream.get("codec_name", ""),
        "audio_codec": a_stream.get("codec_name", "") if a_stream else None,
        "has_audio": a_stream is not None,
    }


def make_short_and_thumb(
    ffmpeg_bin: str,
    ffprobe_bin: str,
    raw_path: Path,
    short_path: Path,
    thumb_path: Path,
    ffmpeg_threads: int = 0,
) -> dict[str, Any]:
    """9:16 고화질 편집본(.mp4)과 첫 프레임 썸네일(.jpg)을 생성한다."""
    meta = probe_video(ffprobe_bin, raw_path)
    w, h = meta["width"], meta["height"]
    if w <= 0 or h <= 0:
        raise RuntimeError(f"유효하지 않은 영상 해상도: {raw_path}")

    target_ratio = 9.0 / 16.0
    actual_ratio = w / h
    already_9_16 = abs(actual_ratio - target_ratio) <= 0.015
    thread_args = ["-threads", str(ffmpeg_threads)] if ffmpeg_threads > 0 else []

    tmp_short = short_path.with_suffix(".tmp.mp4")
    vf = ""
    if already_9_16:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            str(raw_path),
            "-map",
            "0:v:0",
            "-map",
            "0:a?",
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            str(tmp_short),
        ]
        cropped = False
    else:
        crop_w = int(min(w, h * 9.0 / 16.0)) // 2 * 2
        crop_h = int(min(h, w * 16.0 / 9.0)) // 2 * 2
        vf = f"crop={crop_w}:{crop_h}:(iw-{crop_w})/2:(ih-{crop_h})/2"
        cmd = [
            ffmpeg_bin,
            "-y",
            *thread_args,
            "-i",
            str(raw_path),
            "-map",
            "0:v:0",
            "-map",
            "0:a?",
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-preset",
            "medium",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            str(tmp_short),
        ]
        cropped = True

    try:
        subprocess.run(cmd, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError:
        fallback_cmd = [
            ffmpeg_bin,
            "-y",
            *thread_args,
            "-i",
            str(raw_path),
            "-map",
            "0:v:0",
            "-map",
            "0:a?",
            *(["-vf", vf] if cropped else []),
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-preset",
            "medium",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(tmp_short),
        ]
        subprocess.run(fallback_cmd, capture_output=True, text=True, check=True)
    tmp_short.replace(short_path)

    tmp_thumb = thumb_path.with_suffix(".tmp.jpg")
    thumb_cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(short_path),
        "-vf",
        f"scale={THUMB_WIDTH}:{THUMB_HEIGHT}:flags=lanczos",
        "-frames:v",
        "1",
    ]
    try:
        from PIL import Image
    except ImportError:
        Image = None

    try:
        if Image is None:
            subprocess.run(
                [*thumb_cmd, "-q:v", "5", str(tmp_thumb)],
                capture_output=True,
                check=True,
            )
        else:
            frame = subprocess.run(
                [*thumb_cmd, "-f", "image2pipe", "-vcodec", "png", "-"],
                capture_output=True,
                check=True,
            )
            with Image.open(BytesIO(frame.stdout)) as image:
                image.convert("RGB").save(
                    tmp_thumb,
                    quality=THUMB_JPEG_QUALITY,
                    optimize=True,
                    progressive=True,
                )
        tmp_thumb.replace(thumb_path)
    finally:
        tmp_thumb.unlink(missing_ok=True)

    short_meta = probe_video(ffprobe_bin, short_path)
    return {
        "raw_meta": meta,
        "short_meta": short_meta,
        "cropped": cropped,
    }


def run_gdrive_with_retry(
    gdrive_bin: str, args: list[str], gdrive_lock: threading.Lock
) -> str:
    """gdrive CLI 명령을 백오프 재시도와 함께 실행한다."""
    last_err = ""
    for attempt in range(6):
        with gdrive_lock:
            res = subprocess.run(
                [gdrive_bin, *args], check=False, capture_output=True, text=True
            )
        if res.returncode == 0:
            return res.stdout.strip()
        last_err = (res.stderr or res.stdout or "").strip()
        lower = last_err.lower()
        if "no credentials found" in lower or "needs authentication" in lower:
            raise RuntimeError(f"GDRIVE_AUTH_ERROR: {last_err[:200]}")
        if (
            "ratelimitexceeded" in lower
            or "rate_limit_exceeded" in lower
            or "quota exceeded" in lower
            or "429" in lower
        ):
            wait_s = min(65, 10 * (attempt + 1))
            logger.info("Google Drive 레이트 리밋 대기: sleep=%ss", wait_s)
            time.sleep(wait_s)
            continue
        if "storagequotaexceeded" in lower or "storage quota" in lower:
            raise RuntimeError(f"GDRIVE_STORAGE_FULL: {last_err}")
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"gdrive {' '.join(args[:3])} 실패: {last_err[:240]}")


def save_local_manifests(
    work_dir: Path, items: list[dict[str, Any]]
) -> tuple[Path, Path]:
    """manifest.json과 manifest.csv를 원자적으로 저장한다."""
    manifest_json = work_dir / "manifest.json"
    tmp_json = work_dir / "manifest.json.tmp"
    payload = {
        "source": "pixabay",
        "updated_at": datetime.now(UTC).isoformat(),
        "total_count": len(items),
        "items": items,
    }
    tmp_json.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    tmp_json.replace(manifest_json)

    manifest_csv = work_dir / "manifest.csv"
    tmp_csv = work_dir / "manifest.csv.tmp"
    fieldnames = [
        "pixabay_id",
        "category_slug",
        "category_ko",
        "query",
        "tags",
        "duration_sec",
        "has_audio",
        "cropped",
        "raw_file",
        "raw_resolution",
        "raw_size_mb",
        "short_file",
        "short_resolution",
        "short_size_mb",
        "thumbnail_file",
        "views",
        "downloads",
        "likes",
        "user",
        "page_url",
    ]
    with tmp_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for it in items:
            writer.writerow(
                {
                    "pixabay_id": it["pixabay_id"],
                    "category_slug": it["category_slug"],
                    "category_ko": it["category_ko"],
                    "query": it["query"],
                    "tags": it["tags"],
                    "duration_sec": round(it["duration_sec"], 2),
                    "has_audio": it["has_audio"],
                    "cropped": it["cropped"],
                    "raw_file": it["raw_file"],
                    "raw_resolution": f"{it['raw_width']}x{it['raw_height']}",
                    "raw_size_mb": round(it["raw_size_bytes"] / (1024 * 1024), 2),
                    "short_file": it["short_file"],
                    "short_resolution": f"{it['short_width']}x{it['short_height']}",
                    "short_size_mb": round(it["short_size_bytes"] / (1024 * 1024), 2),
                    "thumbnail_file": it["thumbnail_file"],
                    "views": it["views"],
                    "downloads": it["downloads"],
                    "likes": it["likes"],
                    "user": it["user"],
                    "page_url": it["page_url"],
                }
            )
    tmp_csv.replace(manifest_csv)
    return manifest_json, manifest_csv


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Pixabay 쇼츠 수집 및 9:16 편집본 생성"
    )
    parser.add_argument(
        "--work-dir",
        default=os.environ.get("SHORTS_WORK_DIR", "./shorts_work"),
        help="manifest.json과 임시 raw 폴더를 둘 작업 디렉터리",
    )
    parser.add_argument(
        "--local-shorts-dir",
        default=os.environ.get("SHORTS_LOCAL_DIR", "./shorts_output"),
        help="9:16 편집본(.mp4)과 썸네일(.jpg)을 저장할 로컬 디렉터리",
    )
    parser.add_argument(
        "--drive-raw-id",
        default=os.environ.get("SHORTS_DRIVE_RAW_ID", ""),
        help="원본 업로드용 Google Drive 폴더 ID (비우면 Drive 업로드 생략)",
    )
    parser.add_argument(
        "--drive-manifest-json-id",
        default=os.environ.get("SHORTS_DRIVE_MANIFEST_JSON_ID", ""),
        help="Google Drive manifest.json 파일 ID (선택)",
    )
    parser.add_argument(
        "--drive-manifest-csv-id",
        default=os.environ.get("SHORTS_DRIVE_MANIFEST_CSV_ID", ""),
        help="Google Drive manifest.csv 파일 ID (선택)",
    )
    parser.add_argument("--per-category", type=int, default=500)
    parser.add_argument("--max-total", type=int, default=7500)
    parser.add_argument("--max-pages", type=int, default=5)
    parser.add_argument("--max-raw-mb", type=float, default=60.0)
    parser.add_argument("--min-free-gb", type=float, default=30.0)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument(
        "--ffmpeg-threads",
        type=int,
        default=4,
        help="ffmpeg 인코딩 스레드 수 제한 (0이면 제한 없음, 기본값 4)",
    )
    args = parser.parse_args()

    api_key = get_api_key()
    ffmpeg_bin = shutil.which("ffmpeg")
    ffprobe_bin = shutil.which("ffprobe")
    if not ffmpeg_bin or not ffprobe_bin:
        raise RuntimeError("PATH에서 ffmpeg 또는 ffprobe를 찾을 수 없습니다.")

    gdrive_bin = shutil.which("gdrive") if args.drive_raw_id else None
    if args.drive_raw_id and not gdrive_bin:
        raise RuntimeError(
            "--drive-raw-id가 지정되었으나 PATH에서 gdrive CLI를 찾을 수 없습니다."
        )

    work_dir = Path(args.work_dir)
    local_shorts_dir = Path(args.local_shorts_dir)
    tmp_raw_dir = work_dir / "tmp" / "raw"
    tmp_raw_dir.mkdir(parents=True, exist_ok=True)
    local_shorts_dir.mkdir(parents=True, exist_ok=True)

    for p in tmp_raw_dir.iterdir():
        p.unlink(missing_ok=True)
    for p in local_shorts_dir.glob("*.tmp.*"):
        p.unlink(missing_ok=True)

    manifest_path = work_dir / "manifest.json"
    items: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    cat_counts: dict[str, int] = {c["slug"]: 0 for c in CATEGORIES}
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
        items = existing.get("items", [])
        for it in items:
            seen_ids.add(int(it["pixabay_id"]))
            slug = it.get("category_slug", "")
            if slug in cat_counts:
                cat_counts[slug] += 1
        logger.info("기존 manifest 로드 완료: %d건 (%s)", len(items), manifest_path)

    queued_ids: set[int] = set(seen_ids)
    queued_cat_counts: dict[str, int] = dict(cat_counts)

    state_lock = threading.Lock()
    gdrive_lock = threading.Lock()
    stop_event = threading.Event()
    failed_count = 0
    added_count = 0
    uploaded_since_sync = 0
    started_at = time.time()

    def sync_manifests_to_drive(m_json: Path, m_csv: Path) -> None:
        if not gdrive_bin:
            return
        if args.drive_manifest_json_id:
            run_gdrive_with_retry(
                gdrive_bin,
                ["mutate", "update", args.drive_manifest_json_id, str(m_json)],
                gdrive_lock,
            )
        if args.drive_manifest_csv_id:
            run_gdrive_with_retry(
                gdrive_bin,
                ["mutate", "update", args.drive_manifest_csv_id, str(m_csv)],
                gdrive_lock,
            )

    def process_one(cand: dict[str, Any]) -> None:
        nonlocal failed_count, added_count, uploaded_since_sync
        if stop_event.is_set():
            return

        curr_free_gb = shutil.disk_usage(local_shorts_dir).free / (1024**3)
        if curr_free_gb < args.min_free_gb:
            logger.warning(
                "로컬 여유 공간 부족(%.1f GiB < %.1f GiB). 안전 종료합니다.",
                curr_free_gb,
                args.min_free_gb,
            )
            stop_event.set()
            return

        slug = cand["slug"]
        ko = cand["ko"]
        query = cand["query"]
        hit = cand["hit"]
        tier = cand["tier"]
        stream_info = cand["stream_info"]
        pid = int(hit["id"])

        stem = f"{slug}_{pid}"
        raw_path = tmp_raw_dir / f"{stem}.mp4"
        short_path = local_shorts_dir / f"{stem}.mp4"
        thumb_path = local_shorts_dir / f"{stem}.jpg"

        try:
            download_file(stream_info["url"], raw_path)
            proc = make_short_and_thumb(
                ffmpeg_bin,
                ffprobe_bin,
                raw_path,
                short_path,
                thumb_path,
                ffmpeg_threads=args.ffmpeg_threads,
            )
            raw_size = raw_path.stat().st_size
            short_size = short_path.stat().st_size

            if gdrive_bin and args.drive_raw_id:
                run_gdrive_with_retry(
                    gdrive_bin,
                    ["mutate", "upload", str(raw_path), "--parent", args.drive_raw_id],
                    gdrive_lock,
                )
        except (
            OSError,
            RuntimeError,
            subprocess.SubprocessError,
            urllib.error.URLError,
        ) as exc:
            msg = str(exc)
            short_path.unlink(missing_ok=True)
            thumb_path.unlink(missing_ok=True)
            if "GDRIVE_STORAGE_FULL" in msg or "GDRIVE_AUTH_ERROR" in msg:
                logger.error("Google Drive 오류로 중단: %s", msg)
                stop_event.set()
            else:
                with state_lock:
                    failed_count += 1
                    logger.warning("항목 스킵 (%s): %s", stem, msg[:180])
            return
        finally:
            raw_path.unlink(missing_ok=True)

        raw_meta = proc["raw_meta"]
        short_meta = proc["short_meta"]
        record = {
            "pixabay_id": pid,
            "category_slug": slug,
            "category_ko": ko,
            "query": query,
            "tags": hit.get("tags", ""),
            "type": hit.get("type", ""),
            "page_url": hit.get("pageURL", ""),
            "user": hit.get("user", ""),
            "user_id": hit.get("user_id", 0),
            "views": hit.get("views", 0),
            "downloads": hit.get("downloads", 0),
            "likes": hit.get("likes", 0),
            "stream_tier": tier,
            "duration_sec": short_meta["duration"],
            "has_audio": short_meta["has_audio"],
            "audio_codec": short_meta["audio_codec"],
            "cropped": proc["cropped"],
            "raw_file": f"raw/{stem}.mp4",
            "raw_width": raw_meta["width"],
            "raw_height": raw_meta["height"],
            "raw_size_bytes": raw_size,
            "short_file": f"shorts/{stem}.mp4",
            "short_width": short_meta["width"],
            "short_height": short_meta["height"],
            "short_size_bytes": short_size,
            "thumbnail_file": f"shorts/{stem}.jpg",
            "fetched_at": datetime.now(UTC).isoformat(),
        }

        should_sync = False
        with state_lock:
            items.append(record)
            added_count += 1
            m_json, m_csv = save_local_manifests(work_dir, items)
            uploaded_since_sync += 1
            total_now = len(items)
            if uploaded_since_sync >= 15:
                uploaded_since_sync = 0
                should_sync = True
            if added_count <= 10 or added_count % 10 == 0:
                elapsed_min = max((time.time() - started_at) / 60.0, 0.01)
                rate = added_count / elapsed_min
                free_now = shutil.disk_usage(local_shorts_dir).free / (1024**3)
                logger.info(
                    "[total=%04d +%04d] %s %dx%d->%dx%d (%.1fs, audio=%s, %.1fMB, free=%.1fGiB, %.1f/min)",
                    total_now,
                    added_count,
                    stem,
                    raw_meta["width"],
                    raw_meta["height"],
                    short_meta["width"],
                    short_meta["height"],
                    short_meta["duration"],
                    short_meta["has_audio"],
                    short_size / (1024 * 1024),
                    free_now,
                    rate,
                )

        if should_sync:
            try:
                sync_manifests_to_drive(m_json, m_csv)
            except (
                OSError,
                RuntimeError,
                subprocess.SubprocessError,
                urllib.error.URLError,
            ) as exc:
                logger.warning(
                    "manifest Drive 동기화 실패(다음 배치에서 재시도): %s", exc
                )

    max_queries = max(len(c["queries"]) for c in CATEGORIES)
    for q_idx in range(max_queries):
        if stop_event.is_set() or len(items) >= args.max_total:
            break
        round_candidates: list[dict[str, Any]] = []
        logger.info("[round %d/%d] 신규 후보 인덱싱 시작", q_idx + 1, max_queries)
        for cat in CATEGORIES:
            if len(items) + len(round_candidates) >= args.max_total:
                break
            slug = cat["slug"]
            ko = cat["ko"]
            if queued_cat_counts[slug] >= args.per_category or q_idx >= len(
                cat["queries"]
            ):
                continue
            query = cat["queries"][q_idx]
            for page in range(1, args.max_pages + 1):
                if (
                    queued_cat_counts[slug] >= args.per_category
                    or len(items) + len(round_candidates) >= args.max_total
                ):
                    break
                data = api_search(api_key, query=query, page=page, per_page=100)
                hits = data.get("hits", [])
                if not hits:
                    break

                def sort_key(h: dict[str, Any]) -> tuple[int, int]:
                    picked = pick_best_stream(h.get("videos", {}), args.max_raw_mb)
                    if not picked:
                        return (2, 0)
                    _, info = picked
                    is_portrait = (
                        0 if (info.get("height", 0) > info.get("width", 0)) else 1
                    )
                    return (is_portrait, -int(h.get("downloads", 0)))

                hits.sort(key=sort_key)
                for hit in hits:
                    if (
                        queued_cat_counts[slug] >= args.per_category
                        or len(items) + len(round_candidates) >= args.max_total
                    ):
                        break
                    pid = int(hit["id"])
                    if pid in queued_ids:
                        continue
                    picked = pick_best_stream(hit.get("videos", {}), args.max_raw_mb)
                    if not picked:
                        continue
                    tier, stream_info = picked
                    queued_ids.add(pid)
                    queued_cat_counts[slug] += 1
                    round_candidates.append(
                        {
                            "slug": slug,
                            "ko": ko,
                            "query": query,
                            "hit": hit,
                            "tier": tier,
                            "stream_info": stream_info,
                        }
                    )
                if len(hits) < 100:
                    break

        if not round_candidates:
            continue

        logger.info(
            "[round %d] 신규 %d건 처리 시작 (workers=%d, ffmpeg_threads=%d)",
            q_idx + 1,
            len(round_candidates),
            args.workers,
            args.ffmpeg_threads,
        )
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(process_one, c) for c in round_candidates]
            for fut in concurrent.futures.as_completed(futures):
                fut.result()

        m_json, m_csv = save_local_manifests(work_dir, items)
        try:
            sync_manifests_to_drive(m_json, m_csv)
        except (
            OSError,
            RuntimeError,
            subprocess.SubprocessError,
            urllib.error.URLError,
        ) as exc:
            logger.warning("라운드 manifest Drive 동기화 실패: %s", exc)

    m_json, m_csv = save_local_manifests(work_dir, items)
    try:
        sync_manifests_to_drive(m_json, m_csv)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        logger.warning("최종 manifest Drive 동기화 실패: %s", exc)

    logger.info(
        "완료: 총 %d건 (+%d 신규, 실패 %d건)", len(items), added_count, failed_count
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
