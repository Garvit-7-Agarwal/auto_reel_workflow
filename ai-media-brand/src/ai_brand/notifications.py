"""Webhook notifications for pipeline completions and error alerts."""

from __future__ import annotations

import httpx


def send_notification(
    webhook_url: str,
    title: str,
    message: str,
    level: str = "INFO",
    client: httpx.Client | None = None,
) -> bool:
    """Send a Discord/Slack-compatible webhook message safely."""
    url = webhook_url.strip()
    if not url:
        return False
    text = f"[{level.upper()}] **{title}**\n{message}"
    payload = {"content": text, "text": text}
    try:
        if client is not None:
            resp = client.post(url, json=payload, timeout=8.0)
        else:
            with httpx.Client(timeout=8.0) as c:
                resp = c.post(url, json=payload)
        return resp.status_code < 400
    except Exception:
        return False
