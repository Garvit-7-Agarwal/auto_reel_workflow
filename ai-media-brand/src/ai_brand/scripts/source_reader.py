"""Fetch and clean source article/repository text for grounded script generation."""

from __future__ import annotations

import html
import re

import httpx

USER_AGENT = "AIMediaBrandResearch/0.1 (grounded-script-reader)"


def extract_clean_text(raw_html: str, max_chars: int = 8000) -> str:
    """Strip HTML tags, scripts, styles, and excessive whitespace cleanly."""
    cleaned = re.sub(r"(?is)<(script|style|noscript|svg).*?>.*?</\1>", " ", raw_html)
    cleaned = re.sub(r"(?is)<[^>]+>", " ", cleaned)
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_chars]


def fetch_source_context(
    url: str,
    fallback_summary: str = "",
    timeout_seconds: float = 12.0,
) -> str:
    """Fetch source URL text when accessible; fall back gracefully to verified feed summary."""
    try:
        with httpx.Client(
            timeout=timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            # For Hugging Face Spaces, fetch the public Space API + README.md cleanly
            if "huggingface.co/spaces/" in url:
                space_id = url.rstrip("/").split("huggingface.co/spaces/")[-1]
                parts = space_id.split("/")
                if len(parts) >= 2:
                    sid = f"{parts[0]}/{parts[1]}"
                    api_resp = client.get(f"https://huggingface.co/api/spaces/{sid}")
                    if api_resp.status_code == 200:
                        info = api_resp.json()
                        readme_resp = client.get(
                            f"https://huggingface.co/spaces/{sid}/raw/main/README.md"
                        )
                        readme = (
                            readme_resp.text[:5500]
                            if readme_resp.status_code == 200
                            else ""
                        )
                        card = info.get("cardData") or {}
                        combined = (
                            f"Hugging Face Space: {sid}\n"
                            f"Title: {card.get('title', sid)}\n"
                            f"SDK: {info.get('sdk')}, Likes: {info.get('likes')}\n"
                            f"License: {card.get('license', 'unspecified')}\n"
                            f"Short description: {card.get('short_description', '')}\n\n"
                            f"README excerpt:\n{readme}"
                        )
                        return combined[:8000]

            # For GitHub repos, fetch the public repo API + README cleanly if possible
            if "github.com/" in url:
                parts = url.rstrip("/").split("github.com/")[-1].split("/")
                if len(parts) >= 2:
                    owner, repo = parts[0], parts[1]
                    api_resp = client.get(f"https://api.github.com/repos/{owner}/{repo}")
                    if api_resp.status_code == 200:
                        info = api_resp.json()
                        readme_resp = client.get(
                            f"https://raw.githubusercontent.com/{owner}/{repo}/HEAD/README.md"
                        )
                        readme = (
                            readme_resp.text[:6000]
                            if readme_resp.status_code == 200
                            else ""
                        )
                        combined = (
                            f"Repository: {info.get('full_name')}\n"
                            f"Description: {info.get('description')}\n"
                            f"Stars: {info.get('stargazers_count')}, Language: {info.get('language')}, "
                            f"License: {(info.get('license') or {}).get('spdx_id')}\n\n"
                            f"README excerpt:\n{readme}"
                        )
                        return combined[:8000]

            resp = client.get(url)
            if resp.status_code < 400 and resp.text:
                extracted = extract_clean_text(resp.text, max_chars=7500)
                if len(extracted) >= 200:
                    return extracted
    except Exception:
        pass

    return fallback_summary or "No additional page text available beyond feed summary."
