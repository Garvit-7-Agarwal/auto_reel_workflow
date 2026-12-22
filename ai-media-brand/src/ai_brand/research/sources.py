"""Official API and RSS/Atom feed connectors for AI topic discovery."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Callable

import feedparser
import httpx

from ai_brand.models import SourceCategory, TopicCandidate
from ai_brand.research.placement_bank import get_curated_placement_candidates

USER_AGENT = "AIMediaBrandResearch/0.1 (official-rss-and-api-discovery)"

AI_KEYWORDS = (
    "ai",
    "artificial intelligence",
    "llm",
    "agent",
    "agentic",
    "gemini",
    "openai",
    "gpt",
    "claude",
    "anthropic",
    "hugging face",
    "deepseek",
    "qwen",
    "llama",
    "mistral",
    "nvidia",
    "robotics",
    "diffusion",
    "multimodal",
    "open source",
    "machine learning",
    "neural",
    "mcp",
    "indiaai",
    "bhashini",
    "sarvam",
)


@dataclass(frozen=True)
class SourceDefinition:
    source_id: str
    source_name: str
    category: SourceCategory
    fetcher: str
    url: str
    require_ai_filter: bool = False


RSS_SOURCES: tuple[SourceDefinition, ...] = (
    SourceDefinition(
        source_id="google_ai_blog",
        source_name="Google AI Blog",
        category=SourceCategory.AI_LAB,
        fetcher="rss",
        url="https://blog.google/technology/ai/rss/",
    ),
    SourceDefinition(
        source_id="deepmind_blog",
        source_name="Google DeepMind",
        category=SourceCategory.AI_LAB,
        fetcher="rss",
        url="https://deepmind.google/blog/rss.xml",
    ),
    SourceDefinition(
        source_id="openai_news",
        source_name="OpenAI News",
        category=SourceCategory.AI_LAB,
        fetcher="rss",
        url="https://openai.com/news/rss.xml",
    ),
    SourceDefinition(
        source_id="huggingface_blog",
        source_name="Hugging Face Blog",
        category=SourceCategory.OPEN_SOURCE,
        fetcher="rss",
        url="https://huggingface.co/blog/feed.xml",
    ),
    SourceDefinition(
        source_id="nvidia_blog",
        source_name="NVIDIA Blog",
        category=SourceCategory.AI_LAB,
        fetcher="rss",
        url="https://blogs.nvidia.com/feed/",
        require_ai_filter=True,
    ),
    SourceDefinition(
        source_id="azure_ai_blog",
        source_name="Microsoft Azure Blog",
        category=SourceCategory.AI_LAB,
        fetcher="rss",
        url="https://azure.microsoft.com/en-us/blog/feed/",
        require_ai_filter=True,
    ),
    SourceDefinition(
        source_id="techcrunch_ai",
        source_name="TechCrunch AI",
        category=SourceCategory.TOOLS_NEWS,
        fetcher="rss",
        url="https://techcrunch.com/category/artificial-intelligence/feed/",
    ),
    SourceDefinition(
        source_id="analytics_india_mag",
        source_name="Analytics India Magazine",
        category=SourceCategory.INDIA_AI,
        fetcher="rss",
        url="https://analyticsindiamag.com/feed/",
        require_ai_filter=True,
    ),
    SourceDefinition(
        source_id="pib_india_tech",
        source_name="PIB India (MeitY / Govt)",
        category=SourceCategory.INDIA_AI,
        fetcher="rss",
        url="https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3",
        require_ai_filter=True,
    ),
    SourceDefinition(
        source_id="google_news_india_ai",
        source_name="India AI News Feed",
        category=SourceCategory.INDIA_AI,
        fetcher="rss",
        url="https://news.google.com/rss/search?q=India+AI+when:7d&hl=en-IN&gl=IN&ceid=IN:en",
        require_ai_filter=True,
    ),
)


def _clean_text(raw: str, max_len: int = 500) -> str:
    text = html.unescape(raw or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_len]


def _contains_ai_signal(title: str, summary: str) -> bool:
    haystack = f" {title} {summary} ".lower()
    for kw in AI_KEYWORDS:
        if len(kw) <= 3:
            if re.search(rf"\b{re.escape(kw)}\b", haystack):
                return True
        elif kw in haystack:
            return True
    return False


def _parse_datetime(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = parsedate_to_datetime(raw)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def fetch_rss_source(
    client: httpx.Client,
    src: SourceDefinition,
    limit: int = 10,
) -> list[TopicCandidate]:
    resp = client.get(src.url)
    resp.raise_for_status()
    parsed = feedparser.parse(resp.text)
    items: list[TopicCandidate] = []
    for entry in parsed.entries[: limit * 2]:
        title = _clean_text(getattr(entry, "title", ""), max_len=240)
        link = getattr(entry, "link", "").strip()
        if not title or not link:
            continue
        summary = _clean_text(
            getattr(entry, "summary", "") or getattr(entry, "description", ""),
            max_len=600,
        )
        if src.require_ai_filter and not _contains_ai_signal(title, summary):
            continue
        pub_raw = getattr(entry, "published", None) or getattr(entry, "updated", None)
        pub_dt = _parse_datetime(pub_raw)
        if pub_dt is None and getattr(entry, "published_parsed", None):
            t = entry.published_parsed
            pub_dt = datetime(*t[:6], tzinfo=timezone.utc)
        items.append(
            TopicCandidate(
                source_id=src.source_id,
                source_name=src.source_name,
                category=src.category,
                title=title,
                url=link,
                published_at=pub_dt,
                summary=summary,
            )
        )
        if len(items) >= limit:
            break
    return items


def fetch_huggingface_daily_papers(
    client: httpx.Client,
    limit: int = 12,
) -> list[TopicCandidate]:
    resp = client.get(f"https://huggingface.co/api/daily_papers?limit={limit}")
    resp.raise_for_status()
    data = resp.json()
    items: list[TopicCandidate] = []
    for row in data:
        paper = row.get("paper") or {}
        paper_id = paper.get("id")
        title = _clean_text(row.get("title") or paper.get("title", ""), max_len=240)
        if not paper_id or not title:
            continue
        summary = _clean_text(paper.get("summary") or row.get("summary", ""), max_len=600)
        pub_dt = _parse_datetime(row.get("publishedAt") or paper.get("publishedAt"))
        items.append(
            TopicCandidate(
                source_id="huggingface_daily_papers",
                source_name="Hugging Face Daily Papers",
                category=SourceCategory.RESEARCH,
                title=title,
                url=f"https://huggingface.co/papers/{paper_id}",
                published_at=pub_dt,
                summary=summary,
                raw_metadata={
                    "upvotes": paper.get("upvotes", 0),
                    "github_repo": paper.get("githubRepo"),
                },
            )
        )
    return items


def fetch_huggingface_trending_spaces(
    client: httpx.Client,
    limit: int = 10,
) -> list[TopicCandidate]:
    resp = client.get(
        f"https://huggingface.co/api/spaces?sort=trendingScore&limit={limit}"
    )
    resp.raise_for_status()
    data = resp.json()
    items: list[TopicCandidate] = []
    for space in data:
        space_id = space.get("id")
        if not space_id:
            continue
        if space.get("private") or space.get("disabled"):
            continue
        likes = int(space.get("likes", 0) or 0)
        sdk = space.get("sdk", "gradio")
        pub_dt = _parse_datetime(space.get("createdAt"))
        card = space.get("cardData") or {}
        if card.get("nsfw"):
            continue
        title_hint = card.get("title") or space_id.split("/")[-1].replace("-", " ")
        items.append(
            TopicCandidate(
                source_id="huggingface_trending_spaces",
                source_name="Hugging Face Trending Spaces",
                category=SourceCategory.OPEN_SOURCE,
                title=f"Free AI Demo Space: {title_hint} ({space_id})",
                url=f"https://huggingface.co/spaces/{space_id}",
                published_at=pub_dt,
                summary=f"Interactive open-source {sdk} AI app on Hugging Face with {likes} likes.",
                raw_metadata={"likes": likes, "sdk": sdk, "space_id": space_id},
            )
        )
    return items


def fetch_github_trending_ai(
    client: httpx.Client,
    github_token: str = "",
    limit: int = 12,
) -> list[TopicCandidate]:
    since = (datetime.now(timezone.utc) - timedelta(days=10)).strftime("%Y-%m-%d")
    headers = {"Accept": "application/vnd.github+json"}
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"
    resp = client.get(
        "https://api.github.com/search/repositories",
        params={
            "q": f"(topic:ai OR topic:ai-agents OR topic:llm) pushed:>{since} stars:>150",
            "sort": "stars",
            "order": "desc",
            "per_page": limit,
        },
        headers=headers,
    )
    resp.raise_for_status()
    data = resp.json()
    items: list[TopicCandidate] = []
    for repo in data.get("items", []):
        full_name = repo.get("full_name")
        html_url = repo.get("html_url")
        if not full_name or not html_url:
            continue
        stars = int(repo.get("stargazers_count", 0) or 0)
        desc = _clean_text(repo.get("description") or "", max_len=500)
        pub_dt = _parse_datetime(repo.get("pushed_at") or repo.get("created_at"))
        items.append(
            TopicCandidate(
                source_id="github_trending_ai",
                source_name="GitHub AI Repositories",
                category=SourceCategory.OPEN_SOURCE,
                title=f"Open-Source AI Repo: {full_name}",
                url=html_url,
                published_at=pub_dt,
                summary=desc or f"Trending open-source AI project on GitHub ({stars:,} stars).",
                raw_metadata={
                    "stars": stars,
                    "language": repo.get("language"),
                    "license": (repo.get("license") or {}).get("spdx_id"),
                },
            )
        )
    return items


def fetch_arxiv_ai_papers(
    client: httpx.Client,
    limit: int = 10,
) -> list[TopicCandidate]:
    resp = client.get(
        "https://export.arxiv.org/api/query",
        params={
            "search_query": "cat:cs.AI OR cat:cs.CL",
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": limit,
        },
    )
    resp.raise_for_status()
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(resp.text)
    items: list[TopicCandidate] = []
    for entry in root.findall("atom:entry", ns):
        title = _clean_text(entry.findtext("atom:title", "", ns), max_len=240)
        link = (entry.findtext("atom:id", "", ns) or "").strip()
        summary = _clean_text(entry.findtext("atom:summary", "", ns), max_len=600)
        pub_dt = _parse_datetime(entry.findtext("atom:published", None, ns))
        if title and link:
            items.append(
                TopicCandidate(
                    source_id="arxiv_ai",
                    source_name="arXiv cs.AI / cs.CL",
                    category=SourceCategory.RESEARCH,
                    title=title,
                    url=link,
                    published_at=pub_dt,
                    summary=summary,
                )
            )
    return items


def fetch_hn_interview_discussions(
    client: httpx.Client,
    limit: int = 10,
) -> list[TopicCandidate]:
    """Fetch real recent interview / system design / placement discussions from Hacker News Algolia API."""
    queries = (
        ("system design interview", SourceCategory.SYSTEM_DESIGN, "HLD / Architecture"),
        ("software engineer interview experience", SourceCategory.PLACEMENT_PREP, "Interview Experience"),
        ("LLM RAG AI interview", SourceCategory.AI_ML, "AI / LLM Design"),
    )
    items: list[TopicCandidate] = []
    seen: set[str] = set()
    per_q = max(3, limit // len(queries))
    for query, cat, pattern in queries:
        resp = client.get(
            "https://hn.algolia.com/api/v1/search_by_date",
            params={"query": query, "tags": "story", "hitsPerPage": per_q},
        )
        resp.raise_for_status()
        for hit in resp.json().get("hits", []):
            title = _clean_text(hit.get("title") or "", max_len=240)
            url = (hit.get("url") or "").strip() or (
                f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
            )
            if not title or url in seen:
                continue
            seen.add(url)
            pub_dt = _parse_datetime(hit.get("created_at"))
            points = int(hit.get("points") or 0)
            comments = int(hit.get("num_comments") or 0)
            items.append(
                TopicCandidate(
                    source_id="hn_interview_discussions",
                    source_name="Hacker News Discussions",
                    category=cat,
                    title=title,
                    url=url,
                    published_at=pub_dt,
                    summary=f"Community engineering discussion ({points} points, {comments} comments).",
                    raw_metadata={
                        "upvotes": points,
                        "comments": comments,
                        "interview_pattern": pattern,
                    },
                )
            )
    return items[:limit]


def fetch_github_interview_repos(
    client: httpx.Client,
    github_token: str = "",
    limit: int = 8,
) -> list[TopicCandidate]:
    """Fetch popular open-source DSA / System Design / Interview prep repos via GitHub API."""
    headers = {"Accept": "application/vnd.github+json"}
    if github_token.strip():
        headers["Authorization"] = f"Bearer {github_token.strip()}"
    resp = client.get(
        "https://api.github.com/search/repositories",
        params={
            "q": "system-design OR coding-interview OR dsa-interview pushed:>2026-01-01",
            "sort": "stars",
            "order": "desc",
            "per_page": limit,
        },
        headers=headers,
    )
    resp.raise_for_status()
    items: list[TopicCandidate] = []
    for repo in resp.json().get("items", []):
        title = _clean_text(repo.get("full_name") or "", max_len=140)
        url = (repo.get("html_url") or "").strip()
        desc = _clean_text(repo.get("description") or "", max_len=500)
        blob = f"{title} {desc}".lower()
        if "system" in blob or "design" in blob:
            cat = SourceCategory.SYSTEM_DESIGN
        elif "dsa" in blob or "leetcode" in blob or "algorithm" in blob:
            cat = SourceCategory.DSA_CODING
        else:
            cat = SourceCategory.PLACEMENT_PREP
        if title and url:
            items.append(
                TopicCandidate(
                    source_id="github_interview_repos",
                    source_name="GitHub Interview Repos",
                    category=cat,
                    title=f"Interview Resource: {title}",
                    url=url,
                    published_at=_parse_datetime(repo.get("pushed_at")),
                    summary=desc or "Open-source interview preparation repository.",
                    raw_metadata={
                        "stars": int(repo.get("stargazers_count") or 0),
                        "evergreen": True,
                        "evidence_type": "general_interview_prep",
                        "interview_pattern": "Open-Source Prep",
                    },
                )
            )
    return items


def discover_all_candidates(
    timeout_seconds: float = 12.0,
    github_token: str = "",
) -> tuple[list[TopicCandidate], int, int, list[str]]:
    """Query all configured official sources safely and return candidates + stats."""
    candidates: list[TopicCandidate] = []
    errors: list[str] = []
    queried = 0
    succeeded = 0

    # 1. Verified evergreen IT Placement concept bank (always reliable, $0, zero fabricated claims)
    queried += 1
    try:
        candidates.extend(get_curated_placement_candidates(limit=21))
        succeeded += 1
    except Exception as exc:
        errors.append(f"placement_curated_bank: {exc}")

    with httpx.Client(
        timeout=timeout_seconds,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    ) as client:
        for src in RSS_SOURCES:
            queried += 1
            try:
                candidates.extend(fetch_rss_source(client, src))
                succeeded += 1
            except Exception as exc:
                errors.append(f"{src.source_id}: {exc}")

        api_fetchers: list[tuple[str, Callable[[], list[TopicCandidate]]]] = [
            ("hn_interview_discussions", lambda: fetch_hn_interview_discussions(client)),
            ("github_interview_repos", lambda: fetch_github_interview_repos(client, github_token=github_token)),
            ("huggingface_daily_papers", lambda: fetch_huggingface_daily_papers(client)),
            ("huggingface_trending_spaces", lambda: fetch_huggingface_trending_spaces(client)),
            ("github_trending_ai", lambda: fetch_github_trending_ai(client, github_token=github_token)),
            ("arxiv_ai", lambda: fetch_arxiv_ai_papers(client)),
        ]
        for name, fn in api_fetchers:
            queried += 1
            try:
                candidates.extend(fn())
                succeeded += 1
            except Exception as exc:
                errors.append(f"{name}: {exc}")

    return candidates, queried, succeeded, errors
