"""Step 1 — List the avatars and voices on the HeyGen account.

Run this AFTER creating your digital twin in the HeyGen dashboard
(see proof/README.md). It prints the avatar_id and voice_id you need for
step 3, and saves the full lists to proof/output/assets.json.

Usage:  python3 step1_list_assets.py
"""
import json
from lib import heygen_request, OUTPUT_DIR


def main():
    avatars = heygen_request("GET", "/v2/avatars")
    voices = heygen_request("GET", "/v2/voices")

    avatar_list = (avatars.get("data") or {}).get("avatars") or []
    voice_list = (voices.get("data") or {}).get("voices") or []

    print(f"Avatars found: {len(avatar_list)}")
    for a in avatar_list:
        print(f"  avatar_id={a.get('avatar_id')}  name={a.get('avatar_name')}  gender={a.get('gender')}")

    print(f"\nVoices found: {len(voice_list)}")
    for v in voice_list[:40]:
        print(f"  voice_id={v.get('voice_id')}  name={v.get('name')}  language={v.get('language')}  gender={v.get('gender')}")
    if len(voice_list) > 40:
        print(f"  ... and {len(voice_list) - 40} more (full list in output/assets.json)")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "assets.json").write_text(
        json.dumps({"avatars": avatar_list, "voices": voice_list}, indent=2), encoding="utf-8"
    )
    print("\nSaved: proof/output/assets.json")
    print("Next: copy YOUR avatar_id and its cloned voice_id into step 3.")


if __name__ == "__main__":
    main()
