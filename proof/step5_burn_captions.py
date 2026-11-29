"""Step 5 (optional) — Burn simple captions into the proof video with FFmpeg.

Builds an .srt from the script text by spreading ~10-word chunks evenly over
the video's real duration (timing is approximate — this is a proof, not the
final caption engine), then burns it in with ffmpeg's subtitles filter.

Usage:  python3 step5_burn_captions.py
Needs: ffmpeg + ffprobe on PATH.
"""
import json
import subprocess
import sys
from pathlib import Path
from lib import OUTPUT_DIR


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def fmt_ts(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


def main():
    video = OUTPUT_DIR / "proof_video.mp4"
    script_file = OUTPUT_DIR / "script.txt"
    if not video.exists():
        print("STOP: proof/output/proof_video.mp4 not found — run step 4 first.")
        sys.exit(2)
    if not script_file.exists():
        print("STOP: proof/output/script.txt not found.")
        sys.exit(2)

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", str(video)],
        capture_output=True, text=True,
    )
    if probe.returncode != 0:
        print("STOP: ffprobe failed — is ffmpeg installed?")
        sys.exit(1)
    duration = float(json.loads(probe.stdout)["format"]["duration"])

    words = script_file.read_text(encoding="utf-8").split()
    chunks = [" ".join(words[i:i + 10]) for i in range(0, len(words), 10)]
    step = duration / max(len(chunks), 1)
    lines = []
    for i, chunk in enumerate(chunks):
        lines.append(str(i + 1))
        lines.append(f"{fmt_ts(i * step)} --> {fmt_ts((i + 1) * step)}")
        lines.append(chunk)
        lines.append("")
    srt = OUTPUT_DIR / "captions.srt"
    srt.write_text("\n".join(lines), encoding="utf-8")

    out = OUTPUT_DIR / "proof_video_captioned.mp4"
    # The subtitles filter needs the full path to the .srt file.
    run(["ffmpeg", "-y", "-i", str(video),
         "-vf", f"subtitles={srt}:force_style='FontSize=18,Outline=1'",
         "-c:a", "copy", str(out)])
    print(f"\nDone: {out}  ({out.stat().st_size} bytes, captions are approximate timing)")


if __name__ == "__main__":
    main()
