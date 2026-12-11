#!/usr/bin/env python3
"""
voice.py — VoiceProvider for the PBaaS hybrid pipeline.

ONE voice narrates the whole video (Sazzad's rule): the avatar blocks
lip-sync to their piece of that single narration, and the B-roll blocks
play their piece as voice-over. Every provider therefore returns one
wav per script block, all from the same voice/source.

Providers:
  * piper (default, free): local Piper TTS (en_US-ryan-medium).
    !!! PLACEHOLDER VOICE — a generic male TTS voice, NOT Sazzad's
    clone. It exists so the full pipeline can be tested end to end
    today. The report always labels it as a placeholder.
  * file: a user-provided FULL narration wav (e.g. a Chatterbox clone
    recorded on Colab). The file is cut into blocks with splitter's
    audio plan (cumulative word-share timings).
  * chatterbox: the real target free clone engine. Implemented, but
    guarded: on this VM Chatterbox could not be installed (documented
    failures, Dec 2026) and it needs a GPU-capable environment. If it
    is unavailable it raises a clear error — it NEVER fakes audio.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from splitter import audio_plan

PIPELINE_DIR = Path(__file__).resolve().parent
WORKSPACE = Path.home() / "workspace"

# Proven local installs from the Dec 2026 tests (used only as fallbacks;
# the preferred home is pipeline/.venv + pipeline/assets — see setup.sh).
_FALLBACK_PIPER_PYTHONS = [
    WORKSPACE / "opensource-test" / "hybrid-demo" / "ttsvenv" / "bin" / "python",
]
_FALLBACK_PIPER_MODELS = [
    WORKSPACE / "opensource-test" / "hybrid-demo" / "work" / "ryan.onnx",
]


def wav_duration(path: str | Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(map(str, cmd))}\n{r.stderr[-2000:]}")
    return r


class VoiceProvider:
    name = "base"
    is_placeholder = False

    def synthesize_blocks(self, blocks, workdir: Path) -> list[dict]:
        """Return [{index, wav, duration}] — one wav per block, same voice."""
        raise NotImplementedError

    def warnings(self) -> list[str]:
        return []


# ---------------------------------------------------------------------------
class PiperProvider(VoiceProvider):
    name = "piper"
    is_placeholder = True

    def warnings(self) -> list[str]:
        return ["Voice provider 'piper' is a PLACEHOLDER generic TTS voice "
                "(en_US-ryan-medium) — it is NOT Sazzad's cloned voice. "
                "Swap in the 'file' or 'chatterbox' provider for the real clone."]

    def _find_python(self) -> str:
        candidates = []
        if os.environ.get("PIPER_PYTHON"):
            candidates.append(os.environ["PIPER_PYTHON"])
        candidates.append(str(PIPELINE_DIR / ".venv" / "bin" / "python"))
        candidates += [str(p) for p in _FALLBACK_PIPER_PYTHONS]
        for cand in candidates:
            if cand and Path(cand).exists():
                r = subprocess.run([cand, "-c", "import piper"],
                                   capture_output=True)
                if r.returncode == 0:
                    return cand
        raise RuntimeError(
            "Piper TTS not found. Run pipeline/setup.sh to create pipeline/.venv "
            "with piper-tts installed.")

    def _find_model(self) -> Path:
        candidates = []
        if os.environ.get("PIPER_MODEL"):
            candidates.append(Path(os.environ["PIPER_MODEL"]))
        candidates.append(PIPELINE_DIR / "assets" / "en_US-ryan-medium.onnx")
        candidates += _FALLBACK_PIPER_MODELS
        for cand in candidates:
            if cand.exists():
                return cand
        raise RuntimeError(
            "Piper voice model (en_US-ryan-medium.onnx) not found. "
            "Run pipeline/setup.sh to download it into pipeline/assets/.")

    def synthesize_blocks(self, blocks, workdir: Path) -> list[dict]:
        python = self._find_python()
        model = self._find_model()
        out = []
        for b in blocks:
            wav = workdir / f"block{b.index}.wav"
            r = subprocess.run(
                [python, "-m", "piper", "-m", str(model), "-f", str(wav)],
                input=b.text, capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError(f"piper failed on block {b.index}:\n{r.stderr[-2000:]}")
            out.append({"index": b.index, "wav": str(wav),
                        "duration": round(wav_duration(wav), 3)})
        return out


# ---------------------------------------------------------------------------
class FileProvider(VoiceProvider):
    """Cut one full narration recording into per-block wavs."""

    name = "file"
    is_placeholder = False

    def __init__(self, narration_path: str):
        self.narration_path = Path(narration_path)

    def synthesize_blocks(self, blocks, workdir: Path) -> list[dict]:
        src = self.narration_path
        if not src.exists():
            raise RuntimeError(f"narration file not found: {src}")
        total = wav_duration(src)
        plan = {p["index"]: p for p in audio_plan(blocks, total)}
        out = []
        for b in blocks:
            p = plan[b.index]
            wav = workdir / f"block{b.index}.wav"
            run(["ffmpeg", "-y", "-v", "error",
                 "-ss", f"{p['start']:.3f}", "-to", f"{p['end']:.3f}",
                 "-i", str(src), "-ar", "22050", "-ac", "1", str(wav)])
            out.append({"index": b.index, "wav": str(wav),
                        "duration": round(wav_duration(wav), 3)})
        return out


# ---------------------------------------------------------------------------
class ChatterboxProvider(VoiceProvider):
    """
    Real free voice-clone engine (Resemble AI Chatterbox, MIT).
    Guarded: raises an honest error unless Chatterbox is importable AND
    a CUDA GPU is present. On this VM neither holds (install attempts
    failed in Dec 2026 — huge torch downloads kept timing out), so the
    supported way to get clone audio today is: generate it on Colab
    (where it worked) and feed it through the 'file' provider.
    """

    name = "chatterbox"
    is_placeholder = False

    def synthesize_blocks(self, blocks, workdir: Path) -> list[dict]:
        try:
            import torch  # noqa: F401
            from chatterbox.tts import ChatterboxTTS  # noqa: F401
        except Exception as e:
            raise RuntimeError(
                "Chatterbox is not available in this environment "
                f"({type(e).__name__}: {e}). It needs a GPU-capable "
                "environment (e.g. Colab/Kaggle) — install attempts on "
                "this VM failed in Dec 2026. Workaround: generate the "
                "full narration on Colab and use --voice file."
            ) from e
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError(
                "Chatterbox is installed but no CUDA GPU is available. "
                "It needs a GPU-capable environment; on CPU it is not "
                "practical for this pipeline. Use Colab + --voice file.")
        # Real call path (GPU environments only).
        from chatterbox.tts import ChatterboxTTS
        ref = os.environ.get("CHATTERBOX_REF_AUDIO", "")
        if not ref or not Path(ref).exists():
            raise RuntimeError(
                "CHATTERBOX_REF_AUDIO must point to a ~25s reference "
                "recording of the target voice for cloning.")
        model = ChatterboxTTS.from_pretrained(device="cuda")
        out = []
        for b in blocks:
            wav = workdir / f"block{b.index}.wav"
            audio = model.generate(b.text, audio_prompt_path=ref)
            import torchaudio
            torchaudio.save(str(wav), audio, model.sr)
            out.append({"index": b.index, "wav": str(wav),
                        "duration": round(wav_duration(wav), 3)})
        return out


class HeyGenVoiceProvider(VoiceProvider):
    """
    The twin's cloned voice for the WHOLE narration (single-voice rule).

    POST /v3/voices/speech {text, voice_id} -> {data: {audio_url,
    duration}}. The voice is HEYGEN_VOICE_ID, or resolved free from the
    twin look's default_voice_id (HEYGEN_AVATAR_ID) — the same voice
    the avatar blocks speak with, so B-roll narration matches.

    Money safety: each block's audio_url is saved to a sidecar before
    download; a retry in the same output dir reuses it instead of
    paying for the same speech twice. First live use 2026-12-11
    (twin 'Hemal -- 1'); TTS price per call is small vs avatar render.
    """

    name = "heygen"
    is_placeholder = False
    base = "https://api.heygen.com"

    def __init__(self):
        self.api_key = os.environ.get("HEYGEN_API_KEY", "").strip()
        self.avatar_id = os.environ.get("HEYGEN_AVATAR_ID", "").strip()
        self.voice_id = os.environ.get("HEYGEN_VOICE_ID", "").strip()

    def warnings(self) -> list[str]:
        return ["Voice provider 'heygen' SPENDS API credits per block "
                "(text-to-speech in the twin's cloned voice)."]

    def _request(self, method: str, path: str, body: dict | None = None):
        import json
        import urllib.error
        import urllib.request
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            self.base + path, data=data, method=method,
            headers={"X-Api-Key": self.api_key,
                     "Content-Type": "application/json",
                     "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) "
                                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                                    "Chrome/124.0 Safari/537.36")})
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as e:
            try:
                detail = e.read().decode("utf-8", "replace")[:300]
            except Exception:
                detail = ""
            raise RuntimeError(
                f"HeyGen API HTTP {e.code} on {method} {path}: "
                f"{detail or e.reason}") from e

    def _resolve_voice(self) -> str:
        if self.voice_id:
            return self.voice_id
        if not self.avatar_id:
            raise RuntimeError(
                "Set HEYGEN_VOICE_ID, or HEYGEN_AVATAR_ID so the twin's "
                "default voice can be resolved.")
        data = self._request(
            "GET", "/v3/avatars/looks?avatar_type=digital_twin"
                   "&ownership=private").get("data", [])
        looks = data if isinstance(data, list) else data.get("looks", [])
        look = next((l for l in looks if l.get("id") == self.avatar_id),
                    None)
        voice_id = (look or {}).get("default_voice_id") or ""
        if not voice_id:
            raise RuntimeError(
                "Could not resolve the twin's default voice — set "
                "HEYGEN_VOICE_ID explicitly.")
        self.voice_id = voice_id
        return voice_id

    def synthesize_blocks(self, blocks, workdir: Path) -> list[dict]:
        import hashlib
        import json
        import urllib.request
        if not self.api_key:
            raise RuntimeError("HEYGEN_API_KEY is not set.")
        voice_id = self._resolve_voice()
        out = []
        for b in blocks:
            wav = workdir / f"block{b.index}.wav"
            sidecar = workdir / f"block{b.index}.heygen-voice.json"
            digest = hashlib.sha256(
                f"{voice_id}\n{b.text}".encode()).hexdigest()
            audio_url = None
            if sidecar.exists():
                saved = json.loads(sidecar.read_text())
                if saved.get("digest") == digest:
                    audio_url = saved.get("audio_url")
            if not audio_url:
                resp = self._request("POST", "/v3/voices/speech",
                                     {"text": b.text,
                                      "voice_id": voice_id})
                audio_url = (resp.get("data") or {}).get("audio_url")
                if not audio_url:
                    raise RuntimeError(
                        f"HeyGen speech returned no audio_url: {resp}")
                sidecar.write_text(json.dumps(
                    {"digest": digest, "audio_url": audio_url}))
            raw = workdir / f"block{b.index}.heygen-audio"
            req = urllib.request.Request(audio_url, headers={
                "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) "
                               "AppleWebKit/537.36 (KHTML, like Gecko) "
                               "Chrome/124.0 Safari/537.36")})
            with urllib.request.urlopen(req, timeout=120) as resp:
                raw.write_bytes(resp.read())
            run(["ffmpeg", "-y", "-v", "error", "-i", str(raw),
                 "-ar", "22050", "-ac", "1", str(wav)])
            out.append({"index": b.index, "wav": str(wav),
                        "duration": round(wav_duration(wav), 3)})
        return out


def get_provider(name: str = "piper", voice_file: str | None = None) -> VoiceProvider:
    if name == "piper":
        return PiperProvider()
    if name == "heygen":
        return HeyGenVoiceProvider()
    if name == "file":
        if not voice_file:
            raise ValueError("--voice file requires --voice-file <full narration wav>")
        return FileProvider(voice_file)
    if name == "chatterbox":
        return ChatterboxProvider()
    raise ValueError(f"unknown voice provider: {name}")
