"""회차별 요약을 한 CSV로 모으고 P2P와 MediaMTX 비교 그래프를 그린다.

python tests/load/live_stream/charts.py results/<s1> results/<s2> results/<s1-mtx> results/<s2-mtx>
"""

import argparse
import csv
import statistics
from pathlib import Path

from playwright.sync_api import sync_playwright

DOCS = Path(__file__).parents[3] / "docs" / "load-tests"
ROUNDS_CSV = DOCS / "enshora-live-stream-rounds.csv"
IMAGES = DOCS / "images" / "live-stream"
SERIES = {"p2p": ("P2P", "#257de0"), "mediamtx": ("MediaMTX", "#f47230")}
# 파일 이름, 시나리오, 지표, 제목, 부제, y축 최댓값, y축 간격
CHARTS = (
    ("s1-upload", "s1", "sender_nic_tx_mbps", "송출 PC 업로드 (Mbps)",
     "업로드 제한 없음 · 낮을수록 좋음", 25, 5),
    ("s1-cpu", "s1", "sender_cpu_pct", "송출 PC 전체 CPU (%)",
     "업로드 제한 없음 · 낮을수록 좋음", 100, 20),
    ("s1-fps", "s1", "view_fps_median", "시청 FPS",
     "업로드 제한 없음 · 높을수록 좋음", 35, 5),
    ("s2-bitrate", "s2", "view_mbps_median", "시청자 1명이 받는 영상 (Mbps)",
     "송출 Chrome 업로드 5Mbps 제한 · 높을수록 좋음", 3, 0.5),
)  # fmt: skip
WIDTH, HEIGHT = 720, 400
LEFT, RIGHT, TOP, BOTTOM = 56, 110, 92, 52
Points = list[tuple[int, float]]


def load_rounds(folders: list[Path]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for folder in folders:
        with (folder / "summary.csv").open(encoding="utf-8-sig", newline="") as source:
            for row in csv.DictReader(source):
                row["scenario"] = row["scenario"].removesuffix("-mtx")
                rows.append(row)
    return rows


def medians(rows: list[dict[str, str]], mode: str, scenario: str, key: str) -> Points:
    values: dict[int, list[float]] = {}
    for row in rows:
        if row["mode"] == mode and row["scenario"] == scenario and row.get(key):
            values.setdefault(int(row["viewers"]), []).append(float(row[key]))
    return [
        (viewers, statistics.median(group)) for viewers, group in sorted(values.items())
    ]


def draw(
    series: dict[str, Points], title: str, note: str, top: float, step: float
) -> str:
    last = max(viewers for points in series.values() for viewers, _ in points)
    plot_width, plot_height = WIDTH - LEFT - RIGHT, HEIGHT - TOP - BOTTOM

    def x(viewers: float) -> float:
        return LEFT + plot_width * viewers / last

    def y(value: float) -> float:
        return TOP + plot_height * (1 - value / top)

    parts = [
        f'<text x="{LEFT - 32}" y="30" class="title">{title}</text>',
        f'<text x="{LEFT - 32}" y="52" class="note">{note}</text>',
    ]
    for index in range(round(top / step) + 1):
        value = index * step
        parts.append(
            f'<line x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{y(value)}" y2="{y(value)}" '
            f'stroke="{"#bbbbbb" if index == 0 else "#ececec"}"/>'
            f'<text x="{LEFT - 8}" y="{y(value) + 4}" text-anchor="end" class="tick">{value:g}</text>'
        )
    for viewers in sorted(
        {viewers for points in series.values() for viewers, _ in points}
    ):
        parts.append(
            f'<text x="{x(viewers)}" y="{HEIGHT - BOTTOM + 20}" text-anchor="middle" '
            f'class="tick">{viewers}</text>'
        )
    parts.append(
        f'<text x="{(LEFT + WIDTH - RIGHT) / 2}" y="{HEIGHT - 10}" text-anchor="middle" '
        'class="tick">시청자 수 (명)</text>'
    )
    for index, (mode, points) in enumerate(series.items()):
        name, color = SERIES[mode]
        legend_x = WIDTH - RIGHT - 170 + index * 70
        path = " ".join(f"{x(viewers):.1f},{y(value):.1f}" for viewers, value in points)
        parts.append(
            f'<circle cx="{legend_x}" cy="76" r="5" fill="{color}"/>'
            f'<text x="{legend_x + 10}" y="80" class="tick">{name}</text>'
            f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="2" '
            'stroke-linejoin="round" stroke-linecap="round"/>'
        )
        parts += [
            f'<circle cx="{x(viewers):.1f}" cy="{y(value):.1f}" r="5" fill="{color}" '
            'stroke="#ffffff" stroke-width="2"/>'
            for viewers, value in points
        ]
        viewers, value = points[-1]
        parts.append(
            f'<text x="{x(viewers) + 10:.1f}" y="{y(value) + 4:.1f}" class="label">'
            f"{name} {value:.3g}</text>"
        )
    return (
        "<style>body{margin:0;background:#fff}text{font-family:'Malgun Gothic',sans-serif;"
        "fill:#191919}.title{font-size:18px;font-weight:700}.note,.tick{font-size:12px;"
        "fill:#666}.label{font-size:12px;font-weight:700}</style>"
        f'<svg width="{WIDTH}" height="{HEIGHT}">{"".join(parts)}</svg>'
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", type=Path, nargs="+")
    rows = load_rounds(parser.parse_args().folders)
    fields = list(max(rows, key=len))
    with ROUNDS_CSV.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    IMAGES.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(
            viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=2
        )
        for file_name, scenario, key, title, note, top, step in CHARTS:
            series = {mode: medians(rows, mode, scenario, key) for mode in SERIES}
            page.set_content(draw(series, title, note, top, step))
            page.screenshot(path=IMAGES / f"{file_name}.png")
        browser.close()


if __name__ == "__main__":
    main()
