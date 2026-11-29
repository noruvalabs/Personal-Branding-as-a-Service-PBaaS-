"""Step 2 — Generate one short video script from a business profile.

Uses the OpenAI API (gpt-4o-mini) if OPENAI_API_KEY is set. If not, it stops
with a clear message — write the script by hand into output/script.txt
instead (sample_script.txt shows the target length: ~60-90 seconds spoken).

Usage:  python3 step2_make_script.py [profile.json]
"""
import json
import sys
import urllib.request
import urllib.error
from pathlib import Path
from lib import load_env, OUTPUT_DIR, PROOF_DIR
import os


def main():
    profile_path = Path(sys.argv[1]) if len(sys.argv) > 1 else PROOF_DIR / "sample_profile.json"
    profile = json.loads(profile_path.read_text(encoding="utf-8"))

    load_env()
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        print("STOP: OPENAI_API_KEY is not set, so no script was generated.")
        print("Either add the key to .env.local, or write the script yourself")
        print("into proof/output/script.txt (see sample_script.txt for length).")
        sys.exit(2)

    prompt = (
        "Write a spoken video script for a personal-brand video. "
        "Length: 130-180 words (about 60-90 seconds spoken). "
        "Tone: confident, simple English, no hype, no emojis, no stage directions. "
        "Start with a strong first line (a hook), give 3 practical points, "
        "end with one soft call to action.\n\n"
        f"Speaker profile:\n{json.dumps(profile, indent=2)}"
    )
    body = {
        "model": "gpt-4o-mini",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(body).encode(), method="POST",
    )
    req.add_header("Authorization", f"Bearer {key}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        print(f"STOP: OpenAI returned HTTP {e.code}")
        print(e.read().decode(errors="replace")[:500])
        sys.exit(1)

    script = data["choices"][0]["message"]["content"].strip()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "script.txt").write_text(script, encoding="utf-8")
    print(script)
    print(f"\nSaved: proof/output/script.txt  ({len(script.split())} words)")


if __name__ == "__main__":
    main()
