"""Step 3 — Ask HeyGen to generate the avatar video. THIS SPENDS MONEY.

Safety: without the --live flag this script only prints the exact request it
WOULD send (dry run) and exits. With --live it sends the request once and
saves the returned video_id to proof/output/state.json.

Usage:
  python3 step3_generate_video.py --avatar-id ID --voice-id ID [--engine avatar_iii] [--live]
  Script text is read from proof/output/script.txt (or --script FILE).
"""
import argparse
import sys
import time
from pathlib import Path
from lib import heygen_request, save_state, OUTPUT_DIR, HEYGEN_RATE_PER_MIN


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--avatar-id", required=True)
    ap.add_argument("--voice-id", required=True)
    ap.add_argument("--engine", default="avatar_iii", choices=list(HEYGEN_RATE_PER_MIN),
                    help="Cost estimate only — the v2 endpoint renders the avatar's default engine.")
    ap.add_argument("--script", default=str(OUTPUT_DIR / "script.txt"))
    ap.add_argument("--title", default="PBaaS Week 0 proof video")
    ap.add_argument("--live", action="store_true", help="Actually call HeyGen (spends credits).")
    args = ap.parse_args()

    script_path = Path(args.script)
    if not script_path.exists():
        print(f"STOP: script file not found: {script_path}")
        print("Run step 2 first, or copy sample_script.txt to proof/output/script.txt")
        sys.exit(2)
    script = script_path.read_text(encoding="utf-8").strip()
    if not script:
        print("STOP: script file is empty.")
        sys.exit(2)

    payload = {
        "video_inputs": [{
            "character": {
                "type": "avatar",
                "avatar_id": args.avatar_id,
                "avatar_style": "normal",
            },
            "voice": {
                "type": "text",
                "input_text": script,
                "voice_id": args.voice_id,
            },
        }],
        "dimension": {"width": 1280, "height": 720},
        "title": args.title,
    }

    words = len(script.split())
    est_seconds = words / 2.5  # ~150 spoken words per minute
    rate = HEYGEN_RATE_PER_MIN[args.engine]
    print(f"Script: {words} words (~{est_seconds:.0f}s spoken)")
    print(f"Estimated HeyGen cost at {args.engine} (${rate}/min): ~${est_seconds / 60 * rate:.2f}")

    if not args.live:
        print("\nDRY RUN — nothing was sent. The request would be:")
        import json
        print(json.dumps(payload, indent=2)[:1200])
        print("\nRe-run with --live to actually generate (spends credits).")
        return

    started = time.time()
    result = heygen_request("POST", "/v2/video/generate", body=payload)
    video_id = (result.get("data") or {}).get("video_id")
    if not video_id:
        print("STOP: HeyGen reply did not include a video_id:")
        print(result)
        sys.exit(1)
    save_state({
        "video_id": video_id,
        "avatar_id": args.avatar_id,
        "voice_id": args.voice_id,
        "engine_for_cost_estimate": args.engine,
        "generate_started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "generate_elapsed_s": round(time.time() - started, 1),
    })
    print(f"\nVideo generation started. video_id={video_id}")
    print("Next: python3 step4_poll_download.py")


if __name__ == "__main__":
    main()
