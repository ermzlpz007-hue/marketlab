# Windows: descarga las voces y las letras que usa la fabrica de videos (unos 650 MB).
# Uso, desde la carpeta video-factory:  powershell -ExecutionPolicy Bypass -File tools\descargar_modelos.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
New-Item -ItemType Directory -Force -Path assets\kokoro, assets\voices, assets\fonts | Out-Null
function Get-File($url, $dest) {
  if (Test-Path $dest) { Write-Host "Ya existe: $dest"; return }
  Write-Host "Descargando $dest ..."
  curl.exe -L --fail -o $dest $url
  if ($LASTEXITCODE -ne 0) { throw "No se pudo descargar $url" }
}
$K = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
Get-File "$K/kokoro-v1.0.onnx" "assets\kokoro\kokoro-v1.0.onnx"
Get-File "$K/voices-v1.0.bin"  "assets\kokoro\voices-v1.0.bin"
$P = "https://huggingface.co/rhasspy/piper-voices/resolve/main"
foreach ($v in @("es/es_MX/ald/medium/es_MX-ald-medium", "en/en_US/ryan/high/en_US-ryan-high")) {
  $n = Split-Path $v -Leaf
  foreach ($e in @("onnx", "onnx.json")) { Get-File "$P/$v.$e" "assets\voices\$n.$e" }
}
$F = "https://raw.githubusercontent.com/google/fonts/main/ofl"
Get-File "$F/intertight/InterTight%5Bwght%5D.ttf"        "assets\fonts\InterTight.ttf"
Get-File "$F/inter/Inter%5Bopsz,wght%5D.ttf"             "assets\fonts\Inter.ttf"
Get-File "$F/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf"  "assets\fonts\JetBrainsMono.ttf"
Write-Host "Listo."
