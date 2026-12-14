#!/usr/bin/env bash
# Einmalige Einrichtung (Ubuntu/Debian). Alles Open Source, keine Konten, keine Kosten.
set -euo pipefail
cd "$(dirname "$0")"
sudo apt-get update -q
sudo apt-get install -y -q ffmpeg libcairo2-dev pkg-config fonts-inter python3-pip
pip install -q kokoro-onnx soundfile pycairo numpy
mkdir -p models
base=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
for f in kokoro-v1.0.onnx voices-v1.0.bin; do
  [ -f "models/$f" ] || curl -L -o "models/$f" "$base/$f"
done
echo "Fertig. Test: python3 make_short.py episodes/001-kings-poison.json"
