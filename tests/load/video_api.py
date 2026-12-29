from random import choice
from urllib.parse import quote

from locust import HttpUser, between, task

VIDEO_PATH = "/api/video"


def valid_asset(asset: object, kind: str) -> bool:
    return (
        isinstance(asset, dict)
        and type(asset.get("id")) is int
        and asset.get("asset_type") == kind
        and asset.get("broadcast_type") == kind
        and asset.get("status") == "published"
        and type(asset.get("view_count")) is int
        and all(
            isinstance(asset.get(key), str) and asset[key].strip()
            for key in ("route_key", "title", "video_url", "created_at")
        )
    )


class VideoUser(HttpUser):
    wait_time = between(1, 3)

    @task
    def browse(self) -> None:
        kind = choice(("clip", "replay"))
        path = f"{VIDEO_PATH}/{kind}s"
        with self.client.get(
            path,
            params={"limit": 20},
            name=path,
            timeout=10,
            allow_redirects=False,
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"목록 응답 상태 코드: {response.status_code}")
                return
            try:
                page = response.json()
            except ValueError:
                response.failure("목록 JSON 오류")
                return
            if (
                not isinstance(page, dict)
                or not isinstance(page.get("items"), list)
                or "next_after_id" not in page
                or (
                    page["next_after_id"] is not None
                    and type(page["next_after_id"]) is not int
                )
                or not all(valid_asset(item, kind) for item in page["items"])
            ):
                response.failure("영상 목록 형식 오류")
                return
            if not page["items"]:
                return
            asset = choice(page["items"])

        key = quote(asset["route_key"], safe="")
        self.detail(f"{path}/{key}", path + "/{route_key}", asset)
        self.detail(
            f"{VIDEO_PATH}/assets/{asset['id']}",
            VIDEO_PATH + "/assets/{asset_id}",
            asset,
        )

    def detail(self, path: str, name: str, asset: dict) -> None:
        with self.client.get(
            path,
            name=name,
            timeout=10,
            allow_redirects=False,
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"상세 응답 상태 코드: {response.status_code}")
                return
            try:
                data = response.json()
            except ValueError:
                response.failure("상세 JSON 오류")
                return
            if (
                not valid_asset(data, asset["asset_type"])
                or data["id"] != asset["id"]
                or data["route_key"] != asset["route_key"]
            ):
                response.failure("영상 상세 정보 불일치")
