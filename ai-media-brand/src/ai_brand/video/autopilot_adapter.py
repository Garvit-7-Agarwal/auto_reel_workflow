"""Adapter connecting ai-media-brand 24/7 pipeline to Remotion's AutopilotReel composition."""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import edge_tts
import numpy as np
import soundfile as sf

from ai_brand.config import Settings
from ai_brand.models import VerifiedTopic, VideoScriptRecord

AUTOPILOT_VOICE = "hi-IN-MadhurNeural"
AUTOPILOT_RATE = "+4%"


def _probe_dur(media_path: Path) -> float:
    return float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(media_path),
            ],
            text=True,
        ).strip()
    )


_HINGLISH_TTS_PHONETICS: tuple[tuple[str, str], ...] = (
    # Colliding words that hi-IN-MadhurNeural otherwise misreads as Hindi (e.g. "use" -> "उसे")
    (r"\buse\b", "यूज़"),
    (r"\bused\b", "यूज़्ड"),
    (r"\busing\b", "यूज़िंग"),
    (r"\busers\b", "यूज़र्स"),
    (r"\buser\b", "यूज़र"),
    (r"\bcases\b", "केसेस"),
    (r"\bcase\b", "केस"),
    (r"\bbase\b", "बेस"),
    (r"\brate\b", "रेट"),
    (r"\bcode\b", "कोड"),
    (r"\bdata\b", "डेटा"),
    (r"\btime\b", "टाइम"),
    (r"\bname\b", "नेम"),
    (r"\bsame\b", "सेम"),
    (r"\bscale\b", "स्केल"),
    (r"\bscalable\b", "स्केलेबल"),
    (r"\bload\b", "लोड"),
    (r"\bnodes\b", "नोड्स"),
    (r"\bnode\b", "नोड"),
    (r"\bpath\b", "पाथ"),
    (r"\bmode\b", "मोड"),
    (r"\bline\b", "लाइन"),
    (r"\brule\b", "रूल"),
    (r"\bsize\b", "साइज़"),
    (r"\btype\b", "टाइप"),
    (r"\bflow\b", "फ़्लो"),
    (r"\bhash\b", "हैश"),
    (r"\bhashing\b", "हैशिंग"),
    (r"\bcache\b", "कैश"),
    (r"\bcaching\b", "कैशिंग"),
    (r"\bqueue\b", "क्यू"),
    (r"\bstack\b", "स्टैक"),
    (r"\bheap\b", "हीप"),
    (r"\bkeys\b", "कीज़"),
    (r"\bkey\b", "की"),
    (r"\bstate\b", "स्टेट"),
    (r"\bspace\b", "स्पेस"),
    (r"\bstore\b", "स्टोर"),
    (r"\bnotes\b", "नोट्स"),
    (r"\bnote\b", "नोट"),
    (r"\bsave\b", "सेव"),
    (r"\bshare\b", "शेयर"),
    (r"\btrade-offs\b", "ट्रेड ऑफ़्स"),
    (r"\btrade-off\b", "ट्रेड ऑफ़"),
    (r"\bvs\.?\b", "वर्सेस"),
    # Tech acronyms so TTS spells them crisply
    (r"\bAPIs\b", "ए पी आईज़"),
    (r"\bAPI\b", "ए पी आई"),
    (r"\bAI\b", "ए आई"),
    (r"\bSQL\b", "एस क्यू एल"),
    (r"\bDBMS\b", "डी बी एम एस"),
    (r"\bOOPs?\b", "ऊप्स"),
    (r"\bBFS\b", "बी एफ़ एस"),
    (r"\bDFS\b", "डी एफ़ एस"),
    (r"\bDP\b", "डी पी"),
    (r"\bRAG\b", "रैग"),
    (r"\bLLMs\b", "एल एल एम्ज़"),
    (r"\bLLM\b", "एल एल एम"),
    (r"\bHLD\b", "एच एल डी"),
    (r"\bLLD\b", "एल एल डी"),
    (r"\bCDN\b", "सी डी एन"),
    (r"\bTCP\b", "टी सी पी"),
    (r"\bHTTP\b", "एच टी टी पी"),
    (r"\bREST\b", "रेस्ट"),
    (r"\bgRPC\b", "जी आर पी सी"),
    (r"\bJWT\b", "जे डब्ल्यू टी"),
)


def _fix_hinglish_tts_pronunciation(text: str, voice_name: str) -> str:
    """Convert colliding English words to phonetic Devanagari for Hindi TTS voices only."""
    if not voice_name.lower().startswith("hi-"):
        return text
    out = text
    for pattern, repl in _HINGLISH_TTS_PHONETICS:
        out = re.sub(pattern, repl, out, flags=re.IGNORECASE if repl in ("यूज़", "यूज़्ड", "यूज़िंग", "यूज़र", "यूज़र्स", "केस", "केसेस", "बेस", "रेट", "कोड", "डेटा", "टाइम", "नेम", "सेम", "स्केल", "स्केलेबल", "लोड", "नोड", "नोड्स", "पाथ", "मोड", "लाइन", "रूल", "साइज़", "टाइप", "फ़्लो", "हैश", "हैशिंग", "कैश", "कैशिंग", "क्यू", "स्टैक", "हीप", "की", "कीज़", "स्टेट", "स्पेस", "स्टोर", "नोट", "नोट्स", "सेव", "शेयर", "ट्रेड ऑफ़", "ट्रेड ऑफ़्स", "वर्सेस") else 0)
    return out


async def _synth_tts_with_retry(text: str, voice: str, out_mp3: Path, rate: str = AUTOPILOT_RATE) -> None:
    spoken_text = _fix_hinglish_tts_pronunciation(text, voice)
    last_err: Exception | None = None
    for attempt in range(5):
        try:
            await edge_tts.Communicate(spoken_text, voice, rate=rate).save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 800:
                return
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(1.5 * (attempt + 1))
    if last_err:
        raise last_err


def _split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"(?<=[.!?।])\s+", text.strip()) if p.strip()]
    return parts or [text.strip()]


def _weight_words(words: list[str], start_s: float, end_s: float) -> list[dict[str, Any]]:
    span = max(end_s - start_s, 0.2)
    weights = [max(len(w.strip(".,?!—–'():")), 2) for w in words]
    tot = float(sum(weights))
    cur = start_s
    out: list[dict[str, Any]] = []
    for w, wt in zip(words, weights):
        dur = span * (wt / tot)
        out.append({"word": w, "start_s": round(cur, 3), "end_s": round(cur + dur, 3)})
        cur += dur
    return out


def _build_phrases_from_chunks(chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    phrases: list[dict[str, Any]] = []
    for ch in chunks:
        words = ch["caption"].split()
        if not words:
            continue
        # Group into crisp <= 6-word mobile phrases
        max_w = 6
        groups = [words[i : i + max_w] for i in range(0, len(words), max_w)]
        span = max(ch["end_s"] - ch["start_s"], 0.25)
        total_chars = float(sum(len(" ".join(g)) for g in groups)) or 1.0
        cur_t = ch["start_s"]
        for gi, g in enumerate(groups):
            gdur = span * (len(" ".join(g)) / total_chars)
            gs = round(cur_t, 3)
            ge = round(ch["end_s"] if gi == len(groups) - 1 else cur_t + gdur, 3)
            cur_t = ge
            text = " ".join(g)
            w_timings = _weight_words(g, gs, ge)
            en_text = (ch.get("english") or text).strip()
            en_words = _weight_words(en_text.split(), gs, ge)
            phrases.append(
                {
                    "id": f"{ch['id']}_p{gi + 1}",
                    "chunk_id": ch["id"],
                    "hinglish": text,
                    "english": en_text,
                    "keywords": ch.get("keywords", []),
                    "start_s": gs,
                    "end_s": ge,
                    "words": w_timings,
                    "en_words": en_words,
                }
            )
    return phrases


def _build_sfx_wav(manifest: dict[str, Any], assets_dir: Path, out_wav: Path) -> Path:
    sfx_dir = assets_dir / "sfx"
    chunk_t = {c["id"]: c["start_s"] for b in manifest["beats"] for c in b["chunks"]}
    events: list[tuple[float, str]] = []
    for b in manifest["beats"]:
        for s in b["scenes"]:
            t0 = chunk_t.get(s["at_chunk"], 0.0)
            sfx_name = "hero_word" if s["type"] == "hero_word" else "scene_cut"
            if (sfx_dir / f"{sfx_name}.wav").exists():
                events.append((t0, sfx_name))
            for cue in s.get("cues", []):
                cname = cue.get("sfx") or "tag_in"
                if (sfx_dir / f"{cname}.wav").exists():
                    at = cue.get("at", s["at_chunk"])
                    t = chunk_t.get(at, t0)
                    events.append((t, cname))
    if not events:
        # Silent fallback track
        sr = 48000
        dur = max(1.0, float(manifest["meta"]["target_duration_s"]))
        sf.write(str(out_wav), np.zeros(int(sr * dur), dtype=np.float32), sr)
        return out_wav

    ins: list[str] = []
    flt: list[str] = []
    for i, (t, name) in enumerate(events):
        ins += ["-i", str(sfx_dir / f"{name}.wav")]
        ms = max(0, int(t * 1000))
        flt.append(f"[{i}:a]adelay={ms}|{ms}[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(events))) + (
        f"amix=inputs={len(events)}:normalize=0,apad=whole_dur={manifest['meta']['target_duration_s']}[o]"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", ";".join(flt) + ";" + mix, "-map", "[o]", "-ar", "48000", str(out_wav)],
        check=True,
    )
    return out_wav


def _pick_keywords(text: str) -> list[str]:
    candidates = re.findall(r"\b(?:[A-Z][A-Za-z0-9+_-]{2,}|O\([^)]+\)|\d+%|\d+×)\b", text)
    seen: list[str] = []
    for c in candidates:
        if c not in seen and c.lower() not in {"the", "this", "that", "when", "what", "with", "from"}:
            seen.append(c)
    return seen[:4]


def _extract_short_headline(sentence: str, max_words: int = 5) -> str:
    clean = re.sub(r"[—–]+", " ", sentence).strip(" .,!?")
    words = clean.split()
    return " ".join(words[:max_words])


def _choose_scene_for_sentence(
    text: str,
    idx: int,
    total_chunks: int,
    topic_title: str,
    prev_type: str,
    used_counts: dict[str, int],
) -> tuple[str, dict[str, Any], str, str, str]:
    """Pick a UNIQUE, content-matched Remotion scene, palette, pill text, and tone for ONE spoken sentence."""
    low = text.lower()
    is_first = idx == 0
    is_last = idx == total_chunks - 1
    kws = _pick_keywords(text)

    # 1. Explicit semantic match from what the speaker is ACTUALLY saying
    if is_last or any(w in low for w in ("comment", "drop it", "link in", "bio", "follow", "save this", "which question", "hardest")):
        q_text = text.strip() if "?" in text else f"Comment your answer on {topic_title.split(':')[0][:42]}!"
        return (
            "comment_cta",
            {"question": q_text[:95], "next_ep": "SAVE FOR INTERVIEW PREP"},
            "indigo",
            "YOUR TURN · COMMENT",
            "turn",
        )

    if any(w in low for w in ("flashcard", "anki", "spaced repetition", "memorize", "revise", "revision", "notes", "cheat sheet")):
        cards = kws[:3] if len(kws) >= 2 else ["Core Trade-offs", "Spaced Repetition", "Interview Recall"]
        return (
            "flashcard_deck",
            {"label": "MEMORY CARDS", "cards": cards},
            "amber",
            "REMEMBER · FLASHCARDS",
            "analogy",
        )

    if any(w in low for w in ("versus", " vs ", "trade-off", "tradeoff", "difference between", "compare", "latency", "throughput")):
        if "latency" in low and "throughput" in low:
            left, right = "LATENCY", "THROUGHPUT"
        elif " vs " in low or "versus" in low:
            m = re.search(r"([A-Za-z0-9+_-]+)\s+(?:vs\.?|versus)\s+([A-Za-z0-9+_-]+)", text, re.I)
            left, right = (m.group(1).upper(), m.group(2).upper()) if m else ("OPTION A", "OPTION B")
        else:
            left, right = (kws[0].upper(), kws[1].upper()) if len(kws) >= 2 else ("SPEED", "SCALE")
        return (
            "split_tradeoff",
            {"label": "KEY TRADE-OFF", "left": left[:14], "right": right[:14], "caption": _extract_short_headline(text, 9)},
            "mint",
            "TRADE-OFF · COMPARE",
            "solution",
        )

    if any(w in low for w in ("diagram", "architecture", "large-scale", "scalable", "load balanc", "pipeline", "request", "distributed", "microservice")):
        nodes = (
            ["Client", "Load Balancer", "API Servers", "Cache + DB"]
            if "load" in low or "scale" in low or "large" in low
            else ["Input", "Processing", "Storage", "Response"]
        )
        return (
            "flow_diagram",
            {"label": "SYSTEM ARCHITECTURE", "nodes": nodes},
            "mint",
            "ARCHITECTURE · FLOW",
            "solution",
        )

    if "hash" in low and "ring" in low:
        return (
            "hash_ring",
            {"label": "CONSISTENT HASH RING"},
            "mint",
            "HASH RING",
            "solution",
        )

    if any(w in low for w in ("code", "python", "java", "sql", "git", "algorithm", "array", "tree", "graph", "dynamic programming", "binary search", "function", "query", "fork", "repo")):
        headline = _extract_short_headline(text, 6)
        return (
            "terminal_code",
            {
                "title": "IMPLEMENTATION.TS",
                "lines": [
                    f"// {headline}",
                    f"const concept = '{(kws[0] if kws else 'optimal')}';",
                    "function solve(input) {",
                    "  return optimize(input);",
                    "}",
                ],
                "badge": "CLEAN · OPTIMAL · INTERVIEW READY",
            },
            "mint",
            "CODE · PATTERN",
            "solution",
        )

    if any(w in low for w in ("organize", "roadmap", "step", "break down", "breaks down", "structured", "plan", "prep", "framework", "guide", "sample solution", "deep dive")):
        if prev_type != "checklist_reveal" and used_counts.get("checklist_reveal", 0) <= used_counts.get("roadmap_steps", 0):
            items = [x.strip(" .,")[:32] for x in re.split(r",|and\b", text) if len(x.strip()) > 3][:4]
            if len(items) < 3:
                items = ["Core concepts", "Sample diagrams", "Real trade-offs", "Interview practice"]
            return (
                "checklist_reveal",
                {"label": "STRUCTURED BREAKDOWN", "items": items},
                "mint",
                "CHECKLIST · PREP",
                "solution",
            )
        return (
            "roadmap_steps",
            {"label": "PREP ROADMAP", "steps": ["Understand Concept", "Draw Architecture", "Explain Trade-offs", "Practice Questions"]},
            "amber",
            "STEP BY STEP",
            "analogy",
        )

    if any(w in low for w in ("lose", "fail", "wrong", "mistake", "guessing", "scatter", "stop ", "don't", "crash", "slow", "trap", "overload", "problem")):
        if prev_type != "comparison_cards":
            return (
                "comparison_cards",
                {
                    "bad": {"title": "Common Mistake", "body": _extract_short_headline(text, 8)},
                    "good": {"title": "Better Approach", "body": "Structured reasoning & clear trade-offs."},
                    "secondIsBad": False,
                },
                "red",
                "AVOID THIS TRAP",
                "problem",
            )
        return (
            "stat_bars",
            {
                "label": "INTERVIEW IMPACT",
                "bars": [
                    {"label": "GUESSING", "pct": 28, "color": "#F06048"},
                    {"label": "STRUCTURED ANSWER", "pct": 85, "color": "#48E0B0"},
                ],
            },
            "red",
            "WHY IT MATTERS",
            "problem",
        )

    # 2. Opening hook variety (when not already matched semantically above)
    if is_first:
        m_pct = re.search(r"(\d+)%", text)
        if m_pct:
            return (
                "hook_number",
                {"from": 0, "to": int(m_pct.group(1)), "suffix": "%", "count_s": 1.1, "label": _extract_short_headline(text, 7).upper()},
                "red",
                "INTERVIEW TRAP",
                "problem",
            )
        return (
            "quote_spotlight",
            {"kicker": "INTERVIEW REALITY", "text": _extract_short_headline(text, 7)},
            "red",
            "HOOK · PAY ATTENTION",
            "problem",
        )

    # 3. Dynamic fallback pool — NEVER repeats the previous scene type!
    fallback_pool = [
        ("quote_spotlight", {"kicker": "KEY INSIGHT", "text": _extract_short_headline(text, 7)}, "mint", "KEY INSIGHT", "solution"),
        ("keyword_chips", {"title": "CONCEPTS TO KNOW", "keywords": (kws[:4] if kws else [_extract_short_headline(text, 3)])}, "amber", "CONCEPTS", "analogy"),
        ("stat_bars", {"label": "LEARNING EFFICIENCY", "bars": [{"label": "RANDOM PREP", "pct": 30, "color": "#F06048"}, {"label": "FOCUSED PREP", "pct": 84, "color": "#48E0B0"}]}, "mint", "IMPACT", "solution"),
        ("hero_word", {"word": (kws[0].upper() if kws else _extract_short_headline(text, 2).upper())[:14], "sub": _extract_short_headline(text, 7), "size": 124}, "amber", "SPOTLIGHT", "analogy"),
        ("analogy_illustration", {"title": "MENTAL MODEL", "subtitle": _extract_short_headline(text, 8)}, "amber", "ANALOGY", "analogy"),
    ]
    candidates = [x for x in fallback_pool if x[0] != prev_type]
    candidates.sort(key=lambda x: used_counts.get(x[0], 0))
    return candidates[0]


def build_autopilot_manifest_and_audio(
    settings: Settings,
    topic: VerifiedTopic,
    script: VideoScriptRecord,
    work_dir: Path,
    episode_num: int = 1,
) -> tuple[dict[str, Any], Path, Path, Path, float]:
    """Synthesize tightened voiceover, build 1-scene-per-sentence AutopilotReel manifest, and mix SFX."""
    assets_dir = settings.project_root / "assets" / "autopilot"
    vdir = work_dir / "autopilot_voice"
    vdir.mkdir(parents=True, exist_ok=True)

    bilingual_lines = getattr(script.payload, "bilingual_lines", None) or []
    use_bilingual = len(bilingual_lines) >= 4
    voice_name = (
        AUTOPILOT_VOICE
        if use_bilingual
        else (script.payload.voice_name or os.environ.get("AUTOPILOT_VOICE", AUTOPILOT_VOICE))
    )
    if use_bilingual:
        spoken_items = [
            {
                "tts": bl.tts_hindi.strip(),
                "caption": bl.hinglish.strip(),
                "english": bl.english.strip(),
                "keywords": list(bl.keywords) or _pick_keywords(bl.hinglish),
            }
            for bl in bilingual_lines
            if bl.tts_hindi.strip() and bl.hinglish.strip()
        ]
    else:
        sentences = _split_sentences(script.payload.narration)
        spoken_items = [
            {"tts": s, "caption": s, "english": s, "keywords": _pick_keywords(s)}
            for s in sentences
        ]

    # 1. Per-sentence TTS + internal silence compression + snappy pacing
    gap_mono = vdir / "gap60ms_mono.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(assets_dir / "gap60ms.wav"), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(gap_mono)],
        check=True,
    )

    chunks: list[dict[str, Any]] = []
    wav_clips: list[Path] = []
    t = 0.0
    for idx, item in enumerate(spoken_items):
        cid = f"c{idx + 1}"
        mp3 = vdir / f"{cid}.mp3"
        if not (mp3.exists() and mp3.stat().st_size > 800):
            asyncio.run(_synth_tts_with_retry(item["tts"], voice_name, mp3))
            asyncio.run(asyncio.sleep(0.35))
        wp = vdir / f"{cid}.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error", "-i", str(mp3),
                "-af",
                "silenceremove=start_periods=1:start_threshold=-40dB:start_silence=0.03:"
                "stop_periods=-1:stop_duration=0.18:stop_threshold=-38dB:stop_silence=0.12,"
                "areverse,silenceremove=start_periods=1:start_threshold=-40dB:start_silence=0.05,areverse,"
                "atempo=1.12",
                "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(wp),
            ],
            check=True,
        )
        dur = _probe_dur(wp)
        chunks.append(
            {
                "id": cid,
                "tts": item["tts"],
                "caption": item["caption"],
                "english": item["english"],
                "keywords": item["keywords"],
                "start_s": round(t, 3),
                "end_s": round(t + dur, 3),
            }
        )
        wav_clips.append(wp)
        t += dur + 0.06

    list_txt = vdir / "list.txt"
    with list_txt.open("w", encoding="utf-8") as f:
        for wp in wav_clips:
            f.write(f"file '{wp.resolve()}'\n")
            f.write(f"file '{gap_mono.resolve()}'\n")

    voice_wav = work_dir / "voice.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(list_txt), "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(voice_wav)],
        check=True,
    )
    total_dur = round(_probe_dur(voice_wav) + 0.85, 2)

    # 2. ONE unique, content-matched visual scene PER spoken sentence (zero repetitive template!)
    cat_label = topic.category.value.replace("_", " ").upper()
    kw_list: list[str] = []
    for ch in chunks:
        for k in ch["keywords"]:
            if k not in kw_list:
                kw_list.append(k)
    kw_list = kw_list[:5] or [topic.title.split(":")[0][:22]]

    phase_names = ["hook", "naive", "analogy", "mechanism", "formula", "keywords", "cta"]
    beats: list[dict[str, Any]] = []
    prev_type = ""
    used_counts: dict[str, int] = {}

    for idx, ch in enumerate(chunks):
        stype, props, palette, pill_text, pill_tone = _choose_scene_for_sentence(
            text=f"{ch['caption']} {ch['english']}",
            idx=idx,
            total_chunks=len(chunks),
            topic_title=topic.title,
            prev_type=prev_type,
            used_counts=used_counts,
        )
        prev_type = stype
        used_counts[stype] = used_counts.get(stype, 0) + 1
        phase = phase_names[min(6, int((idx / max(len(chunks), 1)) * 7))]
        if idx == len(chunks) - 1:
            phase = "cta"
        elif idx == 0:
            phase = "hook"

        sfx_name = {
            "hero_word": "hero_word",
            "hook_number": "counter_tick",
            "comparison_cards": "bad",
            "flow_diagram": "edge_travel",
            "split_tradeoff": "node_on",
            "flashcard_deck": "tag_in",
            "checklist_reveal": "good",
            "terminal_code": "node_on",
            "roadmap_steps": "edge_travel",
            "stat_bars": "counter_tick",
            "comment_cta": "node_on",
        }.get(stype, "scene_cut")

        beats.append(
            {
                "id": f"b{idx + 1}_{stype}",
                "phase": phase,
                "stage_pill": {"text": pill_text, "tone": pill_tone},
                "palette": palette,
                "chunks": [ch],
                "scenes": [
                    {
                        "type": stype,
                        "at_chunk": ch["id"],
                        "until_chunk": ch["id"],
                        "props": props,
                        "cues": [{"at": ch["id"], "action": "node_on", "sfx": sfx_name}],
                    }
                ],
            }
        )

    manifest: dict[str, Any] = {
        "meta": {
            "episode": episode_num,
            "series_label": "SYSTEM LAB",
            "category_label": cat_label,
            "fps": 60,
            "width": 1080,
            "height": 1920,
            "target_duration_s": total_dur,
        },
        "topic": {
            "slug": topic.topic_key,
            "title": topic.title,
            "domain": topic.category.value,
            "facts": [{"claim": c, "source": topic.canonical_url} for c in (script.payload.claims_made[:4] or [topic.summary or topic.title])],
            "mnemonic_chips": [{"letter": k[0].upper(), "label": k[:10].upper()} for k in kw_list[:3]],
        },
        "social": {
            "caption": script.payload.instagram_caption,
            "keywords": kw_list,
            "hashtags": script.payload.hashtags,
            "comment_cta": "Comment your answer & save for interview prep!",
        },
        "beats": beats,
        "captions_bilingual": _build_phrases_from_chunks(chunks),
    }

    sfx_wav = _build_sfx_wav(manifest, assets_dir, work_dir / "sfx.wav")
    music_bed = assets_dir / "music_bed.wav"
    return manifest, voice_wav, music_bed, sfx_wav, total_dur


def render_autopilot_mp4(
    remotion_dir: Path,
    manifest: dict[str, Any],
    voice_wav: Path,
    music_bed: Path,
    sfx_wav: Path,
    work_dir: Path,
    out_mp4: Path,
) -> Path:
    """Render AutopilotReel silent video and mux mastered -16 LUFS / -1.5 dBTP audio."""
    props_path = work_dir / "autopilot_props.json"
    props_path.write_text(json.dumps({"manifest": manifest}, ensure_ascii=False, indent=2), encoding="utf-8")
    silent_mp4 = work_dir / "autopilot_silent.mp4"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            "npx", "remotion", "render", "src/index.ts", "AutopilotReel", str(silent_mp4),
            f"--props={props_path}", "--codec=h264", "--fps=60", "--crf=18", "--pixel-format=yuv420p",
        ],
        cwd=str(remotion_dir),
        check=True,
    )

    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(silent_mp4),
            "-i", str(voice_wav),
            "-stream_loop", "-1", "-i", str(music_bed),
            "-i", str(sfx_wav),
            "-filter_complex",
            "[1:a]asplit=2[v][vk];[2:a]volume=-26dB[mu];[3:a]volume=-14dB[s];"
            "[mu][vk]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=250[duck];"
            "[v][duck][s]amix=inputs=3:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=7[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-shortest", "-movflags", "+faststart", str(out_mp4),
        ],
        check=True,
    )
    return out_mp4
