"""Executes Remotion rendering using staged job assets and RenderManifest JSON."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


def _master_final_audio(
    mp4_path: Path,
    target_lufs: float = -16.0,
    target_tp: float = -2.0,
) -> None:
    """Normalize final mixed MP4 audio to -16 LUFS and <= -2 dBTP without re-encoding video."""
    tmp = mp4_path.with_name(mp4_path.stem + "_mastered.mp4")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(mp4_path),
            "-c:v",
            "copy",
            "-af",
            f"loudnorm=I={target_lufs:.1f}:TP={target_tp:.1f}:LRA=11",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            str(tmp),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    tmp.replace(mp4_path)


def render_with_remotion(
    remotion_dir: Path,
    topic_key: str,
    manifest: dict[str, Any],
    staged_files: dict[str, Path],
    out_mp4: Path,
    cleanup_public_job: bool = True,
) -> Path:
    """Stage job assets inside remotion-studio/public/jobs/<topic_key>, render MP4, and clean up."""
    public_job_dir = remotion_dir / "public" / "jobs" / topic_key
    public_job_dir.mkdir(parents=True, exist_ok=True)
    props_path = public_job_dir / "manifest.json"

    try:
        for rel_name, src_path in staged_files.items():
            dest = public_job_dir / rel_name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_path, dest)

        props_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        out_mp4.parent.mkdir(parents=True, exist_ok=True)

        cmd_base = [
            "npx",
            "remotion",
            "render",
            "DynamicBrandReel",
            str(out_mp4.resolve()),
            f"--props={props_path.resolve()}",
            "--codec=h264",
            "--crf=18",
            "--pixel-format=yuv420p",
            "--quiet",
        ]
        try:
            subprocess.run([*cmd_base, "--concurrency=3"], cwd=str(remotion_dir), check=True)
        except subprocess.CalledProcessError:
            subprocess.run([*cmd_base, "--concurrency=2"], cwd=str(remotion_dir), check=True)
        _master_final_audio(out_mp4)
        return out_mp4
    finally:
        if cleanup_public_job and public_job_dir.exists():
            shutil.rmtree(public_job_dir, ignore_errors=True)
