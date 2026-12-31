# Cài đặt trên Windows: .\scripts\setup.ps1 [voxcpm|chatterbox]
param([ValidateSet("voxcpm", "chatterbox")][string]$Engine)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

function Assert-LastExit { if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }

if (-not $Engine) {
    $Engine = if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) { "voxcpm" } else { "chatterbox" }
}
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Error "Chưa có uv. Cài bằng: winget install astral-sh.uv, rồi mở lại PowerShell."
}
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Error "Chưa có ffmpeg. Cài bằng: winget install Gyan.FFmpeg, rồi mở lại PowerShell."
}

Write-Host "→ Engine: $Engine"
if ($Engine -eq "chatterbox") { Write-Host "  Lưu ý: chatterbox chỉ đọc tiếng Anh." }
if (-not (Test-Path .env)) { Copy-Item .env.example .env }

Write-Host "→ Cài thư viện"
uv sync --locked --extra $Engine; Assert-LastExit
Write-Host "→ Tải model (vài GB, bị ngắt thì chạy lại để tải tiếp)"
uv run --no-sync voice-studio models download --engine $Engine; Assert-LastExit
Write-Host "→ Kiểm tra"
uv run --no-sync voice-studio doctor; Assert-LastExit

Write-Host "`nXong. Mỗi lần mở PowerShell mới, chạy: .venv\Scripts\Activate.ps1"
