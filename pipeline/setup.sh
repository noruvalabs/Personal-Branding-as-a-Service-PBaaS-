#!/usr/bin/env bash
# PBaaS hybrid pipeline — one-time local setup.
# Creates pipeline/.venv (piper-tts + pillow), downloads the free Piper
# voice model into pipeline/assets/, and copies the avatar face photo
# from the proven Wav2Lip test install if it is present.
set -euo pipefail
cd "$(dirname "$0")"

mkdir -p .tmp assets output

if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
# This VM has a tiny /tmp tmpfs; keep pip's scratch on the workspace disk.
TMPDIR="$PWD/.tmp" .venv/bin/pip install --no-cache-dir -r requirements.txt

MODEL="en_US-ryan-medium"
if [ ! -f "assets/${MODEL}.onnx" ]; then
  echo "Downloading Piper voice model (${MODEL})..."
  curl -L -o "assets/${MODEL}.onnx" \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/medium/${MODEL}.onnx"
  curl -L -o "assets/${MODEL}.onnx.json" \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/medium/${MODEL}.onnx.json"
fi

FACE_SRC="$HOME/workspace/opensource-test/wav2lip/face.jpg"
if [ ! -f assets/face.jpg ] && [ -f "$FACE_SRC" ]; then
  cp "$FACE_SRC" assets/face.jpg
  echo "Copied avatar face photo from the Wav2Lip test install."
fi

echo "Setup done. Run:  .venv/bin/python run.py --topic \"your topic\""
