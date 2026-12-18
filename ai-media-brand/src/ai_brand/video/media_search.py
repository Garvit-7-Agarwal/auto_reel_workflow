"""Topic-specific internet visual discovery (open page hero media + Wikimedia Commons free images)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import httpx

USER_AGENT = "AI-Media-Brand-Bot/1.0 (+https://github.com/ai-media-brand; educational media)"


def extract_open_page_images(
    url: str,
    out_dir: Path,
    timeout_seconds: float = 10.0,
    max_images: int = 2,
    client: httpx.Client | None = None,
) -> list[Path]:
    """Fetch og:image / twitter:image / large hero images from open non-gated URLs."""
    if not url.startswith(("http://", "https://")):
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    own_client = client is None
    http = client or httpx.Client(timeout=timeout_seconds, follow_redirects=True, headers={"User-Agent": USER_AGENT})
    downloaded: list[Path] = []
    try:
        resp = http.get(url)
        if resp.status_code != 200 or "html" not in resp.headers.get("content-type", "").lower():
            return []
        html = resp.text[:250_000]
        candidates: list[str] = []
        for pattern in (
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)["\']',
        ):
            candidates.extend(re.findall(pattern, html, flags=re.IGNORECASE))

        seen: set[str] = set()
        for idx, raw_src in enumerate(candidates):
            src = raw_src.strip()
            if not src.startswith(("http://", "https://")) or src in seen:
                continue
            seen.add(src)
            img_resp = http.get(src)
            ctype = img_resp.headers.get("content-type", "").lower()
            if img_resp.status_code != 200 or not ctype.startswith("image/") or "svg" in ctype:
                continue
            if len(img_resp.content) < 12_000:
                continue
            ext = ".png" if "png" in ctype else ".jpg"
            dest = out_dir / f"web_hero_{idx}{ext}"
            dest.write_bytes(img_resp.content)
            downloaded.append(dest)
            if len(downloaded) >= max_images:
                break
    except Exception:
        return downloaded
    finally:
        if own_client:
            http.close()
    return downloaded


def search_wikimedia_images(
    query: str,
    out_dir: Path,
    limit: int = 2,
    timeout_seconds: float = 10.0,
    client: httpx.Client | None = None,
) -> list[Path]:
    """Query Wikimedia Commons API for freely licensed editorial/technology visuals."""
    clean_query = " ".join(re.findall(r"[A-Za-z0-9]+", query)[:5])
    if not clean_query:
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    own_client = client is None
    http = client or httpx.Client(timeout=timeout_seconds, follow_redirects=True, headers={"User-Agent": USER_AGENT})
    downloaded: list[Path] = []
    try:
        params: dict[str, Any] = {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"{clean_query} filetype:bitmap",
            "gsrnamespace": 6,
            "gsrlimit": max(limit * 3, 5),
            "prop": "imageinfo",
            "iiprop": "url|size|mime",
            "iiurlwidth": 1080,
            "format": "json",
        }
        resp = http.get("https://commons.wikimedia.org/w/api.php", params=params)
        if resp.status_code != 200:
            return []
        pages = (resp.json().get("query") or {}).get("pages") or {}
        for idx, page in enumerate(pages.values()):
            infos = page.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            mime = str(info.get("mime", "")).lower()
            w = int(info.get("width", 0) or 0)
            img_url = str(info.get("thumburl") or info.get("url") or "")
            if not img_url or mime not in ("image/jpeg", "image/png") or w < 600:
                continue
            img_resp = http.get(img_url)
            if img_resp.status_code != 200 or len(img_resp.content) < 15_000:
                continue
            ext = ".png" if mime == "image/png" else ".jpg"
            dest = out_dir / f"web_commons_{idx}{ext}"
            dest.write_bytes(img_resp.content)
            downloaded.append(dest)
            if len(downloaded) >= limit:
                break
    except Exception:
        return downloaded
    finally:
        if own_client:
            http.close()
    return downloaded


def collect_internet_topic_visuals(
    topic_title: str,
    canonical_url: str,
    out_dir: Path,
    timeout_seconds: float = 10.0,
    max_assets: int = 2,
) -> list[Path]:
    """Gather up to `max_assets` clean topic images from open page meta tags + Wikimedia Commons."""
    assets = extract_open_page_images(
        canonical_url,
        out_dir=out_dir,
        timeout_seconds=timeout_seconds,
        max_images=max_assets,
    )
    if len(assets) < max_assets:
        needed = max_assets - len(assets)
        assets.extend(
            search_wikimedia_images(
                topic_title,
                out_dir=out_dir,
                limit=needed,
                timeout_seconds=timeout_seconds,
            )
        )
    return assets[:max_assets]
