#!/usr/bin/env python3
"""
visuals.py — B-roll visuals for the PBaaS hybrid pipeline.

For each B-roll block, produces ONE silent 720x1280 video whose length
equals the block's narration duration:

  * If a stock clip was found (see stock.py), the clip is scaled/
    cropped to portrait, looped or trimmed to the block duration.
  * Otherwise, branded slides + one animated bar chart are rendered
    with PIL and timed across the block:
      - first B-roll block:  title slide, point-1 card, point-2 card
      - second B-roll block: point-3 card, big-stat slide, animated chart
    Segment lengths are proportional to the block's sentence word
    counts (same word-share math as the splitter).

Adapted from the proven demo code in opensource-test/hybrid-demo/work
(build_slides.py + assemble.py).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from splitter import sentences as split_sentences

W, H, FPS = 720, 1280, 25
BG = (13, 21, 38)            # deep navy
PANEL = (21, 34, 56)         # card panel
ACCENT = (45, 212, 191)      # teal
WHITE = (240, 245, 250)
GREY = (160, 175, 195)
BRAND = "NORUVA LABS"

FONT_DIR = "/usr/share/fonts/truetype/dejavu"


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(f"{FONT_DIR}/{name}", size)


F_TITLE = _font("DejaVuSans-Bold.ttf", 92)
F_H1 = _font("DejaVuSans-Bold.ttf", 64)
F_H2 = _font("DejaVuSans-Bold.ttf", 46)
F_BODY = _font("DejaVuSans.ttf", 40)
F_SMALL = _font("DejaVuSans-Bold.ttf", 30)
F_BIG = _font("DejaVuSans-Bold.ttf", 170)


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(map(str, cmd))}\n{r.stderr[-2000:]}")
    return r


def _base():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=ACCENT)
    d.text((48, H - 84), BRAND, font=F_SMALL, fill=GREY)
    return img, d


def _center(d, text, y, fnt, fill=WHITE):
    tw = d.textlength(text, font=fnt)
    d.text(((W - tw) / 2, y), text, font=fnt, fill=fill)


def _fit_lines(lines, fnt, max_w, d):
    """Shrink-free wrap: split any line that is too wide."""
    out = []
    for line in lines:
        words, cur = line.split(), ""
        for w_ in words:
            trial = (cur + " " + w_).strip()
            if d.textlength(trial, font=fnt) <= max_w:
                cur = trial
            else:
                if cur:
                    out.append(cur)
                cur = w_
        if cur:
            out.append(cur)
    return out


def _fit_font(text: str, font_name: str, start_size: int, max_w: int,
              d: ImageDraw.ImageDraw) -> ImageFont.FreeTypeFont:
    """Largest size <= start_size at which `text` fits within max_w."""
    size = start_size
    while size > 28:
        f = _font(font_name, size)
        if d.textlength(text, font=f) <= max_w:
            return f
        size -= 6
    return _font(font_name, size)


def title_slide(path: Path, lines: list[str]):
    img, d = _base()
    y = 430
    title_font = _fit_font(lines[0], "DejaVuSans-Bold.ttf", 92, W - 64, d)
    _center(d, lines[0], y, title_font, fill=ACCENT)
    y += 150
    for line in lines[1:]:
        _center(d, line, y, F_H2)
        y += 74
    img.save(path)


def card_slide(path: Path, kicker: str, title_lines: list[str], body_lines: list[str]):
    img, d = _base()
    d.rounded_rectangle([48, 300, W - 48, 980], radius=36, fill=PANEL)
    tw = d.textlength(kicker, font=F_SMALL)
    d.text(((W - tw) / 2, 348), kicker, font=F_SMALL, fill=ACCENT)
    y = 430
    for line in _fit_lines(title_lines, F_H1, W - 160, d):
        _center(d, line, y, F_H1)
        y += 84
    y += 26
    for line in _fit_lines(body_lines, F_BODY, W - 160, d):
        _center(d, line, y, F_BODY, fill=GREY)
        y += 56
    img.save(path)


def stat_slide(path: Path, big: str, lines: list[str]):
    img, d = _base()
    _center(d, big, 420, F_BIG, fill=ACCENT)
    y = 660
    for line in lines:
        _center(d, line, y, F_H2)
        y += 74
    img.save(path)


def chart_frames(dirpath: Path, title: str, bars: list[tuple[str, float]],
                 n_frames: int = 60) -> Path:
    """Render an animated bar chart as PNG frames; returns frame pattern dir."""
    dirpath.mkdir(parents=True, exist_ok=True)
    for i in range(n_frames):
        t = i / max(n_frames - 1, 1)
        ease = 1 - (1 - t) ** 3
        img, d = _base()
        _center(d, title, 210, F_H1)
        y = 400
        for label, frac in bars:
            d.text((70, y), label, font=F_BODY, fill=WHITE)
            bar_w = int(580 * frac * ease)
            d.rounded_rectangle([70, y + 58, 70 + max(bar_w, 6), y + 104],
                                radius=20, fill=ACCENT)
            y += 190
        img.save(dirpath / f"frame_{i:03d}.png")
    return dirpath


# ---------------------------------------------------------------------------
def _still_segment(png: Path, dur: float, out: Path):
    _run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", str(png),
          "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
          "-t", f"{dur:.3f}", "-r", str(FPS),
          "-vf", "fade=t=in:st=0:d=0.35,format=yuv420p",
          "-c:v", "libx264", "-crf", "18", "-c:a", "aac", "-shortest", str(out)])


def _chart_segment(frames_dir: Path, dur: float, out: Path, workdir: Path):
    n = len(list(frames_dir.glob("frame_*.png")))
    anim = workdir / f"{out.stem}_anim.mp4"
    _run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS),
          "-i", str(frames_dir / "frame_%03d.png"),
          "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
          "-c:v", "libx264", "-crf", "18", "-c:a", "aac", "-shortest", str(anim)])
    anim_dur = n / FPS
    hold = dur - anim_dur
    if hold > 0.05:
        last = frames_dir / f"frame_{n - 1:03d}.png"
        hold_seg = workdir / f"{out.stem}_hold.mp4"
        _still_segment(last, hold, hold_seg)
        lst = workdir / f"{out.stem}_list.txt"
        lst.write_text(f"file '{anim}'\nfile '{hold_seg}'\n")
        _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
              "-i", str(lst), "-c", "copy", str(out)])
    else:
        _run(["ffmpeg", "-y", "-v", "error", "-i", str(anim),
              "-t", f"{dur:.3f}", "-c", "copy", str(out)])


def _stock_segment(stock_clip: Path, dur: float, out: Path):
    """Scale/crop a stock clip to 720x1280 portrait, loop to fill duration."""
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,"
          f"crop={W}:{H},format=yuv420p")
    _run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1",
          "-i", str(stock_clip),
          "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
          "-t", f"{dur:.3f}", "-r", str(FPS), "-vf", vf,
          "-c:v", "libx264", "-crf", "18", "-c:a", "aac", "-shortest", str(out)])


def slide_specs_for_block(block_index: int, script) -> list[tuple]:
    """
    The visual plan for a B-roll block, as (kind, payload) specs:
      ("title", None) ("point", point_idx) ("stat", None) ("chart", None)
    First B-roll block (2): title + points 1-2.
    Second B-roll block (4): point 3 + stat + chart.
    """
    if block_index == 2:
        return [("title", None), ("point", 0), ("point", 1)]
    return [("point", 2), ("stat", None), ("chart", None)]


def build_broll_visual(block, script, workdir: Path, duration: float,
                       stock_clip: Path | None = None) -> Path:
    """
    Build the silent visual track for one B-roll block.
    Returns an mp4 (with silent audio track for easy concat) of exactly
    ~`duration` seconds. If `stock_clip` is given it fills the block.
    """
    workdir.mkdir(parents=True, exist_ok=True)
    joined = workdir / f"b{block.index}_visual.mp4"
    if stock_clip is not None:
        _stock_segment(stock_clip, duration, joined)
        return joined

    specs = slide_specs_for_block(block.index, script)
    sents = split_sentences(block.text)
    total_words = max(len(block.text.split()), 1)

    # Segment durations: proportional to sentence word counts when the
    # counts line up with the spec count, else split evenly.
    if len(sents) == len(specs):
        durs = [duration * len(s.split()) / total_words for s in sents]
    else:
        durs = [duration / len(specs)] * len(specs)

    slides_dir = workdir / "slides"
    slides_dir.mkdir(exist_ok=True)
    segs = []
    for j, ((kind, payload), seg_dur) in enumerate(zip(specs, durs)):
        seg = workdir / f"b{block.index}_seg{j}.mp4"
        if kind == "chart":
            frames = chart_frames(workdir / "chart_frames",
                                  script.chart_title, script.chart_bars())
            _chart_segment(frames, seg_dur, seg, workdir)
        else:
            png = slides_dir / f"b{block.index}_{kind}{payload if payload is not None else ''}.png"
            if kind == "title":
                title_slide(png, script.title_lines)
            elif kind == "stat":
                stat_slide(png, script.stat_big, script.stat_lines)
            else:
                p = script.points[payload]
                card_slide(png, p.kicker, p.title_lines, p.body_lines)
            _still_segment(png, seg_dur, seg)
        segs.append(seg)

    lst = workdir / f"b{block.index}_visual_list.txt"
    lst.write_text("".join(f"file '{s}'\n" for s in segs))
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
          "-i", str(lst), "-c", "copy", str(joined)])
    return joined
