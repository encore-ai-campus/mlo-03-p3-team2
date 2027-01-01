import logging

LOGGER = logging.getLogger(__name__)

CATEGORY_CODES = {
    "kurly": {
        "907": "produce",
        "908": "produce",
        "910": "meat",
        "909": "seafood",
        "912": "ready-meal",
        "911": "side-dish",
        "913": "noodle-sauce",
        "249": "snack-bakery",
        "915": "snack-bakery",
        "018": "dairy",
        "383": "drink",
        "914": "drink",
        "032": "health",
    },
    "cjthemarket": {
        "0049": "produce",
        "0042": "meat",
        "0048": None,
        "0036": "ready-meal",
        "0038": "ready-meal",
        "0041": "ready-meal",
        "0040": "side-dish",
        "0057": "side-dish",
        "0043": "noodle-sauce",
        "0044": "noodle-sauce",
        "0045": "snack-bakery",
        "0047": None,
        "0006": "health",
    },
    "oasis": {
        "2": "produce",
        "3": "meat",
        "4": "seafood",
        "53": "ready-meal",
        "44": "side-dish",
        "6": "noodle-sauce",
        "118": "snack-bakery",
        "1184": "dairy",
        "7": None,
    },
}
MIXED_CATEGORIES = {
    ("cjthemarket", "0047"): {
        "dairy": ("우유", "치즈", "요거트", "요구르트", "버터", "크림"),
        "drink": (
            "커피",
            "주스",
            "음료",
            "탄산",
            "라떼",
            "두유",
            "생수",
            "삼다수",
            "펩시",
            "카누",
            "보리차",
        ),
    },
    ("cjthemarket", "0048"): {
        "meat": (
            "소고기",
            "쇠고기",
            "돼지",
            "닭",
            "오리",
            "삼겹",
            "한우",
            "계란",
            "달걀",
            "유정란",
            "메추리알",
            "한돈",
            "목살",
            "항정살",
        ),
        "seafood": (
            "고등어",
            "연어",
            "새우",
            "오징어",
            "갈치",
            "참치",
            "수산",
            "생선",
            "명태",
            "명란",
            "주꾸미",
            "쭈꾸미",
            "낙지",
            "미역",
        ),
    },
    ("oasis", "7"): {
        "health": (
            "비타민",
            "유산균",
            "홍삼",
            "오메가",
            "콜라겐",
            "프로바이오틱스",
            "건강기능",
            "밀크씨슬",
            "루테인",
            "마그네슘",
        ),
        "drink": (
            "커피",
            "주스",
            "음료",
            "탄산",
            "두유",
            "생수",
            "차",
            "과즙",
            "라떼",
            "아메리카노",
            "레몬에이드",
        ),
    },
}


def category_options(source: str, source_code: str) -> set[str]:
    fixed = CATEGORY_CODES[source][source_code]
    return {fixed} if fixed else set(MIXED_CATEGORIES[source, source_code])


def classify(source: str, source_code: str, name: str) -> str | None:
    fixed = CATEGORY_CODES[source].get(source_code)
    if fixed:
        return fixed
    matches = [
        category
        for category, words in MIXED_CATEGORIES.get((source, source_code), {}).items()
        if any(word in name for word in words)
    ]
    return matches[0] if len(matches) == 1 else None
