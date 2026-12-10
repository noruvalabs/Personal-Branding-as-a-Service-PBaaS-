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
  * heygen (paid-later): stub that raises a clear error — the real
    production engine once the HeyGen wallet is funded. The provider
    interface is where it plugs in; nothing is faked here.
"""

from __future__ import annotations

import os
import subprocess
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

    def render(self, face_image: Path, audio_wav: Path, out_mp4: Path) -> Path:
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

    def render(self, face_image: Path, audio_wav: Path, out_mp4: Path) -> Path:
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
    """Paid-later production engine. Not wired up — raises honestly."""

    name = "heygen"

    def render(self, face_image: Path, audio_wav: Path, out_mp4: Path) -> Path:
        raise RuntimeError(
            "HeyGen avatar provider is not active yet: it needs a funded "
            "HeyGen API wallet (the free testing path uses 'wav2lip'). "
            "This stub marks the swap point — no video was faked.")


def get_provider(name: str = "wav2lip") -> AvatarProvider:
    if name == "wav2lip":
        return Wav2LipProvider()
    if name == "heygen":
        return HeyGenProvider()
    raise ValueError(f"unknown avatar provider: {name}")
