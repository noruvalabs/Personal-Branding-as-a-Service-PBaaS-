#!/usr/bin/env python3
"""
avatar.py — AvatarProvider for the PBaaS hybrid pipeline.

An AvatarProvider renders ONE short talking-head clip for one avatar
block, lip-synced to that block's piece of the single narration.

Providers:
  * wav2lip (default, free): the proven CPU setup from Dec 2026 —
    Wav2Lip (official repo) running on this VM with Sazzad's photo.
    Honest limits: the head is FROZEN (single still photo — no head
    movement, no blinking), the mouth region is softer/blurrier than
    the rest of the face, and Wav2Lip's licence prohibits commercial
    use. It is a testing/prototyping engine, NOT the production one.
  * heygen (production): the customer's HeyGen digital twin speaks the
    block's TEXT in the twin's cloned voice (POST /v3/videos). Engine
    is pinned to avatar_iii by default — omitting the engine defaults
    to avatar_iv at roughly 8x the price, so the engine is ALWAYS set
    explicitly. Money safety: the video_id is written to a sidecar
    file before polling, so a crash/retry resumes the same paid job
    instead of paying twice. Needs HEYGEN_API_KEY + HEYGEN_AVATAR_ID
    (the twin look id); HEYGEN_VOICE_ID optional (falls back to the
    look's default_voice_id). First funded 2026-12-10 ($5 wallet) —
    spend only on deliberate, short test renders.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent
WORKSPACE = Path.home() / "workspace"

# The proven Wav2Lip install (venv + 436 MB checkpoint + s3fd weights).
# It is deliberately NOT copied into the repo (size + licence); the
# provider reuses it in place. Override with WAV2LIP_HOME if it moves.
DEFAULT_WAV2LIP_HOME = WORKSPACE / "opensource-test" / "wav2lip"


def _run(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(
            f"command failed: {' '.join(map(str, cmd))}\n{r.stderr[-2500:]}")
    return r


def default_face_image() -> Path:
    """Sazzad's photo for the avatar. Resolution order documented in README."""
    candidates = []
    if os.environ.get("PB_FACE_IMAGE"):
        candidates.append(Path(os.environ["PB_FACE_IMAGE"]))
    candidates.append(PIPELINE_DIR / "assets" / "face.jpg")
    candidates.append(DEFAULT_WAV2LIP_HOME / "face.jpg")
    for c in candidates:
        if c.exists():
            return c
    raise RuntimeError(
        "No avatar face image found. Put one at pipeline/assets/face.jpg "
        "or set PB_FACE_IMAGE.")


class AvatarProvider:
    name = "base"

    def render(self, face_image: Path, audio_wav: Path, out_mp4: Path,
               text: str | None = None) -> Path:
        raise NotImplementedError

    def warnings(self) -> list[str]:
        return []


class Wav2LipProvider(AvatarProvider):
    name = "wav2lip"

    def __init__(self, home: Path | None = None):
        self.home = Path(home or os.environ.get("WAV2LIP_HOME", DEFAULT_WAV2LIP_HOME))
        self.python = self.home / "venv" / "bin" / "python"
        self.repo = self.home / "repo"
        self.checkpoint = self.repo / "checkpoints" / "wav2lip_gan.pth"

    def warnings(self) -> list[str]:
        return ["Avatar provider 'wav2lip': head is frozen (single still "
                "photo), mouth area is soft/blurry, and Wav2Lip's licence "
                "prohibits commercial use — testing/prototyping only."]

    def _check_setup(self):
        for p, what in [(self.python, "wav2lip venv python"),
                        (self.repo / "inference.py", "wav2lip repo"),
                        (self.checkpoint, "wav2lip_gan.pth checkpoint")]:
            if not p.exists():
                raise RuntimeError(
                    f"Wav2Lip setup incomplete: missing {what} at {p}. "
                    f"Expected the proven install under {self.home}.")

    def render(self, face_image: Path, audio_wav: Path, out_mp4: Path,
               text: str | None = None) -> Path:
        self._check_setup()
        # Wav2Lip works best with 16 kHz mono audio.
        audio16k = out_mp4.with_suffix(".16k.wav")
        _run(["ffmpeg", "-y", "-v", "error", "-i", str(audio_wav),
              "-ar", "16000", "-ac", "1", str(audio16k)])
        _run([str(self.python), "inference.py",
              "--checkpoint_path", str(self.checkpoint),
              "--face", str(face_image),
              "--audio", str(audio16k),
              "--outfile", str(out_mp4),
              "--pads", "0", "10", "0", "0"],
             cwd=str(self.repo))
        if not out_mp4.exists():
            raise RuntimeError(f"wav2lip did not produce {out_mp4}")
        return out_mp4


class HeyGenProvider(AvatarProvider):
    """Production engine: HeyGen digital twin via POST /v3/videos.

    Text-driven: the twin speaks the block text in its cloned voice.
    (The B-roll blocks still narrate with the pipeline voice provider;
    matching that narration to the twin's voice is a separate wiring
    step — until then the voice switch is audible and reported.)

    Money safety, because the wallet is small:
      * engine pinned to avatar_iii (the v3 default, avatar_iv, costs
        roughly 8x more) — never omitted;
      * the look is fetched first (free) to confirm it supports the
        engine and to resolve the twin's default voice;
      * the paid job's video_id is saved to a sidecar file BEFORE
        polling — a retry with the same output path resumes that job
        instead of creating (and paying for) a second one.
    """

    name = "heygen"
    base = "https://api.heygen.com"

    def __init__(self):
        self.api_key = os.environ.get("HEYGEN_API_KEY", "").strip()
        self.avatar_id = os.environ.get("HEYGEN_AVATAR_ID", "").strip()
        self.voice_id = os.environ.get("HEYGEN_VOICE_ID", "").strip()
        self.engine = os.environ.get("HEYGEN_ENGINE", "avatar_iii").strip()
        self.poll_seconds = float(os.environ.get("HEYGEN_POLL_SECONDS", "10"))
        self.timeout_seconds = float(
            os.environ.get("HEYGEN_TIMEOUT_SECONDS", "900"))

    def warnings(self) -> list[str]:
        return [
            f"Avatar provider 'heygen' SPENDS API credits (engine "
            f"{self.engine}; avatar_iii is about $0.60 per avatar-minute, "
            f"avatar_iv roughly 8x that). Avatar blocks use the twin's "
            f"cloned voice; B-roll narration still uses the pipeline "
            f"voice provider, so the voice switch is audible until the "
            f"voice step is wired to the same clone."]

    # -- HTTP helpers -----------------------------------------------------
    def _request(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            self.base + path, data=data, method=method,
            headers={"X-Api-Key": self.api_key,
                     "Content-Type": "application/json",
                     "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) "
                                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                                    "Chrome/124.0 Safari/537.36")})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as e:
            try:
                detail = e.read().decode("utf-8", "replace")[:300]
            except Exception:
                detail = ""
            raise RuntimeError(
                f"HeyGen API HTTP {e.code} on {method} {path}: "
                f"{detail or e.reason}") from e

    def _resolve_voice_and_check_engine(self) -> str:
        """Free pre-flight: confirm the look supports our engine and
        resolve the twin's default voice if none was configured."""
        data = self._request(
            "GET", "/v3/avatars/looks?avatar_type=digital_twin"
                   "&ownership=private&limit=50").get("data") or []
        looks = data if isinstance(data, list) else data.get("looks", [])
        look = next((l for l in looks if l.get("id") == self.avatar_id),
                    None)
        if look is None:
            raise RuntimeError(
                "HEYGEN_AVATAR_ID was not found among this workspace's "
                "digital twin looks — check the id (and that twin "
                "training + consent are complete) before spending.")
        engines = look.get("supported_api_engines") or []
        if engines and self.engine not in engines:
            raise RuntimeError(
                f"This twin look does not support engine "
                f"'{self.engine}' (supported: {engines}). Refusing to "
                f"fall back to a pricier engine automatically — set "
                f"HEYGEN_ENGINE deliberately if you accept the cost.")
        voice_id = self.voice_id or look.get("default_voice_id") or ""
        if not voice_id:
            raise RuntimeError(
                "No voice for the twin: set HEYGEN_VOICE_ID or finish "
                "the twin's voice clone so the look has a default voice.")
        return voice_id

    # -- render -------------------------------------------------------------
    def render(self, face_image: Path, audio_wav: Path, out_mp4: Path,
               text: str | None = None) -> Path:
        if not self.api_key:
            raise RuntimeError(
                "HEYGEN_API_KEY is not set — the heygen avatar provider "
                "cannot run (and no video was faked).")
        if not self.avatar_id:
            raise RuntimeError(
                "HEYGEN_AVATAR_ID is not set — create the digital twin "
                "first (website avatar flow), then set its look id.")
        if not text or not text.strip():
            raise RuntimeError(
                "HeyGen avatar blocks are text-driven and need the "
                "block text; none was passed.")

        sidecar = out_mp4.with_suffix(".heygen.json")
        video_id = None
        if sidecar.exists():
            try:
                video_id = json.loads(sidecar.read_text()).get("video_id")
            except (ValueError, OSError):
                video_id = None

        if not video_id:
            voice_id = self._resolve_voice_and_check_engine()
            created = self._request("POST", "/v3/videos", {
                "type": "avatar",
                "avatar_id": self.avatar_id,
                "script": text.strip(),
                "voice_id": voice_id,
                "engine": {"type": self.engine},
                "resolution": "720p",
                "aspect_ratio": "9:16",
                "title": f"PBaaS block {out_mp4.stem}",
                "callback_id": out_mp4.stem,
            }).get("data") or {}
            video_id = created.get("video_id")
            if not video_id:
                raise RuntimeError(
                    f"HeyGen create-video returned no video_id: {created}")
            # Record the paid job BEFORE polling: a crash from here on
            # must resume this job, never pay for a second one.
            sidecar.write_text(json.dumps(
                {"video_id": video_id, "engine": self.engine,
                 "avatar_id": self.avatar_id}, indent=2))

        deadline = time.time() + self.timeout_seconds
        while True:
            data = self._request(
                "GET", f"/v3/videos/{video_id}").get("data") or {}
            status = data.get("status")
            if status == "completed":
                url = data.get("video_url")
                if not url:
                    raise RuntimeError(
                        f"HeyGen video {video_id} completed but returned "
                        f"no video_url.")
                # Presigned URLs expire — download immediately.
                req = urllib.request.Request(url, headers={
                    "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) "
                                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                                   "Chrome/124.0 Safari/537.36")})
                with urllib.request.urlopen(req, timeout=300) as resp:
                    out_mp4.write_bytes(resp.read())
                if not out_mp4.exists() or out_mp4.stat().st_size == 0:
                    raise RuntimeError(
                        f"HeyGen video {video_id} download produced no "
                        f"file at {out_mp4}.")
                return out_mp4
            if status == "failed":
                raise RuntimeError(
                    f"HeyGen video {video_id} failed: "
                    f"{data.get('failure_code')} "
                    f"{data.get('failure_message')}".strip())
            if time.time() > deadline:
                raise RuntimeError(
                    f"HeyGen video {video_id} still '{status}' after "
                    f"{self.timeout_seconds:.0f}s. The job is saved in "
                    f"{sidecar.name} — re-running resumes polling it "
                    f"instead of paying again.")
            time.sleep(self.poll_seconds)


def get_provider(name: str = "wav2lip") -> AvatarProvider:
    if name == "wav2lip":
        return Wav2LipProvider()
    if name == "heygen":
        return HeyGenProvider()
    raise ValueError(f"unknown avatar provider: {name}")
