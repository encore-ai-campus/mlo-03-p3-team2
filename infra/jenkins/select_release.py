"""Jenkins 잡의 main 머지 범위에서 배포할 커밋을 찾는다."""

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from urllib.request import Request, urlopen

API = "https://api.github.com/repos/encore-ai-campus/mlo-03-p3-team2"
SHA = re.compile(r"[a-f0-9]{40}")


def read(path: str) -> tuple[object, str]:
    request = Request(
        f"{API}/{path}",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "enshora-jenkins-deploy",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urlopen(request, timeout=15) as response:
        return json.load(response), response.headers.get("Link", "")


def pages(path: str) -> Iterator[dict]:
    for page in range(1, 101):
        items, link = read(f"{path}?per_page=100&page={page}")
        if not isinstance(items, list):
            raise TypeError("GitHub 목록 응답 형식 오류")
        yield from items
        if 'rel="next"' not in link:
            return
    raise ValueError("GitHub 목록 페이지 제한 초과")


@dataclass(frozen=True)
class Release:
    number: int
    sha: str
    labels: frozenset[str]


def is_main_merge(pr: dict, sha: str) -> bool:
    return (
        pr.get("base", {}).get("ref") == "main"
        and bool(pr.get("merged_at"))
        and pr.get("merge_commit_sha") == sha
    )


def labels_at_merge(number: int, sha: str) -> frozenset[str]:
    labels: set[str] = set()
    for event in pages(f"issues/{number}/timeline"):
        kind = event.get("event")
        if kind == "merged" and event.get("commit_id") == sha:
            return frozenset(labels)
        label = (event.get("label") or {}).get("name")
        if label and kind == "labeled":
            labels.add(label)
        if label and kind == "unlabeled":
            labels.discard(label)
    raise ValueError(f"PR #{number}의 머지 이벤트를 확인하지 못했습니다")


def select_release(
    commits: list[tuple[str, int]],
    domain: str,
    related_prs: Callable[[str], Iterator[dict]],
    merge_labels: Callable[[int, str], frozenset[str]],
) -> Release | None:
    # 최신 일치 커밋에는 그보다 먼저 처리한 영역의 머지도 포함된다.
    for sha, parent_count in commits:
        matches = [pr for pr in related_prs(sha) if is_main_merge(pr, sha)]
        if not matches and parent_count < 2:
            continue
        if len(matches) != 1:
            raise ValueError(f"커밋 {sha}의 main 머지 PR을 하나로 확인하지 못했습니다")
        number = matches[0]["number"]
        labels = merge_labels(number, sha)
        if domain in labels:
            return Release(number, sha, labels)
    return None


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True).strip()


def assert_first_parent(head: str, previous: str) -> None:
    if (
        not SHA.fullmatch(previous)
        or previous not in git("rev-list", "--first-parent", head).splitlines()
    ):
        raise ValueError("마지막 처리 커밋이 현재 main의 첫 번째 부모 이력에 없습니다")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("domain", choices=("backend", "frontend"))
    parser.add_argument("--previous", default="")
    parser.add_argument("--check-pr", type=int)
    args = parser.parse_args()

    if git("rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("main 전체 Git 이력이 필요합니다")
    head = git("rev-parse", "refs/remotes/origin/main")
    if args.check_pr is not None:
        pr, _ = read(f"pulls/{args.check_pr}")
        if not isinstance(pr, dict):
            raise TypeError("PR 응답 형식 오류")
        sha = pr.get("merge_commit_sha") or ""
        if not SHA.fullmatch(sha) or not is_main_merge(pr, sha):
            raise ValueError("main에 머지된 PR 번호가 필요합니다")
        assert_first_parent(head, sha)
        labels = labels_at_merge(args.check_pr, sha)
        print(
            json.dumps(
                {"would_deploy": args.domain in labels, "labels": sorted(labels)}
            )
        )
        return

    release = None
    if args.previous:
        assert_first_parent(head, args.previous)
        rows = git(
            "rev-list", "--first-parent", "--parents", f"{args.previous}..{head}"
        )
        commits = [
            (parts[0], len(parts) - 1) for parts in map(str.split, rows.splitlines())
        ]
        release = select_release(
            commits,
            args.domain,
            lambda sha: pages(f"commits/{sha}/pulls"),
            labels_at_merge,
        )
    print(
        json.dumps(
            {
                "head": head,
                "sha": release.sha if release else "",
                "number": release.number if release else None,
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except (OSError, TypeError, ValueError, subprocess.CalledProcessError) as error:
        print(f"GitHub PR 확인 실패: {error}", file=sys.stderr)
        sys.exit(1)
