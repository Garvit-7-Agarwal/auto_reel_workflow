"""Official Meta Instagram Graph API client for Reels publishing and status checks."""

from __future__ import annotations

import time
from typing import Any

import httpx


class MetaAPIError(RuntimeError):
    """Safe Meta Graph API error that never exposes access tokens."""


class MetaGraphClient:
    """Thin, reliable client for the official Meta Instagram Graph API."""

    def __init__(
        self,
        access_token: str,
        ig_user_id: str,
        api_version: str = "v22.0",
        timeout_seconds: float = 20.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.access_token = access_token.strip()
        self.ig_user_id = ig_user_id.strip()
        self.base_url = f"https://graph.facebook.com/{api_version}"
        self.timeout_seconds = timeout_seconds
        self._external_client = client

    def _request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        max_retries: int = 3,
    ) -> dict[str, Any]:
        if not self.access_token or not self.ig_user_id:
            raise MetaAPIError("META_ACCESS_TOKEN and META_IG_USER_ID are required.")

        merged_params = dict(params or {})
        merged_params["access_token"] = self.access_token
        url = f"{self.base_url}/{path.lstrip('/')}"

        last_err: Exception | None = None
        for attempt in range(max_retries):
            try:
                if self._external_client is not None:
                    resp = self._external_client.request(
                        method, url, params=merged_params, data=data
                    )
                else:
                    with httpx.Client(timeout=self.timeout_seconds) as client:
                        resp = client.request(method, url, params=merged_params, data=data)

                if resp.status_code >= 500 or resp.status_code == 429:
                    time.sleep(min(2 ** attempt, 8))
                    continue

                payload = resp.json()
                if resp.status_code >= 400 or "error" in payload:
                    err_info = payload.get("error", {})
                    msg = err_info.get("message") or f"HTTP {resp.status_code}"
                    code = err_info.get("code")
                    raise MetaAPIError(f"Meta Graph API error (code={code}): {msg}")
                return payload
            except MetaAPIError:
                raise
            except Exception as exc:
                last_err = exc
                time.sleep(min(2 ** attempt, 6))

        raise MetaAPIError(f"Meta Graph API request failed after retries: {last_err}")

    def verify_account(self) -> dict[str, Any]:
        """Confirm IG Business account ID and token validity."""
        return self._request(
            "GET",
            f"/{self.ig_user_id}",
            params={"fields": "id,username,name,followers_count,media_count"},
        )

    def check_publishing_limit(self) -> dict[str, Any]:
        """Query rolling 24h API publishing quota usage."""
        return self._request(
            "GET",
            f"/{self.ig_user_id}/content_publishing_limit",
            params={"fields": "quota_usage,config"},
        )

    def create_reels_container(
        self,
        video_url: str,
        caption: str,
        share_to_feed: bool = True,
    ) -> str:
        """Step 1 of official Reels workflow: create media container."""
        payload = self._request(
            "POST",
            f"/{self.ig_user_id}/media",
            data={
                "media_type": "REELS",
                "video_url": video_url,
                "caption": caption,
                "share_to_feed": "true" if share_to_feed else "false",
            },
        )
        cid = payload.get("id")
        if not cid:
            raise MetaAPIError(f"Missing container id in response: {payload}")
        return str(cid)

    def wait_for_container_ready(
        self,
        container_id: str,
        max_polls: int = 24,
        poll_interval_sec: float = 5.0,
    ) -> str:
        """Step 2: poll container processing status until FINISHED."""
        for _ in range(max_polls):
            status_resp = self._request(
                "GET",
                f"/{container_id}",
                params={"fields": "status_code,status"},
            )
            code = str(status_resp.get("status_code", "")).upper()
            if code == "FINISHED":
                return code
            if code in ("ERROR", "EXPIRED"):
                raise MetaAPIError(
                    f"Container {container_id} failed with status {code}: {status_resp}"
                )
            time.sleep(poll_interval_sec)
        raise MetaAPIError(f"Container {container_id} timed out before FINISHED.")

    def publish_container(self, container_id: str) -> str:
        """Step 3: publish processed Reel container to Instagram."""
        payload = self._request(
            "POST",
            f"/{self.ig_user_id}/media_publish",
            data={"creation_id": container_id},
        )
        mid = payload.get("id")
        if not mid:
            raise MetaAPIError(f"Missing published media id in response: {payload}")
        return str(mid)

    def get_media_details(self, media_id: str) -> dict[str, Any]:
        """Retrieve published Reel permalink and timestamp."""
        return self._request(
            "GET",
            f"/{media_id}",
            params={"fields": "id,permalink,timestamp,media_type"},
        )
