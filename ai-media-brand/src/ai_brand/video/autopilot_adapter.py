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


async def _synth_tts_with_retry(text: str, voice: str, out_mp3: Path, rate: str = AUTOPILOT_RATE) -> None:
    last_err: Exception | None = None
    for attempt in range(5):
        try:
            await edge_tts.Communicate(text, voice, rate=rate).save(str(out_mp3))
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


def build_autopilot_manifest_and_audio(
    settings: Settings,
    topic: VerifiedTopic,
    script: VideoScriptRecord,
    work_dir: Path,
    episode_num: int = 1,
) -> tuple[dict[str, Any], Path, Path, Path, float]:
    """Synthesize tightened voiceover, build AutopilotReel manifest, and mix SFX."""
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
                "atempo=1.15",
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

    # 2. Partition chunks cleanly into the 7 narrative phases
    n = len(chunks)
    if n < 7:
        # Pad logical grouping cleanly
        groups = [[chunks[min(i, n - 1)]] for i in range(7)]
    else:
        cuts = [max(1, int(round(n * r))) for r in (0.14, 0.30, 0.45, 0.68, 0.78, 0.88)]
        prev = 0
        groups = []
        for c_idx in cuts:
            c_idx = max(prev + 1, min(n - (7 - len(groups) - 1), c_idx))
            groups.append(chunks[prev:c_idx])
            prev = c_idx
        groups.append(chunks[prev:])

    cat_label = topic.category.value.replace("_", " ").upper()
    kw_list = []
    for ch in chunks:
        for k in ch["keywords"]:
            if k not in kw_list:
                kw_list.append(k)
    kw_list = (kw_list[:5] or [topic.title.split(":")[0][:26]])

    short_title = topic.title.split(":")[0][:26].upper()
    metric_match = re.search(r"\b(\d+%|\d+x|O\([^)]+\)|\$\d+)\b", f"{topic.title} {script.payload.narration}")
    is_hash_topic = "hash" in topic.title.lower() or "cache" in topic.title.lower()

    phase_defs = [
        ("hook", {"text": f"INTERVIEW TRAP · EP {episode_num:02d}", "tone": "problem"}, "red", [
            {
                "type": "hook_number" if metric_match else "hero_word",
                "at_chunk": groups[0][0]["id"],
                "until_chunk": groups[0][-1]["id"],
                "props": (
                    {"from": 0, "to": int(re.sub(r"\D", "", metric_match.group(1)) or "80"), "suffix": "%", "count_s": 1.2, "label": short_title}
                    if metric_match and "%" in metric_match.group(1)
                    else {"word": short_title[:14], "sub": script.payload.main_hook[:48], "size": 128}
                ),
                "cues": [{"at": groups[0][0]["id"], "action": "counter_to", "sfx": "counter_tick"}],
            }
        ]),
        ("naive", {"text": f"PROBLEM · {cat_label}", "tone": "problem"}, "red", [
            {
                "type": "comparison_cards",
                "at_chunk": groups[1][0]["id"],
                "until_chunk": groups[1][-1]["id"],
                "props": {
                    "bad": {"title": "Naive Approach", "body": groups[1][0]["caption"][:80]},
                    "good": {"title": "Why It Breaks", "body": groups[1][-1]["caption"][:80]},
                    "secondIsBad": True,
                },
                "cues": [{"at": groups[1][0]["id"], "action": "stamp_bad", "sfx": "bad"}],
            }
        ]),
        ("analogy", {"text": "REAL LIFE ANALOGY", "tone": "analogy"}, "amber", [
            {
                "type": "analogy_illustration",
                "at_chunk": groups[2][0]["id"],
                "until_chunk": groups[2][-1]["id"],
                "props": {"title": "MENTAL MODEL", "subtitle": groups[2][0]["caption"][:64]},
                "cues": [{"at": groups[2][0]["id"], "action": "node_on", "sfx": "node_on"}],
            }
        ]),
        ("mechanism", {"text": f"SOLUTION · {cat_label}", "tone": "solution"}, "mint", [
            {
                "type": "hash_ring" if is_hash_topic else "hero_word",
                "at_chunk": groups[3][0]["id"],
                "until_chunk": groups[3][-1]["id"],
                "props": (
                    {"label": short_title, "stepAddChunk": groups[3][-1]["id"], "stepVnodeChunk": groups[3][-1]["id"]}
                    if is_hash_topic
                    else {"word": short_title[:14], "sub": "CORE MECHANISM", "size": 124}
                ),
                "cues": [{"at": groups[3][0]["id"], "action": "node_on", "sfx": "good"}],
            }
        ]),
        ("formula", {"text": "REMEMBER THIS", "tone": "solution"}, "mint", [
            {
                "type": "formula_bar",
                "at_chunk": groups[4][0]["id"],
                "until_chunk": groups[4][-1]["id"],
                "props": {"formula": kw_list[0][:22], "sub": short_title},
                "cues": [{"at": groups[4][0]["id"], "action": "stamp_good", "sfx": "good"}],
            }
        ]),
        ("keywords", {"text": "INTERVIEW KEYWORDS", "tone": "solution"}, "mint", [
            {
                "type": "keyword_chips",
                "at_chunk": groups[5][0]["id"],
                "until_chunk": groups[5][-1]["id"],
                "props": {"title": "SAY THESE IN INTERVIEWS", "keywords": kw_list},
                "cues": [{"at": groups[5][0]["id"], "action": "highlight", "sfx": "tag_in"}],
            }
        ]),
        ("cta", {"text": "TUM BATAO", "tone": "turn"}, "indigo", [
            {
                "type": "comment_cta",
                "at_chunk": groups[6][0]["id"],
                "until_chunk": groups[6][-1]["id"],
                "props": {"question": f"How would you handle {topic.title.split(':')[0][:46]} at scale?", "next_ep": "SAVE FOR INTERVIEW PREP"},
                "cues": [{"at": groups[6][0]["id"], "action": "highlight", "sfx": "node_on"}],
            }
        ]),
    ]

    beats = [
        {"id": f"b{i + 1}_{phase}", "phase": phase, "stage_pill": pill, "palette": pal, "chunks": grp, "scenes": scenes}
        for i, ((phase, pill, pal, scenes), grp) in enumerate(zip(phase_defs, groups))
    ]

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
