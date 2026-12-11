#!/usr/bin/env python3
"""
run.py — PBaaS hybrid pipeline CLI.

    python run.py --topic "how small businesses can get more customers with AI"

One command -> ONE complete final video in Sazzad's 5-block hybrid
structure (20% avatar / 30% B-roll / 10% avatar / 30% B-roll / 10%
avatar), with ONE voice narrating the whole video.

Every step sits behind a swappable provider (see README.md):
    script  : template (free) | groq (free key, auto if set) |
              openai (paid-later, auto if key set)
    voice   : piper (free PLACEHOLDER) | file (your cloned narration) |
              chatterbox (real clone, needs a GPU environment)
    avatar  : wav2lip (free, testing only) | heygen (production twin,
              spends credits — engine pinned to avatar_iii)
    stock   : pixabay | pexels (free keys) — falls back to slides

Outputs:  pipeline/output/<run-id>/final.mp4  +  report.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import assemble
import avatar as avatar_mod
import script_gen
import splitter
import stock as stock_mod
import visuals
import voice as voice_mod

PIPELINE_DIR = Path(__file__).resolve().parent


def slugify(text: str, max_len: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s[:max_len].rstrip("-") or "video")


def stock_query(topic: str) -> str:
    stop = {"how", "can", "the", "a", "an", "to", "of", "for", "with",
            "your", "you", "do", "does", "what", "why"}
    words = [w for w in re.findall(r"[a-z0-9]+", topic.lower())
             if w not in stop]
    return " ".join(words[:5]) or "small business"


def main() -> int:
    ap = argparse.ArgumentParser(description="PBaaS hybrid video pipeline")
    ap.add_argument("--topic", required=True, help="video topic")
    ap.add_argument("--script", default="auto",
                    choices=["auto", "template", "openai", "groq"])
    ap.add_argument("--voice", default="piper",
                    choices=["piper", "file", "chatterbox", "heygen"])
    ap.add_argument("--voice-file", default=None,
                    help="full narration wav (required for --voice file)")
    ap.add_argument("--avatar", default="wav2lip",
                    choices=["wav2lip", "heygen"])
    ap.add_argument("--stock", default="auto",
                    choices=["auto", "pixabay", "pexels", "off"])
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--out-root", default=str(PIPELINE_DIR / "output"))
    args = ap.parse_args()

    started = time.time()
    run_id = args.run_id or (
        datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + slugify(args.topic))
    run_dir = Path(args.out_root) / run_id
    work = run_dir / "work"
    work.mkdir(parents=True, exist_ok=True)

    fallbacks: list[str] = []
    warnings: list[str] = []

    # ---- 1. Script --------------------------------------------------------
    script_provider = script_gen.get_provider(args.script)
    try:
        script = script_provider.generate(args.topic)
    except Exception as e:
        if script_provider.name == "template":
            raise
        fallbacks.append(
            f"script provider '{script_provider.name}' failed ({e}); "
            "fell back to 'template'")
        script_provider = script_gen.TemplateScriptProvider()
        script = script_provider.generate(args.topic)
    print(f"[1/6] script   : {script_provider.name} "
          f"({len(script.full_text().split())} words)")

    # ---- 2. Split ---------------------------------------------------------
    blocks = splitter.split_script(script.full_text())
    if len(blocks) != 5 or any(not b.text.strip() for b in blocks):
        raise RuntimeError(f"splitter produced invalid blocks: "
                           f"{[b.to_dict() for b in blocks]}")
    (run_dir / "blocks.json").write_text(json.dumps(
        {"topic": args.topic, "script_provider": script_provider.name,
         "blocks": [b.to_dict() for b in blocks],
         "summary": splitter.summarise(blocks)}, indent=2))
    print(f"[2/6] splitter : 5 blocks, "
          f"{splitter.summarise(blocks)['total_words']} words")

    # ---- 3. Voice (one voice for the whole video) -------------------------
    voice_provider = voice_mod.get_provider(args.voice, args.voice_file)
    voice_blocks = voice_provider.synthesize_blocks(blocks, work)
    durations = {v["index"]: v["duration"] for v in voice_blocks}
    wavs = {v["index"]: Path(v["wav"]) for v in voice_blocks}
    warnings += voice_provider.warnings()
    print(f"[3/6] voice    : {voice_provider.name} "
          f"({sum(durations.values()):.1f}s narration)")

    # ---- 4+5. Avatar clips + B-roll visuals -------------------------------
    avatar_provider = avatar_mod.get_provider(args.avatar)
    warnings += avatar_provider.warnings()
    face = avatar_mod.default_face_image() if args.avatar == "wav2lip" else None

    stock_provider = (stock_mod.get_provider(args.stock)
                      if args.stock != "off" else None)
    if stock_provider is not None:
        warnings += stock_provider.warnings()

    block_files: dict[int, Path] = {}
    for b in blocks:
        ass = assemble.make_ass(b.text, durations[b.index],
                                work / f"block{b.index}.ass")
        out = work / f"block{b.index}.mp4"
        if b.block_type == splitter.AVATAR:
            raw = avatar_provider.render(face, wavs[b.index],
                                         work / f"avatar{b.index}_raw.mp4",
                                         text=b.text)
            # The avatar speaks the same text at its own pace; cutting
            # the clip at the narration wav's length can chop its last
            # words (heard live 2026-12-11). Let the block run as long
            # as the longer of the two.
            clip_seconds = voice_mod.wav_duration(raw)
            if clip_seconds > durations[b.index]:
                durations[b.index] = round(clip_seconds, 3)
                ass = assemble.make_ass(b.text, durations[b.index],
                                        work / f"block{b.index}.ass")
            assemble.render_avatar_block(raw, durations[b.index], ass, out)
            print(f"[4/6] avatar   : block {b.index} rendered "
                  f"({durations[b.index]:.1f}s)")
        else:
            # The script AI decides per B-roll block from what the
            # narration says: stock scene vs animation (chart/slides).
            broll_no = 0 if b.index == 2 else 1
            plan = (script.visual_plan[broll_no]
                    if len(script.visual_plan) > broll_no else None)
            want_animation = plan is not None and plan["type"] == "animation"
            clip = None
            if not want_animation and stock_provider is not None \
                    and stock_provider.available():
                query = ((plan or {}).get("query")
                         or (script.stock_queries[broll_no]
                             if len(script.stock_queries) > broll_no
                             else stock_query(args.topic)))
                try:
                    clip = stock_provider.search_clip(query, work / "stock")
                except Exception as e:
                    fallbacks.append(f"stock search failed for block "
                                     f"{b.index} ({e}); used animation")
                if clip is None:
                    fallbacks.append(f"no stock clip matched block "
                                     f"{b.index}; used animation")
            visual = visuals.build_broll_visual(
                b, script, work / f"broll{b.index}", durations[b.index],
                stock_clip=clip)
            assemble.render_broll_block(visual, wavs[b.index],
                                        durations[b.index], ass, out)
            kind = "stock" if clip else "animation"
            print(f"[5/6] b-roll   : block {b.index} "
                  f"({kind}, {durations[b.index]:.1f}s)")
        block_files[b.index] = out

    # ---- 6. Assemble --------------------------------------------------------
    ordered = [block_files[i] for i in range(1, 6)]
    total = sum(durations.values())
    final = run_dir / "final.mp4"
    assemble.finalize(ordered, total, final)
    print(f"[6/6] assemble : {final}")

    # ---- Report -------------------------------------------------------------
    measured = {i: round(voice_mod.wav_duration(block_files[i]), 3)
                for i in range(1, 6)}
    total_measured = sum(measured.values())
    avatar_secs = sum(measured[b.index] for b in blocks
                      if b.block_type == splitter.AVATAR)
    report = {
        "run_id": run_id,
        "topic": args.topic,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "providers": {
            "script": script_provider.name,
            "voice": voice_provider.name,
            "avatar": avatar_provider.name,
            "stock": stock_provider.name if stock_provider else "off",
            "visuals": "slides/graphics (PIL+FFmpeg)",
            "assemble": "ffmpeg",
        },
        "fallbacks": fallbacks,
        "warnings": warnings,
        "blocks": [
            {
                "index": b.index,
                "type": b.block_type,
                "label": b.label,
                "target_share": b.share,
                "words": b.word_count,
                "est_seconds": round(b.est_seconds, 1),
                "measured_seconds": measured[b.index],
                "measured_share": round(measured[b.index] / total_measured, 3)
                if total_measured else 0.0,
                "text": b.text,
            }
            for b in blocks
        ],
        "totals": {
            "duration_seconds": round(total_measured, 2),
            "avatar_seconds": round(avatar_secs, 2),
            "avatar_share": round(avatar_secs / total_measured, 3)
            if total_measured else 0.0,
            "broll_seconds": round(total_measured - avatar_secs, 2),
            "broll_share": round(1 - avatar_secs / total_measured, 3)
            if total_measured else 0.0,
        },
        "output": str(final),
        "wall_time_seconds": round(time.time() - started, 1),
    }
    (run_dir / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report["totals"], indent=2))
    print(f"report -> {run_dir / 'report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
