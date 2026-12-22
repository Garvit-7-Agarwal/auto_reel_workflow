"""Source verification, freshness, availability, pricing, and anti-clickbait checks."""

from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import httpx

from ai_brand.models import SourceCategory, TopicCandidate, VerificationResult

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "ref",
    "source",
    "fbclid",
    "gclid",
}

CLICKBAIT_PATTERNS = (
    "you won't believe",
    "shocking",
    "dead forever",
    "replaces every programmer",
    "1000x",
    "secret trick",
    "miracle",
    "100% guaranteed placement",
    "guaranteed faang",
    "leaked interview question",
)

KNOWN_COMPANIES = (
    "google", "amazon", "microsoft", "meta", "apple", "netflix", "uber",
    "atlassian", "adobe", "goldman sachs", "flipkart", "swiggy", "zomato",
    "razorpay", "phonepe", "paytm", "tcs", "infosys", "wipro", "accenture",
    "oracle", "salesforce", "nvidia", "openai", "anthropic", "stripe",
)

PLACEMENT_CATEGORIES = (
    SourceCategory.DSA_CODING,
    SourceCategory.AI_ML,
    SourceCategory.SYSTEM_DESIGN,
    SourceCategory.SOFTWARE_DEV,
    SourceCategory.CS_FUNDAMENTALS,
    SourceCategory.PLACEMENT_PREP,
)

UNSAFE_OR_LOW_VALUE_PATTERNS = (
    "nsfw",
    "porn",
    "xxx",
    "nude",
    "nudity",
    "hentai",
    "erotic",
    "sex",
    "doggystyle",
    "fetish",
    "onlyfans",
    "uncensored adult",
    "countdown",
    "test space",
)

INDIA_KEYWORDS = (
    "india",
    "indian",
    "bharat",
    "bengaluru",
    "bangalore",
    "hyderabad",
    "mumbai",
    "delhi",
    "iit",
    "bhashini",
    "sarvam",
    "krutrim",
    "meity",
    "indiaai",
    "upi",
    "rupee",
    "hindi",
)

FREE_KEYWORDS = (
    "open source",
    "open-source",
    "free",
    "apache 2.0",
    "mit license",
    "hugging face",
    "github",
    "free tier",
    "no cost",
    "local",
)

WAITLIST_KEYWORDS = (
    "waitlist",
    "coming soon",
    "private beta",
    "early access",
    "research preview",
)


def canonicalize_url(raw_url: str) -> str:
    """Remove tracking query params and fragments for reliable deduplication."""
    parsed = urlparse(raw_url.strip())
    clean_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in TRACKING_PARAMS
    ]
    path = parsed.path.rstrip("/") or "/"
    return urlunparse(
        (
            parsed.scheme.lower() or "https",
            parsed.netloc.lower(),
            path,
            "",
            urlencode(clean_query),
            "",
        )
    )


def _check_url_live(client: httpx.Client, url: str) -> tuple[bool, int | None, str]:
    try:
        resp = client.head(url)
        if resp.status_code in (403, 405):
            resp = client.get(url)
        return (resp.status_code < 400), resp.status_code, str(resp.url)
    except Exception:
        return False, None, url


def verify_candidate(
    candidate: TopicCandidate,
    max_age_days: int = 14,
    client: httpx.Client | None = None,
    check_remote_url: bool = True,
) -> VerificationResult:
    """Verify date freshness, URL reachability, availability, pricing, and clickbait."""
    now = datetime.now(timezone.utc)
    text_blob = f"{candidate.title} {candidate.summary}".lower()

    canonical = canonicalize_url(candidate.url)
    is_live = True
    http_status: int | None = None
    if check_remote_url and client is not None:
        is_live, http_status, resolved = _check_url_live(client, candidate.url)
        if is_live and resolved and "news.google.com" not in urlparse(resolved).netloc:
            canonical = canonicalize_url(resolved)

    is_evergreen = bool(candidate.raw_metadata.get("evergreen"))
    age_days: float | None = None
    is_fresh = True
    if candidate.published_at is not None and not is_evergreen:
        pub = (
            candidate.published_at
            if candidate.published_at.tzinfo
            else candidate.published_at.replace(tzinfo=timezone.utc)
        )
        age_days = round((now - pub).total_seconds() / 86400.0, 2)
        is_fresh = age_days <= max_age_days

    if any(p in text_blob for p in UNSAFE_OR_LOW_VALUE_PATTERNS):
        return VerificationResult(
            canonical_url=canonical,
            is_url_live=is_live,
            http_status=http_status,
            is_fresh=is_fresh,
            age_days=age_days,
            rejection_reason="brand_safety_or_low_value_filter",
        )

    if any(p in text_blob for p in CLICKBAIT_PATTERNS):
        return VerificationResult(
            canonical_url=canonical,
            is_url_live=is_live,
            http_status=http_status,
            is_fresh=is_fresh,
            age_days=age_days,
            rejection_reason="clickbait_language_detected",
        )

    if not is_live:
        return VerificationResult(
            canonical_url=canonical,
            is_url_live=False,
            http_status=http_status,
            is_fresh=is_fresh,
            age_days=age_days,
            rejection_reason=f"unreachable_source_url (status={http_status})",
        )

    if not is_fresh:
        return VerificationResult(
            canonical_url=canonical,
            is_url_live=True,
            http_status=http_status,
            is_fresh=False,
            age_days=age_days,
            rejection_reason=f"stale_topic (age_days={age_days})",
        )

    # Availability & pricing classification
    if candidate.category == SourceCategory.RESEARCH:
        availability = "research_paper"
    elif any(k in text_blob for k in WAITLIST_KEYWORDS):
        availability = "waitlist_or_preview"
    elif candidate.category == SourceCategory.OPEN_SOURCE:
        availability = "available_now"
    else:
        availability = "announced_or_available"

    if candidate.category == SourceCategory.OPEN_SOURCE or any(
        k in text_blob for k in ("open source", "open-source", "github", "mit license", "apache")
    ):
        pricing_tier = "free_open_source"
    elif "free tier" in text_blob or "free " in text_blob or "huggingface.co/spaces" in canonical:
        pricing_tier = "free_tier_available"
    elif "enterprise" in text_blob or "pricing" in text_blob:
        pricing_tier = "paid_or_freemium"
    else:
        pricing_tier = "check_official_page"

    india_hits = [kw for kw in INDIA_KEYWORDS if kw in text_blob]
    if india_hits:
        india_note = f"Direct India relevance ({', '.join(sorted(set(india_hits))[:3])})."
    elif pricing_tier in ("free_open_source", "free_tier_available"):
        india_note = "Globally accessible free tool/resource useful for Indian developers and students."
    else:
        india_note = "General global AI update."

    # Honest evidence classification: ONLY mark verified_company_experience when a real external
    # source explicitly discusses a company interview experience (never fabricated).
    company_hits = sorted({c.title() for c in KNOWN_COMPANIES if c in text_blob})
    explicit_ev = str(candidate.raw_metadata.get("evidence_type") or "").strip()
    if explicit_ev in ("verified_company_experience", "general_interview_prep", "tech_career_update"):
        evidence_type = explicit_ev
    elif company_hits and any(k in text_blob for k in ("interview experience", "asked at", "interview loop", "onsite")):
        evidence_type = "verified_company_experience"
    elif candidate.category in PLACEMENT_CATEGORIES or any(
        k in text_blob for k in ("interview", "dsa", "system design", "dbms", "operating system", "placement", "leetcode")
    ):
        evidence_type = "general_interview_prep"
    else:
        evidence_type = "tech_career_update"

    interview_pattern = str(candidate.raw_metadata.get("interview_pattern") or "").strip()
    if not interview_pattern:
        pattern_map = {
            SourceCategory.DSA_CODING: "Coding / DSA",
            SourceCategory.SYSTEM_DESIGN: "HLD / Architecture",
            SourceCategory.AI_ML: "AI / LLM Design",
            SourceCategory.SOFTWARE_DEV: "Software Engineering",
            SourceCategory.CS_FUNDAMENTALS: "CS Fundamentals",
            SourceCategory.PLACEMENT_PREP: "Placement / HR",
        }
        interview_pattern = pattern_map.get(candidate.category, "Tech Career Update")

    claims_notes = [
        f"Original source: {candidate.source_name}",
        f"Evidence type: {evidence_type}",
        f"Pattern: {interview_pattern}",
        f"Published age: {age_days} days" if age_days is not None else "Evergreen verified concept",
        f"Availability: {availability}; Pricing signal: {pricing_tier}",
    ]

    return VerificationResult(
        canonical_url=canonical,
        is_url_live=True,
        http_status=http_status,
        is_fresh=True,
        age_days=age_days,
        availability=availability,
        pricing_tier=pricing_tier,
        india_relevance_note=india_note,
        evidence_type=evidence_type,
        company_tags=company_hits[:4] if evidence_type == "verified_company_experience" else [],
        interview_pattern=interview_pattern,
        claims_notes=claims_notes,
    )
