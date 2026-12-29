"""KNU 사전 약한 라벨 처리기. 사전 파일은 별도 경로에서 읽습니다."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

END = "\0"


@dataclass
class LexiconTrie:
    root: dict[str, object] = field(default_factory=dict)

    @classmethod
    def from_lines(cls, lines: Iterable[str]) -> LexiconTrie:
        trie = cls()
        for line_number, raw in enumerate(lines, start=1):
            phrase, separator, raw_score = raw.rstrip("\r\n").rpartition("\t")
            phrase = unicodedata.normalize("NFKC", phrase.strip()).casefold()
            if not separator or not phrase:
                continue
            try:
                score = int(raw_score)
            except ValueError as exc:
                raise ValueError(f"사전 점수가 정수가 아닙니다: {line_number}") from exc
            if score not in {-2, -1, 0, 1, 2}:
                raise ValueError(f"지원하지 않는 사전 점수입니다: {line_number}")
            node = trie.root
            for character in phrase:
                node = node.setdefault(character, {})
            node[END] = score
        if not trie.root:
            raise ValueError("KNU 사전 파일에 사용할 항목이 없습니다.")
        return trie

    @classmethod
    def load(cls, path: str) -> LexiconTrie:
        with Path(path).open(encoding="utf-8-sig") as source:
            return cls.from_lines(source)

    def score(
        self,
        text: str | None,
        positive_threshold: int = 0,
        negative_threshold: int = 0,
    ) -> tuple[int, int, str | None]:
        if not text:
            return 0, 0, None
        normalized = unicodedata.normalize("NFKC", text).casefold()
        total = 0
        matches = 0
        index = 0
        while index < len(normalized):
            node = self.root
            cursor = index
            best_end: int | None = None
            best_score = 0
            while cursor < len(normalized):
                child = node.get(normalized[cursor])
                if not isinstance(child, dict):
                    break
                node = child
                cursor += 1
                score = node.get(END)
                if isinstance(score, int):
                    best_end = cursor
                    best_score = score
            if best_end is None:
                index += 1
                continue
            total += best_score
            matches += 1
            index = best_end
        if matches == 0:
            return 0, 0, None
        label = (
            "positive"
            if total > positive_threshold
            else "negative"
            if total < negative_threshold
            else "neutral"
        )
        return total, matches, label
