"""Zero-cost edge-tts voiceover, exact word timestamps, and royalty-free BGM synthesis."""

from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path
from typing import Any

import edge_tts
import numpy as np
import soundfile as sf


async def _synthesize_edge_tts_async(
    text: str,
    voice: str,
    mp3_path: Path,
    rate: str = "+2%",
) -> list[dict[str, Any]]:
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    captions: list[dict[str, Any]] = []
    audio_chunks = bytearray()

    async for chunk in comm.stream():
        ctype = chunk.get("type")
        if ctype == "audio":
            audio_chunks.extend(chunk["data"])
        elif ctype == "WordBoundary":
            start_ms = int(round(chunk["offset"] / 10000))
            dur_ms = max(int(round(chunk["duration"] / 10000)), 80)
            word = str(chunk["text"])
            prefix = " " if captions else ""
            captions.append(
                {
                    "text": f"{prefix}{word}",
                    "startMs": start_ms,
                    "endMs": start_ms + dur_ms,
                    "timestampMs": start_ms + dur_ms // 2,
                    "confidence": 1.0,
                }
            )

    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    mp3_path.write_bytes(bytes(audio_chunks))
    return captions


def probe_duration_seconds(media_path: Path) -> float:
    """Return exact duration in seconds via ffprobe."""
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


def _measure_mp3_lufs(media_path: Path) -> float | None:
    proc = subprocess.run(
        ["ffmpeg", "-i", str(media_path), "-af", "ebur128", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    for line in proc.stderr.splitlines():
        s = line.strip()
        if s.startswith("I:") and "LUFS" in s:
            try:
                return float(s.split()[1])
            except Exception:
                return None
    return None


def _normalize_voice_gain(mp3_path: Path, target_lufs: float = -17.2) -> None:
    """Apply linear dB gain plus a brickwall peak limiter so mixed MP4s stay within -18..-14 LUFS and <= -1.0 dBTP."""
    lufs = _measure_mp3_lufs(mp3_path)
    gain_db = 0.0 if lufs is None else max(-8.0, min(8.0, target_lufs - lufs))
    tmp = mp3_path.with_name(mp3_path.stem + "_gain.mp3")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(mp3_path),
            "-af",
            f"volume={gain_db:.2f}dB,alimiter=limit=0.75:attack=5:release=50",
            "-ar",
            "48000",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(tmp),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    tmp.replace(mp3_path)


def synthesize_voiceover(
    narration: str,
    voice_name: str,
    out_mp3: Path,
    lead_in_ms: int = 350,
    rate: str = "+2%",
) -> tuple[Path, float, list[dict[str, Any]]]:
    """Generate MP3 voiceover via $0 edge-tts, normalize gain, and shift timestamps."""
    raw_captions = asyncio.run(
        _synthesize_edge_tts_async(narration, voice_name, out_mp3, rate=rate)
    )
    _normalize_voice_gain(out_mp3, target_lufs=-18.5)
    shifted = []
    for cap in raw_captions:
        shifted.append(
            {
                "text": cap["text"],
                "startMs": cap["startMs"] + lead_in_ms,
                "endMs": cap["endMs"] + lead_in_ms,
                "timestampMs": cap["timestampMs"] + lead_in_ms,
                "confidence": cap["confidence"],
            }
        )
    duration = probe_duration_seconds(out_mp3)
    return out_mp3, duration, shifted


def synthesize_royalty_free_bgm(
    duration_sec: float,
    style_direction: str,
    out_wav: Path,
) -> Path:
    """Synthesize a clean, royalty-free minimal ambient bed matched to duration and mood."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sr = 48000
    dur = max(duration_sec, 10.0)
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)

    if "dark" in style_direction:
        # Focused minor ambient progression (Am9 -> Fmaj9 -> Dm9 -> Em7)
        chords = [
            [110.00, 164.81, 246.94, 261.63, 329.63],
            [87.31, 174.61, 220.00, 261.63, 329.63],
            [73.42, 146.83, 220.00, 261.63, 329.63],
            [82.41, 164.81, 196.00, 246.94, 293.66],
        ]
    elif "editorial" in style_direction:
        # Warm Fmaj9 -> G6 -> Em7 -> Am9
        chords = [
            [87.31, 174.61, 220.00, 261.63, 329.63],
            [98.00, 196.00, 246.94, 293.66, 329.63],
            [82.41, 164.81, 196.00, 246.94, 293.66],
            [110.00, 196.00, 246.94, 261.63, 329.63],
        ]
    elif "braun" in style_direction or "tactile" in style_direction or "brutal" in style_direction:
        # Crisp energetic harmonic synth bed (Dmaj9 -> Bm7 -> Gmaj9 -> A6)
        chords = [
            [146.83, 220.00, 277.18, 329.63, 369.99],
            [123.47, 185.00, 246.94, 293.66, 329.63],
            [98.00, 196.00, 246.94, 293.66, 369.99],
            [110.00, 220.00, 277.18, 329.63, 369.99],
        ]
    else:
        # Crisp bright Cmaj9 -> Am9 -> Fmaj9 -> G6
        chords = [
            [130.81, 196.00, 246.94, 293.66, 329.63],
            [110.00, 196.00, 246.94, 261.63, 329.63],
            [87.31, 174.61, 220.00, 261.63, 329.63],
            [98.00, 196.00, 246.94, 293.66, 329.63],
        ]

    left = np.zeros_like(t)
    right = np.zeros_like(t)
    bar_dur = 2.0
    num_bars = int(np.ceil(dur / bar_dur))

    for b in range(num_bars):
        chord = chords[b % len(chords)]
        t0 = b * bar_dur
        t1 = min((b + 1) * bar_dur, dur)
        mask = (t >= t0) & (t < t1)
        lt = t[mask] - t0
        env = np.minimum(lt / 0.18, 1.0) * np.exp(-0.55 * lt)
        pulse_env = (0.55 + 0.45 * np.exp(-6.0 * (lt % 0.5))) * np.minimum(lt / 0.08, 1.0)
        bar_l = np.zeros_like(lt)
        bar_r = np.zeros_like(lt)
        for idx, freq in enumerate(chord):
            pan = 0.5 + (idx - 2) * 0.10
            tone = 0.72 * np.sin(2 * np.pi * freq * lt) + 0.16 * np.sin(2 * np.pi * freq * 2.0 * lt) * np.exp(-1.8 * lt)
            weight = 0.18 if idx == 0 else 0.11
            bar_l += weight * (1 - pan) * tone * (env if idx < 2 else pulse_env)
            bar_r += weight * pan * tone * (env if idx < 2 else pulse_env)
        left[mask] += bar_l
        right[mask] += bar_r

    for beat in np.arange(0, dur, 0.5):
        idx0 = int(beat * sr)
        blen = min(int(0.18 * sr), len(t) - idx0)
        if blen <= 0:
            break
        bt = np.arange(blen) / sr
        if int(round(beat * 2)) % 2 == 0:
            f_sweep = 95 * np.exp(-28 * bt) + 48
            thump = 0.08 * np.sin(2 * np.pi * np.cumsum(f_sweep) / sr) * np.exp(-18 * bt)
            left[idx0 : idx0 + blen] += thump
            right[idx0 : idx0 + blen] += thump
        else:
            pluck = 0.022 * np.sin(2 * np.pi * 659.25 * bt) * np.exp(-26 * bt)
            left[idx0 : idx0 + blen] += pluck * 0.6
            right[idx0 : idx0 + blen] += pluck * 0.4

    fade_in = np.minimum(t / 0.7, 1.0)
    fade_out = np.minimum((dur - t) / 2.2, 1.0)
    stereo = np.stack([left * fade_in * fade_out, right * fade_in * fade_out], axis=1)
    peak = float(np.max(np.abs(stereo)))
    if peak > 0:
        stereo = stereo / peak * 0.20

    raw_wav = out_wav.with_name(out_wav.stem + "_raw.wav")
    sf.write(raw_wav, stereo, sr, subtype="PCM_16")
    fade_out_start = max(0.0, dur - 2.0)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(raw_wav),
            "-af",
            f"lowpass=f=3200,aecho=0.8:0.7:40:0.25,loudnorm=I=-25:TP=-3:LRA=7,afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_start:.2f}:d=1.8",
            "-ar",
            "48000",
            "-t",
            f"{dur:.2f}",
            str(out_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    raw_wav.unlink(missing_ok=True)
    return out_wav
