import re
from pathlib import Path

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
IMAGE_ROUTE = "/images/{broadcast_id}"


def find_broadcast_image(directory: Path, broadcast_id: int) -> Path:
    directory = directory.resolve()
    matches = []
    for path in directory.iterdir():
        prefix = re.match(r"[0-9]+", path.name)
        if prefix is None or int(prefix[0]) != broadcast_id:
            continue
        if (
            path.suffix.lower() in IMAGE_SUFFIXES
            and not path.is_symlink()
            and path.is_file()
        ):
            matches.append(path)
    if len(matches) != 1:
        raise ValueError(f"방송 ID {broadcast_id}의 이미지가 {len(matches)}개입니다.")
    return matches[0]
