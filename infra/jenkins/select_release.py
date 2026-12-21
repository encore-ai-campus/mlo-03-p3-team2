"""Git에 기록한 main 머지 이벤트에서 영역별 최신 배포를 선택한다."""

import argparse
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

SHA = re.compile(r"[a-f0-9]{40}")
TAG = re.compile(r"refs/tags/jenkins/merge/([1-9][0-9]*)/(backend-frontend|backend|frontend|none)")


@dataclass(frozen=True)
class Release:
    number: int
    sha: str
    labels: frozenset[str]


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], encoding="utf-8").strip()


def releases(refs: str) -> dict[str, Release]:
    legacy = json.loads(Path(__file__).with_name("legacy_merges.json").read_text(encoding="utf-8"))
    records = {
        sha: Release(number, sha, frozenset(labels))
        for sha, (number, labels) in legacy.items()
    }
    numbers = {item.number: item.sha for item in records.values()}
    for line in refs.splitlines():
        sha, ref = line.split()
        match = TAG.fullmatch(ref)
        if not match or not SHA.fullmatch(sha):
            raise ValueError(f"배포 태그 형식 오류: {ref}")
        number, scope = match.groups()
        labels = frozenset() if scope == "none" else frozenset(scope.split("-"))
        item = Release(int(number), sha, labels)
        if records.setdefault(sha, item) != item or numbers.setdefault(item.number, sha) != sha:
            raise ValueError(f"PR #{number}의 머지 정보가 충돌합니다")
    return records


def select_release(rows: list[str], domain: str, records: dict[str, Release]) -> Release | None:
    selected = None
    for row in rows:
        sha, parents, subject = row.split("\t", 2)
        item = records.get(sha)
        if not item:
            if len(parents.split()) > 1 or re.search(r"\(#\d+\)$", subject):
                raise LookupError(f"{sha}의 머지 태그가 없습니다. Record deployment labels 실행 확인")
            continue
        if selected is None and domain in item.labels:
            selected = item
    return selected


def resolve(domain: str, previous: str, check_pr: int | None) -> list[str]:
    if git("rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("main 전체 Git 이력이 필요합니다")
    head = git("rev-parse", "refs/remotes/origin/main")
    history = git("rev-list", "--first-parent", head).splitlines()
    if check_pr is None:
        if not previous or previous == head:
            return [head, "-", "-"]
        if previous not in history:
            raise ValueError("마지막 처리 커밋이 현재 main의 첫 번째 부모 이력에 없습니다")
        rows = git("log", "--first-parent", "--format=%H%x09%P%x09%s", f"{previous}..{head}").splitlines()

    # push 웹훅이 Actions보다 먼저 도착할 수 있다. 누락 시 조회 기준을 전진시키지 않는다.
    for attempt in range(25):
        records = releases(git("ls-remote", "--refs", "origin", "refs/tags/jenkins/merge/*"))
        if check_pr is not None:
            item = next((r for r in records.values() if r.number == check_pr), None)
            if not item or item.sha not in history:
                raise ValueError("main 머지 기록이 있는 PR 번호가 필요합니다")
            return ["배포 대상" if domain in item.labels else "배포 제외", json.dumps(sorted(item.labels))]
        try:
            item = select_release(rows, domain, records)
        except LookupError:
            if attempt == 24:
                raise
            time.sleep(5)
            continue
        return [head, item.sha, str(item.number)] if item else [head, "-", "-"]
    raise RuntimeError("머지 정보 확인 시간 초과")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("domain", choices=("backend", "frontend"))
    parser.add_argument("--previous", default="")
    parser.add_argument("--check-pr", type=int)
    args = parser.parse_args()
    try:
        print(*resolve(args.domain, args.previous, args.check_pr), sep="\n")
    except (OSError, LookupError, ValueError, subprocess.CalledProcessError) as error:
        print(f"머지 기록 확인 실패: {error}", file=sys.stderr)
        sys.exit(1)
