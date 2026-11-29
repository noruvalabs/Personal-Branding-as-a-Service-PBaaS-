"""Step 6 (optional) — Upload the proof video to YouTube as PRIVATE.

Proof rule: this script can only upload with privacyStatus=private.
Never change that here — public publishing belongs to the real product,
after the Google API audit and quota increase.

Setup (one time, see proof/README.md):
  pip install -r requirements.txt
  Put your Google OAuth client file at proof/client_secret.json
  (Google Cloud Console -> APIs & Services -> Credentials -> Desktop app).
First run opens a browser for you to sign in to YOUR YouTube channel.

Usage:  python3 step6_youtube_upload.py [--file proof/output/proof_video_captioned.mp4]
"""
import argparse
import sys
from pathlib import Path
from lib import PROOF_DIR, OUTPUT_DIR

TITLE = "PBaaS Week 0 proof (private test)"
DESCRIPTION = ("Private proof-of-pipeline upload from PBaaS. "
               "This video contains AI-generated (synthetic) content.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(OUTPUT_DIR / "proof_video.mp4"))
    args = ap.parse_args()

    video = Path(args.file)
    if not video.exists():
        print(f"STOP: video file not found: {video} — run step 4 (and 5) first.")
        sys.exit(2)

    try:
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
    except ImportError:
        print("STOP: Google libraries are not installed.")
        print("Run:  pip install -r requirements.txt")
        sys.exit(2)

    secret = PROOF_DIR / "client_secret.json"
    if not secret.exists():
        print("STOP: proof/client_secret.json not found.")
        print("Create a Desktop OAuth client in Google Cloud Console, enable the")
        print("YouTube Data API v3, download the JSON, and save it at that path.")
        sys.exit(2)

    scopes = ["https://www.googleapis.com/auth/youtube.upload"]
    token_file = PROOF_DIR / "youtube_token.json"
    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), scopes)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(secret), scopes)
            creds = flow.run_local_server(port=0)
        token_file.write_text(creds.to_json(), encoding="utf-8")

    youtube = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": TITLE,
            "description": DESCRIPTION,
            "tags": ["pbaas", "proof", "ai-avatar"],
            "categoryId": "27",  # Education
        },
        # Hard-coded for the proof. Do not parameterise.
        "status": {"privacyStatus": "private", "selfDeclaredMadeWithSyntheticContent": True},
    }
    media = MediaFileUpload(str(video), mimetype="video/mp4", resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Uploading... {int(status.progress() * 100)}%")
    video_id = response["id"]
    print(f"\nUploaded (PRIVATE): https://www.youtube.com/watch?v={video_id}")
    print("Check it in YouTube Studio, then delete it if you don't need it.")
    print("Reminder: one upload costs ~1,600 of the project's 10,000 daily quota units.")


if __name__ == "__main__":
    main()
