#!/bin/bash
# One-time setup for rendering Shorts: a Python venv with Kokoro TTS and the
# voice model (downloaded from the kokoro-onnx GitHub releases, ~120 MB).
# Installs into shorts/.venv and shorts/.models (both git-ignored).
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q kokoro-onnx soundfile
fi
mkdir -p .models
B=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
for f in kokoro-v1.0.int8.onnx voices-v1.0.bin; do
  [ -s ".models/$f" ] || curl -sSfL -o ".models/$f" "$B/$f"
done
command -v ffmpeg >/dev/null || echo "warning: ffmpeg not found; install it before rendering" >&2
echo "ready"
