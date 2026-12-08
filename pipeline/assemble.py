#!/usr/bin/env python3
"""
assemble.py — FFmpeg assembly for the PBaaS hybrid pipeline.

Takes the 5 per-block pieces and produces ONE final video:
  * avatar blocks: the Wav2Lip clip is composited on the branded navy
    canvas (720x1280 portrait); its audio IS the block's narration
    piece (Wav2Lip muxes the driving audio into its output).
  * B-roll blocks: the silent visual track (slides/chart/stock) gets
    the block's narration piece laid under it as voice-over.
  * captions are burned onto EVERY block from the script text (ASS,
    bottom third, timed by word share within the block).
  * final pass: concat in block order, loudness-normalised
    (loudnorm I=-16), gentle fade in/out, faststart MP4.

Adapted from the proven demo assembler in opensource-test/hybrid-demo.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

W, H, FPS = 720, 1280, 25
NAVY = "0x0D1526"


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(map(str, cmd))}\n{r.stderr[-2500:]}")
    return r


def _ass_time(s: float) -> str:
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = s % 60
    return f"{h}:{m:02d}:{sec:05.2f}"


def make_ass(text: str, duration: float, path: Path) -> Path:
    """Caption file for one block: ~6 words per line, timed by word share."""
    words = text.split()
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) == 6:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    total = max(len(words), 1)
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,DejaVu Sans,42,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,1,2,36,36,96,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines, t = [], 0.0
    for c in chunks:
        d = duration * len(c) / total
        lines.append(f"Dialogue: 0,{_ass_time(t)},{_ass_time(t + d)},Cap,,0,0,0,,{' '.join(c)}")
        t += d
    path.write_text(header + "\n".join(lines) + "\n")
    return path


def render_avatar_block(raw_mp4: Path, duration: float, ass_path: Path,
                        out: Path) -> Path:
    """Composite a Wav2Lip clip on the branded canvas + burn captions."""
    vf = (f"color=c={NAVY}:s={W}x{H}:r={FPS}[bg];"
          f"[0:v]scale=660:-2[face];"
          f"[bg][face]overlay=(W-w)/2:150[comp];"
          f"[comp]subtitles={ass_path}[v]")
    _run(["ffmpeg", "-y", "-v", "error", "-i", str(raw_mp4),
          "-filter_complex", vf, "-map", "[v]", "-map", "0:a",
          "-t", f"{duration:.3f}", "-c:v", "libx264", "-crf", "18",
          "-c:a", "aac", "-ar", "48000", "-ac", "2", str(out)])
    return out


def render_broll_block(visual_mp4: Path, narration_wav: Path, duration: float,
                       ass_path: Path, out: Path) -> Path:
    """Lay the narration piece under the visual track + burn captions."""
    _run(["ffmpeg", "-y", "-v", "error", "-i", str(visual_mp4),
          "-i", str(narration_wav),
          "-vf", f"subtitles={ass_path},format=yuv420p",
          "-map", "0:v", "-map", "1:a", "-t", f"{duration:.3f}",
          "-c:v", "libx264", "-crf", "18",
          "-c:a", "aac", "-ar", "48000", "-ac", "2", str(out)])
    return out


def finalize(block_files: list[Path], total_duration: float, out: Path) -> Path:
    """Concat the 5 blocks, loudness-normalise, fade in/out."""
    lst = out.parent / "final_list.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in block_files))
    joined = out.parent / "joined_all.mp4"
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
          "-i", str(lst), "-c", "copy", str(joined)])
    fade_out_start = max(total_duration - 0.4, 0.0)
    _run(["ffmpeg", "-y", "-v", "error", "-i", str(joined),
          "-vf", f"fade=t=in:st=0:d=0.3,fade=t=out:st={fade_out_start:.2f}:d=0.4",
          "-af", (f"loudnorm=I=-16:TP=-1.5:LRA=11,"
                  f"afade=t=in:st=0:d=0.3,afade=t=out:st={fade_out_start:.2f}:d=0.4"),
          "-c:v", "libx264", "-crf", "19", "-preset", "medium",
          "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)])
    return out
