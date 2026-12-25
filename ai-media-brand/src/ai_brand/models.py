"""Typed data models for topic discovery, verification, and scoring."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class SourceCategory(str, Enum):
    # Legacy AI media brand categories (preserved for existing Supabase/SQLite rows)
    AI_LAB = "ai_lab"
    OPEN_SOURCE = "open_source"
    RESEARCH = "research"
    TOOLS_NEWS = "tools_news"
    INDIA_AI = "india_ai"
    # IT Placement Interview Platform categories
    DSA_CODING = "dsa_coding"
    AI_ML = "ai_ml"
    SYSTEM_DESIGN = "system_design"
    SOFTWARE_DEV = "software_dev"
    CS_FUNDAMENTALS = "cs_fundamentals"
    PLACEMENT_PREP = "placement_prep"


class TopicStatus(str, Enum):
    QUEUED = "queued"
    SELECTED = "selected"
    REJECTED = "rejected"
    DUPLICATE = "duplicate"
    PRODUCED = "produced"


class TopicCandidate(BaseModel):
    """Raw topic discovered from an official API or RSS feed."""

    source_id: str
    source_name: str
    category: SourceCategory
    title: str
    url: str
    published_at: datetime | None = None
    summary: str = ""
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class ScoreBreakdown(BaseModel):
    """Transparent 0-100 scoring breakdown across all six criteria."""

    current_relevance: float = 0.0   # 0..20
    audience_usefulness: float = 0.0 # 0..20
    trending_potential: float = 0.0  # 0..15
    novelty: float = 0.0             # 0..15
    india_relevance: float = 0.0     # 0..15
    visual_demo_potential: float = 0.0  # 0..15

    @property
    def total(self) -> float:
        return round(
            self.current_relevance
            + self.audience_usefulness
            + self.trending_potential
            + self.novelty
            + self.india_relevance
            + self.visual_demo_potential,
            2,
        )


class VerificationResult(BaseModel):
    """Outcome of verifying a candidate's URL, date, availability, and pricing."""

    canonical_url: str
    is_url_live: bool
    http_status: int | None = None
    is_fresh: bool
    age_days: float | None = None
    availability: str = "unknown"       # e.g. available_now, announced, research_paper, waitlist
    pricing_tier: str = "unknown"       # e.g. free_open_source, free_tier, paid, unknown
    india_relevance_note: str = ""
    evidence_type: str = "general_interview_prep"  # verified_company_experience | general_interview_prep | tech_career_update
    company_tags: list[str] = Field(default_factory=list)
    interview_pattern: str = ""
    claims_notes: list[str] = Field(default_factory=list)
    rejection_reason: str | None = None


class VerifiedTopic(BaseModel):
    """Fully verified, deduplicated, and scored topic stored in the queue."""

    topic_key: str
    source_id: str
    source_name: str
    category: SourceCategory
    title: str
    url: str
    canonical_url: str
    published_at: datetime | None = None
    summary: str = ""
    verification: VerificationResult
    scores: ScoreBreakdown
    total_score: float
    status: TopicStatus = TopicStatus.QUEUED
    suggested_format: str = "screen_demo_plus_motion"
    discovered_at: datetime


class DiscoveryRunSummary(BaseModel):
    """Summary metrics for one discovery pipeline run."""

    run_id: str
    started_at: datetime
    finished_at: datetime
    sources_queried: int
    sources_succeeded: int
    raw_fetched: int
    duplicates_skipped: int
    rejected_count: int
    queued_count: int
    selected_count: int
    errors: list[str] = Field(default_factory=list)


class VisualAssetType(str, Enum):
    SCREEN_RECORDING = "screen_recording"
    PRODUCT_SCREENSHOT = "product_screenshot"
    MOTION_DIAGRAM = "motion_diagram"
    CODE_WALKTHROUGH = "code_walkthrough"
    B_ROLL = "b_roll"
    AI_ILLUSTRATION = "ai_illustration"
    AI_PRESENTER = "ai_presenter"


class NarrativeStructure(str, Enum):
    RESULT_FIRST = "result_first_reveal"
    PROBLEM_VS_SOLUTION = "problem_vs_solution"
    LIVE_DEMO_WALKTHROUGH = "live_demo_walkthrough"
    CURIOSITY_EXPLAINER = "curiosity_explainer"


class StoryboardScene(BaseModel):
    """One visual scene aligned with a portion of the voiceover."""

    scene_number: int
    duration_sec: float
    narration_segment: str
    visual_instruction: str
    on_screen_text: str
    visual_asset_type: VisualAssetType
    motion_preset: str = ""
    interaction_prompt: str = ""
    hero_metric: str = ""
    comparison_pair: list[str] = Field(default_factory=list)
    visual_mood: str = "clean"


class BilingualLine(BaseModel):
    """Legacy synchronized bilingual narration + caption beat for AutopilotReel."""

    tts_hindi: str
    hinglish: str
    english: str
    keywords: list[str] = Field(default_factory=list)


class ScriptBeat(BaseModel):
    """Dual-script beat for the bespoke continuous simulation engine."""

    beat_id: int
    caption_english: str
    caption_hinglish: str
    tts_devanagari: str = ""
    visual_cue: str
    keywords: list[str] = Field(default_factory=list)


class GeneratedScriptPayload(BaseModel):
    """Structured output returned by Gemini for a single Reel."""

    video_title: str
    main_hook: str
    narration: str
    estimated_duration_sec: float
    voice_name: str
    visual_style_direction: str
    narrative_structure: NarrativeStructure = NarrativeStructure.CURIOSITY_EXPLAINER
    storyboard: list[StoryboardScene]
    subtitle_phrases: list[str]
    beats: list[ScriptBeat] = Field(default_factory=list)
    bilingual_lines: list[BilingualLine] = Field(default_factory=list)
    instagram_caption: str
    hashtags: list[str]
    source_references: list[str]
    claims_made: list[str]


class ClaimCheckResult(BaseModel):
    """Result of cross-checking script claims against source text."""

    passed: bool
    unsupported_claims: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class ScriptValidationResult(BaseModel):
    """Combined quality and factual claim check for a generated script."""

    passed: bool
    word_count: int
    issues: list[str] = Field(default_factory=list)
    claim_check: ClaimCheckResult


class VideoScriptRecord(BaseModel):
    """Stored script + validation record linked to a VerifiedTopic."""

    topic_key: str
    payload: GeneratedScriptPayload
    validation: ScriptValidationResult
    source_excerpt: str = ""
    model_used: str = ""
    created_at: datetime
    updated_at: datetime


class VideoStatus(str, Enum):
    READY_FOR_APPROVAL = "ready_for_approval"
    QA_FAILED = "qa_failed"
    APPROVED = "approved"
    PUBLISHED = "published"
    REJECTED = "rejected"


class VideoBuildRecord(BaseModel):
    """Rendered video artifact and QA audit linked to a topic_key."""

    topic_key: str
    mp4_path: str
    style_direction: str
    voice_name: str
    duration_sec: float
    status: VideoStatus
    qa_json: str
    created_at: datetime
    updated_at: datetime


class PublicationStatus(str, Enum):
    SCHEDULED = "scheduled"
    DRY_RUN_PASSED = "dry_run_passed"
    CONTAINER_CREATED = "container_created"
    PUBLISHED = "published"
    FAILED = "failed"


class PublicationRecord(BaseModel):
    """Tracks scheduling, Meta container state, and published Reel metadata."""

    topic_key: str
    status: PublicationStatus
    scheduled_for_ist: datetime | None = None
    caption: str = ""
    public_video_url: str = ""
    ig_container_id: str = ""
    ig_media_id: str = ""
    permalink: str = ""
    error_message: str = ""
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class SystemControls(BaseModel):
    """Persistent automation switches controlled via the Dashboard."""

    paused: bool = False
    daily_video_target: int = 5
    auto_publish_enabled: bool = False
    ist_publish_slots: list[str] = Field(
        default_factory=lambda: ["09:00", "12:30", "16:30", "19:30", "21:30"]
    )
    updated_at: datetime


class ActivityLogEntry(BaseModel):
    """Structured event log displayed in the Dashboard."""

    id: int | None = None
    level: str = "INFO"
    component: str
    message: str
    created_at: datetime


class MediaInsightRecord(BaseModel):
    """Official Meta Insights snapshot for a published Reel."""

    topic_key: str
    ig_media_id: str
    window_label: str       # e.g. "2h", "24h", "72h", "7d"
    plays: int = 0
    reach: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    saved: int = 0
    total_interactions: int = 0
    avg_watch_time_sec: float | None = None
    collected_at: datetime
