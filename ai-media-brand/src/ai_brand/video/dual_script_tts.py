"""Dual-Script Phonetic TTS Pipeline (pure Devanagari TTS + Romanized Hinglish alignment).

Replaces regex-patched Romanized Hinglish TTS with a strict dual-script engine:
- On-screen primary caption: clean Romanized Hinglish (`caption_hinglish`)
- On-screen secondary caption: clean English (`caption_english`)
- Spoken TTS input: 100% pure Devanagari phonetic script (`tts_devanagari`),
  zero Latin letters and zero raw digits, synthesized via pluggable providers:
  - `edge` (default, $0/mo via edge-tts + exact WordBoundary events)
  - `gemini_tts` (google-genai native audio TTS)
  - `sarvam` (clean REST adapter ready for SARVAM_API_KEY)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
import asyncio
import base64
import json
import logging
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import aiohttp.connector
import aiohttp.resolver
import edge_tts
from google import genai
from google.genai import types
import httpx
import numpy as np
from pydantic import BaseModel, Field
import soundfile as sf

from ai_brand.config import Settings
from ai_brand.models import ScriptBeat
from ai_brand.video.bespoke.gemini_client import generate_content_with_backoff

# Ensure aiohttp uses ThreadedResolver on macOS where aiodns can fail on local DNS
aiohttp.resolver.DefaultResolver = aiohttp.resolver.ThreadedResolver
aiohttp.connector.DefaultResolver = aiohttp.resolver.ThreadedResolver

logger = logging.getLogger(__name__)

_LATIN_RE = re.compile(r"[A-Za-z]")
_DIGIT_RE = re.compile(r"[0-9\u0966-\u096f]")


def validate_devanagari_tts(text: str) -> list[str]:
    """Return violations if `tts_devanagari` contains Latin letters, raw digits, or is empty."""
    issues: list[str] = []
    cleaned = (text or "").strip()
    if not cleaned:
        issues.append("tts_devanagari is empty.")
        return issues
    latin_hits = sorted(set(re.findall(r"[A-Za-z]+", cleaned)))
    if latin_hits:
        issues.append(f"Contains stray Latin words: {', '.join(latin_hits[:10])}")
    digit_hits = sorted(set(re.findall(r"[0-9\u0966-\u096f]+", cleaned)))
    if digit_hits:
        issues.append(f"Contains raw digits: {', '.join(digit_hits[:10])}")
    if not re.search(r"[\u0900-\u097f]", cleaned):
        issues.append("Contains no Devanagari characters.")
    return issues


class _DevanagariRepairItem(BaseModel):
    beat_id: int
    tts_devanagari: str


class _DevanagariRepairBatch(BaseModel):
    repaired: list[_DevanagariRepairItem] = Field(default_factory=list)


def ensure_pure_devanagari_beats(
    beats: list[ScriptBeat],
    gemini_api_key: str = "",
    gemini_model: str = "gemini-2.5-flash",
    max_repair_rounds: int = 2,
) -> list[ScriptBeat]:
    """Validate every beat's tts_devanagari; ask Gemini to phonetically repair any violations."""
    current = [b.model_copy(deep=True) for b in beats]
    for _round in range(max_repair_rounds):
        bad: list[tuple[ScriptBeat, list[str]]] = []
        for b in current:
            errs = validate_devanagari_tts(b.tts_devanagari)
            if errs:
                bad.append((b, errs))
        if not bad:
            return current
        if not gemini_api_key.strip():
            details = "; ".join(f"beat {b.beat_id}: {errs}" for b, errs in bad)
            raise ValueError(f"Invalid tts_devanagari (and no GEMINI_API_KEY to repair): {details}")

        payload_items = [
            {
                "beat_id": b.beat_id,
                "caption_hinglish": b.caption_hinglish,
                "broken_tts_devanagari": b.tts_devanagari,
                "errors": errs,
            }
            for b, errs in bad
        ]
        prompt = (
            "Rewrite ONLY the `tts_devanagari` field for each beat below into 100% PURE Devanagari phonetic script "
            "for a Hindi neural TTS voice speaking Hinglish.\n"
            "STRICT RULES:\n"
            "1. ZERO Latin letters (A-Z, a-z). Transliterate every English word, acronym, and variable name phonetically "
            "in Devanagari (e.g. 'O(log n)' -> 'ओ ऑफ़ लॉग एन', 'API' -> 'ए पी आई', 'use' -> 'यूज़', 'wine bottles' -> 'वाइन बॉटल्स', "
            "'binary' -> 'बाइनरी', 'bitmask' -> 'बिटमास्क', 'array' -> 'ऐरे', 'sorted' -> 'सॉर्टेड').\n"
            "2. ZERO raw digits (0-9 or ०-९). Spell out every number in natural Hindi words "
            "(e.g. '1,000' -> 'एक हज़ार', '24' -> 'चौबीस', '10' -> 'दस', '13' -> 'तेरह', '0' -> 'ज़ीरो', '1' -> 'वन').\n"
            "3. Preserve natural conversational Hinglish rhythm and meaning matching `caption_hinglish`.\n\n"
            f"BEATS TO FIX:\n{json.dumps(payload_items, ensure_ascii=False, indent=2)}"
        )
        resp, _model = generate_content_with_backoff(
            api_key=gemini_api_key,
            contents=prompt,
            primary_model=gemini_model,
            config=types.GenerateContentConfig(
                temperature=0.0,
                response_mime_type="application/json",
                response_json_schema=_DevanagariRepairBatch.model_json_schema(),
            ),
        )
        repaired_batch = _DevanagariRepairBatch.model_validate_json(resp.text)
        rep_map = {item.beat_id: item.tts_devanagari.strip() for item in repaired_batch.repaired}
        for i, b in enumerate(current):
            if b.beat_id in rep_map:
                current[i] = b.model_copy(update={"tts_devanagari": rep_map[b.beat_id]})

    remaining = [
        f"beat {b.beat_id}: {validate_devanagari_tts(b.tts_devanagari)}"
        for b in current
        if validate_devanagari_tts(b.tts_devanagari)
    ]
    if remaining:
        raise ValueError(f"tts_devanagari still contains invalid characters after repair: {'; '.join(remaining)}")
    return current


def probe_media_duration(media_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        text=True,
    ).strip()
    return float(out)


class TTSBeatResult(BaseModel):
    mp3_path: str
    duration_sec: float
    word_boundaries: list[dict[str, Any]] = Field(default_factory=list)


class TTSProvider(ABC):
    """Pluggable interface for Hindi/Hinglish phonetic TTS synthesis."""

    name: str

    @abstractmethod
    def synthesize_beat(self, text_devanagari: str, voice: str, out_audio: Path, rate: str = "+4%") -> TTSBeatResult:
        """Synthesize pure Devanagari speech to `out_audio` and return duration + word timings."""


class EdgeTTSProvider(TTSProvider):
    """Default $0/month TTS provider using Microsoft Edge neural voices + exact WordBoundary events."""

    name = "edge"

    async def _run(self, text: str, voice: str, out_mp3: Path, rate: str) -> list[dict[str, Any]]:
        comm = edge_tts.Communicate(text, voice=voice, rate=rate, boundary="WordBoundary")
        audio_bytes = bytearray()
        boundaries: list[dict[str, Any]] = []
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_bytes.extend(chunk["data"])
            elif ctype == "WordBoundary":
                t0 = round(chunk["offset"] / 10_000_000.0, 4)
                dur = round(max(chunk["duration"] / 10_000_000.0, 0.04), 4)
                boundaries.append({"w": str(chunk["text"]), "t0": t0, "t1": round(t0 + dur, 4)})
        out_mp3.parent.mkdir(parents=True, exist_ok=True)
        out_mp3.write_bytes(bytes(audio_bytes))
        return boundaries

    def synthesize_beat(self, text_devanagari: str, voice: str, out_audio: Path, rate: str = "+4%") -> TTSBeatResult:
        last_err: Exception | None = None
        for attempt in range(4):
            try:
                boundaries = asyncio.run(
                    asyncio.wait_for(self._run(text_devanagari, voice, out_audio, rate), timeout=40.0)
                )
                if out_audio.exists() and out_audio.stat().st_size > 500:
                    dur = probe_media_duration(out_audio)
                    return TTSBeatResult(mp3_path=str(out_audio), duration_sec=dur, word_boundaries=boundaries)
            except Exception as exc:
                last_err = exc
                if attempt < 3:
                    import time
                    time.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"edge-tts failed after retries: {last_err}")


class GeminiTTSProvider(TTSProvider):
    """Optional Google Gemini native TTS provider using `google-genai` audio output."""

    name = "gemini_tts"

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash-preview-tts") -> None:
        self.api_key = api_key
        self.model = model

    def synthesize_beat(self, text_devanagari: str, voice: str, out_audio: Path, rate: str = "+4%") -> TTSBeatResult:
        if not self.api_key.strip():
            raise ValueError("GEMINI_API_KEY is required for TTS_PROVIDER=gemini_tts.")
        client = genai.Client(api_key=self.api_key, http_options=types.HttpOptions(timeout=60000))
        gemini_voice = voice if voice in {"Puck", "Charon", "Kore", "Fenrir", "Aoede", "Orus"} else "Orus"
        resp = client.models.generate_content(
            model=self.model,
            contents=f"Read naturally with clear energetic Hinglish cadence:\n{text_devanagari}",
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=gemini_voice)
                    )
                ),
            ),
        )
        inline = resp.candidates[0].content.parts[0].inline_data
        raw = inline.data if isinstance(inline.data, (bytes, bytearray)) else base64.b64decode(inline.data)
        raw_pcm = out_audio.with_suffix(".pcm")
        raw_pcm.write_bytes(raw)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(raw_pcm),
                "-ar", "48000", "-ac", "1", str(out_audio),
            ],
            check=True,
        )
        raw_pcm.unlink(missing_ok=True)
        dur = probe_media_duration(out_audio)
        return TTSBeatResult(mp3_path=str(out_audio), duration_sec=dur, word_boundaries=[])


class SarvamTTSProvider(TTSProvider):
    """Adapter ready for Sarvam AI Bulbul Hindi TTS when SARVAM_API_KEY is configured."""

    name = "sarvam"

    def __init__(self, api_key: str, speaker: str = "abhilash") -> None:
        self.api_key = api_key
        self.speaker = speaker

    def synthesize_beat(self, text_devanagari: str, voice: str, out_audio: Path, rate: str = "+4%") -> TTSBeatResult:
        if not self.api_key.strip():
            raise ValueError(
                "SARVAM_API_KEY is not configured. Set SARVAM_API_KEY or switch TTS_PROVIDER=edge."
            )
        resp = httpx.post(
            "https://api.sarvam.ai/text-to-speech",
            headers={"api-subscription-key": self.api_key, "Content-Type": "application/json"},
            json={
                "inputs": [text_devanagari],
                "target_language_code": "hi-IN",
                "speaker": self.speaker,
                "model": "bulbul:v2",
                "enable_preprocessing": False,
            },
            timeout=30.0,
        )
        resp.raise_for_status()
        audios = resp.json().get("audios") or []
        if not audios:
            raise RuntimeError("Sarvam TTS returned empty audio payload.")
        raw_wav = out_audio.with_suffix(".sarvam.wav")
        raw_wav.write_bytes(base64.b64decode(audios[0]))
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(raw_wav), "-ar", "48000", "-ac", "1", str(out_audio)],
            check=True,
        )
        raw_wav.unlink(missing_ok=True)
        dur = probe_media_duration(out_audio)
        return TTSBeatResult(mp3_path=str(out_audio), duration_sec=dur, word_boundaries=[])


def _elevenlabs_chars_to_boundaries(
    chars: list[str],
    starts: list[float],
    ends: list[float],
) -> list[dict[str, Any]]:
    """Convert ElevenLabs character-level alignment into WordBoundary dicts."""
    boundaries: list[dict[str, Any]] = []
    cur: list[str] = []
    w_start: float | None = None
    w_end: float = 0.0
    for ch, t0, t1 in zip(chars, starts, ends):
        if not ch or ch.isspace():
            if cur and w_start is not None:
                boundaries.append(
                    {"w": "".join(cur), "t0": round(float(w_start), 4), "t1": round(float(w_end), 4)}
                )
                cur = []
                w_start = None
        else:
            if w_start is None:
                w_start = t0
            w_end = max(float(w_start) + 0.02, float(t1))
            cur.append(ch)
    if cur and w_start is not None:
        boundaries.append(
            {"w": "".join(cur), "t0": round(float(w_start), 4), "t1": round(float(w_end), 4)}
        )
    return boundaries


class ElevenLabsQuotaOrAuthError(RuntimeError):
    """Raised when ElevenLabs returns HTTP 401/402/403/429 or key is missing (signals immediate fallback)."""


class ElevenLabsTTSProvider(TTSProvider):
    """ElevenLabs API provider (`eleven_v4` default) with exact `/with-timestamps` word sync."""

    name = "elevenlabs"

    def __init__(
        self,
        api_key: str,
        voice_id: str = "TX3LPaxmHKxFdv7VOQHJ",
        model_id: str = "eleven_v4",
        language_code: str = "",
        fallback_to_edge: bool = True,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.voice_id = (voice_id or "TX3LPaxmHKxFdv7VOQHJ").strip()
        self.model_id = (model_id or "eleven_v4").strip()
        self.language_code = (language_code or "").strip()
        self.fallback_to_edge = fallback_to_edge

    def _resolve_lang(self, fallback_lang: str = "en-IN") -> str:
        if self.language_code:
            return self.language_code
        return "hi" if fallback_lang.lower().startswith("hi") else "en"

    def synthesize_beat(
        self,
        text_devanagari: str,
        voice: str,
        out_audio: Path,
        rate: str = "+2%",
        language_code: str | None = None,
    ) -> TTSBeatResult:
        if not self.api_key:
            raise ElevenLabsQuotaOrAuthError("ELEVENLABS_API_KEY is not configured.")
        vid = (voice or self.voice_id).strip()
        if not vid or vid.endswith("Neural"):
            vid = self.voice_id
        lang = (language_code or self.language_code or "en").strip()

        payload: dict[str, Any] = {
            "text": text_devanagari,
            "model_id": self.model_id,
            "voice_settings": {
                "stability": 0.46,
                "similarity_boost": 0.78,
                "style": 0.34,
                "use_speaker_boost": True,
            },
        }
        if self.model_id in ("eleven_v4", "eleven_v4_turbo", "eleven_v3", "eleven_v3_conversational"):
            payload["language_code"] = lang

        resp = httpx.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps",
            headers={"xi-api-key": self.api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=60.0,
        )
        if resp.status_code in (401, 402, 403, 429):
            raise ElevenLabsQuotaOrAuthError(
                f"ElevenLabs HTTP {resp.status_code}: {resp.text[:240]}"
            )
        if resp.status_code != 200:
            raise RuntimeError(f"ElevenLabs HTTP {resp.status_code}: {resp.text[:240]}")

        data = resp.json()
        audio_b64 = data.get("audio_base64") or ""
        if not audio_b64:
            raise RuntimeError("ElevenLabs returned empty audio_base64 payload.")
        out_audio.parent.mkdir(parents=True, exist_ok=True)
        out_audio.write_bytes(base64.b64decode(audio_b64))

        align = data.get("alignment") or data.get("normalized_alignment") or {}
        boundaries = _elevenlabs_chars_to_boundaries(
            align.get("characters") or [],
            align.get("character_start_times_seconds") or [],
            align.get("character_end_times_seconds") or [],
        )
        dur = probe_media_duration(out_audio)
        return TTSBeatResult(mp3_path=str(out_audio), duration_sec=dur, word_boundaries=boundaries)


def get_tts_provider(settings: Settings) -> TTSProvider:
    """Instantiate configured pluggable TTS provider (default: free edge-tts)."""
    prov = (settings.tts_provider or os.environ.get("TTS_PROVIDER", "edge")).strip().lower()
    if prov in ("edge", "edge-tts", "edge_tts"):
        return EdgeTTSProvider()
    if prov in ("elevenlabs", "eleven", "eleven_labs"):
        api_key = (settings.elevenlabs_api_key or os.environ.get("ELEVENLABS_API_KEY", "")).strip()
        if not api_key and settings.elevenlabs_fallback_to_edge:
            logger.warning("ELEVENLABS_API_KEY is not set; falling back to free edge-tts.")
            return EdgeTTSProvider()
        return ElevenLabsTTSProvider(
            api_key=api_key,
            voice_id=settings.elevenlabs_voice_id or os.environ.get("ELEVENLABS_VOICE_ID", "TX3LPaxmHKxFdv7VOQHJ"),
            model_id=settings.elevenlabs_model_id or os.environ.get("ELEVENLABS_MODEL_ID", "eleven_v4"),
            language_code=settings.elevenlabs_language_code or os.environ.get("ELEVENLABS_LANGUAGE_CODE", ""),
            fallback_to_edge=settings.elevenlabs_fallback_to_edge,
        )
    if prov in ("gemini", "gemini_tts"):
        return GeminiTTSProvider(api_key=settings.gemini_api_key)
    if prov == "sarvam":
        return SarvamTTSProvider(api_key=settings.sarvam_api_key)
    raise ValueError(
        f"Unsupported TTS_PROVIDER '{prov}'. Expected edge, elevenlabs, gemini_tts, or sarvam."
    )


def _map_words_onto_span(
    words: list[str],
    start_s: float,
    end_s: float,
    anchor_boundaries: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Distribute exact WordBoundary timing anchors proportionally across display words."""
    if not words:
        return []
    span = max(end_s - start_s, 0.2)

    # If we have exact WordBoundary count matching closely, align cumulatively via progress fractions
    if anchor_boundaries and len(anchor_boundaries) >= 2:
        b_start = anchor_boundaries[0]["t0"]
        b_end = max(anchor_boundaries[-1]["t1"], b_start + 0.1)
        b_span = b_end - b_start
        # Normalized word start/end fractions from real Devanagari speech cadence
        norm_anchors = [
            (
                max(0.0, min(1.0, (b["t0"] - b_start) / b_span)),
                max(0.0, min(1.0, (b["t1"] - b_start) / b_span)),
            )
            for b in anchor_boundaries
        ]
        m = len(norm_anchors)
        n = len(words)
        out: list[dict[str, Any]] = []
        for i, w in enumerate(words):
            lo_idx = min(m - 1, int(i * m / n))
            hi_idx = min(m - 1, max(lo_idx, int(((i + 1) * m) / n) - 1))
            f0 = norm_anchors[lo_idx][0] if i > 0 else 0.0
            f1 = norm_anchors[hi_idx][1] if i < n - 1 else 1.0
            if f1 <= f0:
                f1 = min(1.0, f0 + (1.0 / max(n, 1)))
            out.append(
                {
                    "word": w,
                    "start_s": round(start_s + span * f0, 3),
                    "end_s": round(start_s + span * f1, 3),
                }
            )
        return out

    # Fallback: character-weight proportional distribution strictly inside [start_s, end_s]
    weights = [max(len(w.strip(".,?!—–'():;\"")), 2) for w in words]
    tot = float(sum(weights)) or 1.0
    cur = start_s
    out = []
    for w, wt in zip(words, weights):
        dur = span * (wt / tot)
        out.append({"word": w, "start_s": round(cur, 3), "end_s": round(cur + dur, 3)})
        cur += dur
    return out


def align_dual_script_timings(
    beats: list[ScriptBeat],
    beat_timings: list[tuple[float, float, list[dict[str, Any]]]],
    primary_lang: str = "en-IN",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build synchronized beats.json and words.json records with zero cross-beat drift.

    When `primary_lang` starts with `en` (default Indian English), `anchor_boundaries`
    align 1:1 onto `caption_english` (upper primary caption) and proportionally onto
    `caption_hinglish` (smaller lower subtitle). In `hi` mode, anchors align onto
    `caption_hinglish`.
    """
    aligned_beats: list[dict[str, Any]] = []
    all_words: list[dict[str, Any]] = []
    en_primary = primary_lang.lower().startswith("en")

    for beat, (start_s, end_s, raw_bounds) in zip(beats, beat_timings):
        h_words = beat.caption_hinglish.split()
        e_words = beat.caption_english.split()
        if en_primary:
            w_english = _map_words_onto_span(e_words, start_s, end_s, raw_bounds)
            w_hinglish = _map_words_onto_span(h_words, start_s, end_s, None)
            primary_word_list = w_english
        else:
            w_hinglish = _map_words_onto_span(h_words, start_s, end_s, raw_bounds)
            w_english = _map_words_onto_span(e_words, start_s, end_s, None)
            primary_word_list = w_hinglish

        aligned_beats.append(
            {
                "beat_id": beat.beat_id,
                "start_s": round(start_s, 3),
                "end_s": round(end_s, 3),
                "duration_s": round(end_s - start_s, 3),
                "caption_english": beat.caption_english,
                "caption_hinglish": beat.caption_hinglish,
                "tts_devanagari": beat.tts_devanagari,
                "visual_cue": beat.visual_cue,
                "keywords": beat.keywords,
                "primary_lang": primary_lang,
                "words": primary_word_list,
                "en_words": w_english,
                "hi_words": w_hinglish,
            }
        )
        for item in primary_word_list:
            all_words.append(
                {
                    "beat_id": beat.beat_id,
                    "w": item["word"],
                    "start_s": item["start_s"],
                    "end_s": item["end_s"],
                }
            )

    return aligned_beats, all_words


def _build_transition_sfx_track(
    aligned_beats: list[dict[str, Any]],
    total_dur: float,
    sfx_dir: Path,
    out_wav: Path,
) -> Path:
    events: list[tuple[float, Path]] = []
    candidates = {
        "hook": sfx_dir / "hero_word.wav",
        "cut": sfx_dir / "scene_cut.wav",
        "tick": sfx_dir / "node_on.wav",
        "end": sfx_dir / "good.wav",
    }
    for i, b in enumerate(aligned_beats):
        t0 = float(b["start_s"])
        if i == 0 and candidates["hook"].exists():
            events.append((t0, candidates["hook"]))
        elif i == len(aligned_beats) - 1 and candidates["end"].exists():
            events.append((t0, candidates["end"]))
        elif i % 2 == 1 and candidates["cut"].exists():
            events.append((t0, candidates["cut"]))
        elif candidates["tick"].exists():
            events.append((t0, candidates["tick"]))

    if not events:
        sr = 48000
        sf.write(str(out_wav), np.zeros(int(sr * max(1.0, total_dur)), dtype=np.float32), sr)
        return out_wav

    ins: list[str] = []
    flt: list[str] = []
    for i, (t, path) in enumerate(events):
        ins += ["-i", str(path)]
        ms = max(0, int(t * 1000))
        flt.append(f"[{i}:a]adelay={ms}|{ms}[a{i}]")
    mix = (
        "".join(f"[a{i}]" for i in range(len(events)))
        + f"amix=inputs={len(events)}:normalize=0,apad=whole_dur={total_dur:.3f}[o]"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", ";".join(flt) + ";" + mix, "-map", "[o]", "-ar", "48000", str(out_wav)],
        check=True,
    )
    return out_wav


def synthesize_dual_script_audio(
    settings: Settings,
    beats: list[ScriptBeat],
    work_dir: Path,
    lead_in_sec: float = 0.25,
    inter_beat_gap_sec: float = 0.08,
    tail_pad_sec: float = 0.9,
) -> dict[str, Any]:
    """Validate pure Devanagari, synthesize per-beat audio, align Hinglish words, and master audio.

    Returns dict with paths to `voice_wav`, `sfx_wav`, `master_wav`, `beats_json`, `words_json`,
    plus `duration_sec`, `aligned_beats`, and `words`.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    voice_dir = work_dir / "tts_beats"
    voice_dir.mkdir(parents=True, exist_ok=True)

    # 1. Choose Indian English (default) or legacy Hindi Devanagari mode
    tts_lang = (settings.tts_language or os.environ.get("TTS_LANGUAGE", "en-IN")).strip()
    is_english = tts_lang.lower().startswith("en")
    if is_english:
        clean_beats = [b.model_copy(deep=True) for b in beats]
        voice = settings.tts_en_in_voice or settings.tts_default_voice or "en-IN-PrabhatNeural"
        rate = settings.tts_rate or "+2%"
    else:
        clean_beats = ensure_pure_devanagari_beats(
            beats=beats,
            gemini_api_key=settings.gemini_api_key,
            gemini_model=settings.gemini_model,
        )
        voice = settings.tts_hindi_voice or "hi-IN-MadhurNeural"
        rate = settings.tts_rate or "+4%"

    provider = get_tts_provider(settings)
    fallback_edge = EdgeTTSProvider()
    edge_voice = (
        settings.tts_en_in_voice or settings.tts_default_voice or "en-IN-PrabhatNeural"
        if is_english
        else settings.tts_hindi_voice or "hi-IN-MadhurNeural"
    )
    elevenlabs_lang = (
        settings.elevenlabs_language_code
        or os.environ.get("ELEVENLABS_LANGUAGE_CODE", "")
        or ("en" if is_english else "hi")
    )
    active_provider_name = provider.name
    active_voice_label = (
        f"elevenlabs:{provider.voice_id} ({provider.model_id})"
        if isinstance(provider, ElevenLabsTTSProvider)
        else voice
    )
    elevenlabs_exhausted = False

    # 2. Prepare exact silence WAVs
    lead_wav = voice_dir / "lead.wav"
    gap_wav = voice_dir / "gap.wav"
    tail_wav = voice_dir / "tail.wav"
    for p, dur in ((lead_wav, lead_in_sec), (gap_wav, inter_beat_gap_sec), (tail_wav, tail_pad_sec)):
        sf.write(str(p), np.zeros(int(48000 * dur), dtype=np.float32), 48000, subtype="PCM_16")

    # 3. Synthesize each beat (with automatic zero-downtime fallback to edge-tts on quota/API errors)
    concat_parts: list[Path] = [lead_wav]
    beat_timings: list[tuple[float, float, list[dict[str, Any]]]] = []
    cursor = lead_in_sec

    for beat in clean_beats:
        raw_mp3 = voice_dir / f"beat_{beat.beat_id:02d}.mp3"
        if isinstance(provider, ElevenLabsTTSProvider) and not elevenlabs_exhausted:
            # ElevenLabs v4 pronounces Romanized Hinglish + native English cleanly!
            el_text = (beat.caption_english if is_english else beat.caption_hinglish).strip()
            try:
                tts_res = provider.synthesize_beat(
                    el_text,
                    voice=provider.voice_id,
                    out_audio=raw_mp3,
                    rate=rate,
                    language_code=elevenlabs_lang,
                )
            except ElevenLabsQuotaOrAuthError as exc:
                if not settings.elevenlabs_fallback_to_edge:
                    raise
                logger.warning("ElevenLabs unavailable/quota hit (%s). Switching remaining beats to edge-tts.", exc)
                elevenlabs_exhausted = True
                active_provider_name = "edge_fallback"
                active_voice_label = f"{edge_voice} (elevenlabs fallback)"
                fallback_text = beat.caption_english.strip() if is_english else beat.tts_devanagari.strip()
                tts_res = fallback_edge.synthesize_beat(fallback_text, voice=edge_voice, out_audio=raw_mp3, rate=rate)
            except Exception as exc:
                if not settings.elevenlabs_fallback_to_edge:
                    raise
                logger.warning("ElevenLabs failed on beat %s (%s); falling back to edge-tts for this beat.", beat.beat_id, exc)
                fallback_text = beat.caption_english.strip() if is_english else beat.tts_devanagari.strip()
                tts_res = fallback_edge.synthesize_beat(fallback_text, voice=edge_voice, out_audio=raw_mp3, rate=rate)
        elif isinstance(provider, ElevenLabsTTSProvider) and elevenlabs_exhausted:
            fallback_text = beat.caption_english.strip() if is_english else beat.tts_devanagari.strip()
            tts_res = fallback_edge.synthesize_beat(fallback_text, voice=edge_voice, out_audio=raw_mp3, rate=rate)
        else:
            spoken_text = beat.caption_english.strip() if is_english else beat.tts_devanagari.strip()
            tts_res = provider.synthesize_beat(spoken_text, voice=voice, out_audio=raw_mp3, rate=rate)

        trimmed_wav = voice_dir / f"beat_{beat.beat_id:02d}.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error", "-i", str(raw_mp3),
                "-af",
                "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.02:"
                "stop_periods=-1:stop_duration=0.20:stop_threshold=-40dB:stop_silence=0.10,"
                "areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.04,areverse",
                "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(trimmed_wav),
            ],
            check=True,
        )
        dur = probe_media_duration(trimmed_wav)
        if dur < 0.15:
            # Safety fallback if silenceremove clipped an ultra-short beat
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(raw_mp3), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(trimmed_wav)],
                check=True,
            )
            dur = probe_media_duration(trimmed_wav)

        beat_timings.append((cursor, cursor + dur, tts_res.word_boundaries))
        concat_parts.append(trimmed_wav)
        concat_parts.append(gap_wav)
        cursor += dur + inter_beat_gap_sec

    concat_parts.append(tail_wav)
    list_txt = voice_dir / "concat.txt"
    with list_txt.open("w", encoding="utf-8") as f:
        for p in concat_parts:
            f.write(f"file '{p.resolve()}'\n")

    voice_wav = work_dir / "voice.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(list_txt), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(voice_wav)],
        check=True,
    )
    total_dur = round(probe_media_duration(voice_wav), 3)

    # 4. Align exact WordBoundary timings onto upper English + lower Hinglish captions
    aligned_beats, aligned_words = align_dual_script_timings(clean_beats, beat_timings, primary_lang=tts_lang)

    beats_json = work_dir / "beats.json"
    words_json = work_dir / "words.json"
    beats_json.write_text(
        json.dumps(
            {
                "duration_sec": total_dur,
                "voice": active_voice_label,
                "language": tts_lang,
                "provider": active_provider_name,
                "beats": aligned_beats,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    words_json.write_text(
        json.dumps({"duration_sec": total_dur, "words": aligned_words}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 5. Mix ducked BGM + beat-transition SFX + broadcast loudness mastering (-15 LUFS, <= -1.5 dBTP)
    assets_dir = settings.project_root / "assets" / "autopilot"
    music_bed = assets_dir / "music_bed.wav"
    sfx_wav = _build_transition_sfx_track(aligned_beats, total_dur, assets_dir / "sfx", work_dir / "sfx.wav")
    master_wav = work_dir / "master_audio.wav"
    fade_out_st = max(0.0, total_dur - 1.2)

    if music_bed.exists():
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(voice_wav),
                "-stream_loop", "-1", "-i", str(music_bed),
                "-i", str(sfx_wav),
                "-filter_complex",
                f"[0:a]aresample=48000,asplit=2[vo_sc][vo_mix];"
                f"[1:a]aresample=48000,volume=0.14[bg];"
                f"[2:a]aresample=48000,volume=0.22[sx];"
                f"[bg][vo_sc]sidechaincompress=threshold=0.04:ratio=7:attack=25:release=280[duck];"
                f"[vo_mix][duck][sx]amix=inputs=3:duration=first:normalize=0,"
                f"afade=t=out:st={fade_out_st:.2f}:d=1.0,"
                f"loudnorm=I=-14.6:TP=-1.7:LRA=7,alimiter=limit=0.80:level=disabled:attack=3:release=40[aout]",
                "-map", "[aout]", "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(master_wav),
            ],
            check=True,
        )
    else:
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(voice_wav),
                "-i", str(sfx_wav),
                "-filter_complex",
                f"[0:a][1:a]amix=inputs=2:duration=first:normalize=0,"
                f"afade=t=out:st={fade_out_st:.2f}:d=1.0,"
                f"loudnorm=I=-14.6:TP=-1.7:LRA=7,alimiter=limit=0.80:level=disabled:attack=3:release=40[aout]",
                "-map", "[aout]", "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(master_wav),
            ],
            check=True,
        )

    return {
        "voice_wav": voice_wav,
        "sfx_wav": sfx_wav,
        "master_wav": master_wav,
        "beats_json": beats_json,
        "words_json": words_json,
        "duration_sec": total_dur,
        "aligned_beats": aligned_beats,
        "words": aligned_words,
        "clean_beats": clean_beats,
    }
