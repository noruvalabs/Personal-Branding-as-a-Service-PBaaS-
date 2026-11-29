"""Step 4 — Wait for the HeyGen video, download it, and write the proof report.

Polls GET /v1/video_status.get until completed/failed (max ~30 min).
Downloads the MP4 to proof/output/proof_video.mp4 (HeyGen URLs expire,
so download promptly) and writes proof/output/result.json with the real
duration, real elapsed time, and the estimated cost.

Usage:  python3 step4_poll_download.py
"""
import json
import sys
import time
import urllib.request
from lib import heygen_request, load_state, save_state, OUTPUT_DIR, estimate_cost, now

POLL_EVERY_S = 20
MAX_WAIT_S = 30 * 60


def main():
    state = load_state()
    video_id = state.get("video_id")
    if not video_id:
        print("STOP: no video_id in proof/output/state.json — run step 3 with --live first.")
        sys.exit(2)

    started = time.time()
    while True:
        result = heygen_request("GET", f"/v1/video_status.get?video_id={video_id}")
        data = result.get("data") or {}
        status = data.get("status")
        elapsed = int(time.time() - started)
        print(f"[{elapsed:4d}s] status={status}")
        if status == "completed":
            break
        if status == "failed":
            print("STOP: HeyGen reported the generation as failed:")
            print(json.dumps(data.get("error"), indent=2))
            sys.exit(1)
        if elapsed > MAX_WAIT_S:
            print(f"STOP: still not finished after {MAX_WAIT_S // 60} minutes. "
                  "The video_id is saved in state.json — run this step again later.")
            sys.exit(1)
        time.sleep(POLL_EVERY_S)

    video_url = data.get("video_url")
    duration = data.get("duration")
    if not video_url:
        print("STOP: completed, but the reply has no video_url:")
        print(json.dumps(data, indent=2)[:800])
        sys.exit(1)

    out_file = OUTPUT_DIR / "proof_video.mp4"
    print(f"Downloading video -> {out_file}")
    with urllib.request.urlopen(video_url, timeout=600) as resp, open(out_file, "wb") as f:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)

    engine = state.get("engine_for_cost_estimate", "avatar_iii")
    cost = estimate_cost(float(duration), engine) if duration else None
    report = {
        "video_id": video_id,
        "status": "completed",
        "finished_at": now(),
        "duration_seconds": duration,
        "render_wait_seconds": int(time.time() - started),
        "file": str(out_file),
        "file_size_bytes": out_file.stat().st_size,
        "engine_for_cost_estimate": engine,
        "estimated_cost_usd": cost,
        "cost_note": "Estimate only: duration x published per-minute rate for the engine. "
                     "Real charge is in the HeyGen dashboard billing history.",
    }
    (OUTPUT_DIR / "result.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    save_state({"result": report})
    print(json.dumps(report, indent=2))
    print("\nNext (optional): step5_burn_captions.py, then step6_youtube_upload.py")


if __name__ == "__main__":
    main()
