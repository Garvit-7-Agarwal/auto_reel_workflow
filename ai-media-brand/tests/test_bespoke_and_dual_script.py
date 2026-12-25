"""Unit tests for the Dual-Script Phonetic TTS engine and Bespoke Simulation SDK."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from ai_brand.config import Settings
from ai_brand.dashboard.app import create_app
from ai_brand.models import GeneratedScriptPayload, ScriptBeat
from ai_brand.video.bespoke.scene_gen import load_reel_kit_js
from ai_brand.video.dual_script_tts import (
    align_dual_script_timings,
    get_tts_provider,
    validate_devanagari_tts,
)
from ai_brand.video.qa_inspector import BespokeVisionCritique


def test_validate_devanagari_tts_strictly_blocks_latin_and_digits() -> None:
    pure = "तुम्हारे पास एक हज़ार वाइन बॉटल्स हैं, और सिर्फ़ एक में ज़हर है।"
    assert validate_devanagari_tts(pure) == []

    latin_bad = "तुम्हारे पास एक हज़ार wine bottles हैं।"
    assert any("Latin" in e for e in validate_devanagari_tts(latin_bad))

    digit_bad = "तुम्हारे पास 1000 वाइन बॉटल्स हैं।"
    assert any("digit" in e for e in validate_devanagari_tts(digit_bad))

    deva_digit_bad = "तुम्हारे पास १००० वाइन बॉटल्स हैं।"
    assert any("digit" in e for e in validate_devanagari_tts(deva_digit_bad))

    assert validate_devanagari_tts("") != []


def test_align_dual_script_timings_zero_drift() -> None:
    beats = [
        ScriptBeat(
            beat_id=1,
            caption_hinglish="Tumhare paas 1,000 bottles hain",
            caption_english="You have 1,000 bottles",
            tts_devanagari="तुम्हारे पास एक हज़ार बॉटल्स हैं",
            visual_cue="Show 1,000 bottle grid",
            keywords=["1,000", "bottles"],
        ),
        ScriptBeat(
            beat_id=2,
            caption_hinglish="Sirf 10 rats chahiye",
            caption_english="You only need 10 rats",
            tts_devanagari="सिर्फ़ दस चूहे चाहिए",
            visual_cue="Show 10 numbered rats",
            keywords=["10", "rats"],
        ),
    ]
    timings = [
        (0.25, 2.25, [{"w": "तुम्हारे", "t0": 0.0, "t1": 0.4}, {"w": "पास", "t0": 0.42, "t1": 0.7}, {"w": "बॉटल्स", "t0": 1.1, "t1": 1.6}, {"w": "हैं", "t0": 1.65, "t1": 1.95}]),
        (2.33, 3.83, [{"w": "सिर्फ़", "t0": 0.0, "t1": 0.35}, {"w": "दस", "t0": 0.38, "t1": 0.7}, {"w": "चूहे", "t0": 0.75, "t1": 1.1}, {"w": "चाहिए", "t0": 1.12, "t1": 1.45}]),
    ]
    aligned_beats, words = align_dual_script_timings(beats, timings, primary_lang="en-IN")
    assert len(aligned_beats) == 2
    assert aligned_beats[0]["start_s"] == 0.25
    assert aligned_beats[0]["end_s"] == 2.25
    assert aligned_beats[1]["start_s"] == 2.33
    assert aligned_beats[1]["end_s"] == 3.83
    # Primary words now align 1:1 with English upper caption
    assert len(words) == 9
    assert words[0]["w"] == "You"
    assert words[0]["start_s"] == 0.25
    assert words[-1]["w"] == "rats"
    assert words[-1]["end_s"] == 3.83


def test_pluggable_tts_provider_selection() -> None:
    s_edge = Settings(tts_provider="edge")
    assert get_tts_provider(s_edge).name == "edge"
    s_gem = Settings(tts_provider="gemini_tts", gemini_api_key="dummy")
    assert get_tts_provider(s_gem).name == "gemini_tts"
    s_sarv = Settings(tts_provider="sarvam", sarvam_api_key="dummy")
    assert get_tts_provider(s_sarv).name == "sarvam"


def test_reel_kit_js_contains_required_sdk_exports() -> None:
    js = load_reel_kit_js()
    for sym in (
        "drawBackground",
        "drawHeaderHUD",
        "drawCounterCard",
        "drawArrow",
        "drawDashedWire",
        "drawParticleStream",
        "preloadSvgSprites",
        "drawSvgSprite",
        "cameraTransform",
        "drawCaptions",
        "easeOutCubic",
        "easeInOutCubic",
        "spring",
    ):
        assert sym in js, f"Missing ReelKit symbol: {sym}"


def test_bespoke_vision_critique_and_dashboard_contact_sheet_route(tmp_path: Path) -> None:
    crit = BespokeVisionCritique(
        passed=True,
        topic_specificity_score=9,
        beat_progression_score=8,
        layout_safezone_score=9,
        aesthetic_polish_score=8,
        average_score=8.5,
        summary="Sharp topic objects.",
    )
    assert crit.passed and crit.average_score == 8.5

    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'dash.db'}",
        dashboard_password="",
    )
    app = create_app(custom_settings=settings)
    client = TestClient(app)
    r = client.get("/api/health")
    assert r.status_code == 200
    r_missing = client.get("/api/videos/nonexistent/contact-sheet")
    assert r_missing.status_code == 404
