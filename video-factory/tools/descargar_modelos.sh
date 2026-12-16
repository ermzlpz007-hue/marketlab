#!/usr/bin/env bash
# Descarga las voces y las letras que usa la fábrica de videos (unos 650 MB en total).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p assets/kokoro assets/voices assets/fonts
K=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
[ -f assets/kokoro/kokoro-v1.0.onnx ] || curl -L -o assets/kokoro/kokoro-v1.0.onnx "$K/kokoro-v1.0.onnx"
[ -f assets/kokoro/voices-v1.0.bin ]  || curl -L -o assets/kokoro/voices-v1.0.bin  "$K/voices-v1.0.bin"
P=https://huggingface.co/rhasspy/piper-voices/resolve/main
for v in es/es_MX/ald/medium/es_MX-ald-medium en/en_US/ryan/high/en_US-ryan-high; do
  n=$(basename "$v")
  for e in onnx onnx.json; do [ -f "assets/voices/$n.$e" ] || curl -L -o "assets/voices/$n.$e" "$P/$v.$e"; done
done
F=https://raw.githubusercontent.com/google/fonts/main/ofl
[ -f assets/fonts/InterTight.ttf ]    || curl -L -o assets/fonts/InterTight.ttf    "$F/intertight/InterTight%5Bwght%5D.ttf"
[ -f assets/fonts/Inter.ttf ]         || curl -L -o assets/fonts/Inter.ttf         "$F/inter/Inter%5Bopsz,wght%5D.ttf"
[ -f assets/fonts/JetBrainsMono.ttf ] || curl -L -o assets/fonts/JetBrainsMono.ttf "$F/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf"
echo "Listo."
