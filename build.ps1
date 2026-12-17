<#
  Build YFT Downloader menjadi .exe (PyInstaller, mode folder / onedir).

  Pemakaian (PowerShell, di folder project):
      .\build.ps1                 # build + salin ffmpeg ke bin\
      .\build.ps1 -YtDlpExe       # + unduh yt-dlp.exe portable ke bin\ (tidak butuh Python)
      .\build.ps1 -Shortcut       # + buat shortcut di Desktop
      .\build.ps1 -NoFfmpeg       # jangan salin ffmpeg (pakai ffmpeg dari PATH)

  Hasil:  dist\YFT Downloader\YFT Downloader.exe
#>
param(
    [switch]$YtDlpExe,
    [switch]$Shortcut,
    [switch]$NoFfmpeg
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
$name = "YFT Downloader"
$dist = Join-Path $PSScriptRoot "dist\$name"

Write-Host "==> Memastikan dependency terpasang..." -ForegroundColor Cyan
py -m pip install -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install gagal" }

Write-Host "==> Menjalankan PyInstaller..." -ForegroundColor Cyan
py -m PyInstaller --noconfirm --clean --windowed `
    --name "$name" `
    --icon "assets\icon.ico" `
    --add-data "assets;assets" `
    --collect-data customtkinter `
    --collect-all tkinterdnd2 `
    --exclude-module yt_dlp `
    --paths "." `
    "src\main.py"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller gagal" }

$bin = Join-Path $dist "bin"
New-Item -ItemType Directory -Force -Path $bin | Out-Null

if (-not $NoFfmpeg) {
    $ff = Get-Command ffmpeg -ErrorAction SilentlyContinue
    if ($ff) {
        $ffDir = Split-Path $ff.Source
        foreach ($exe in "ffmpeg.exe", "ffprobe.exe") {
            $src = Join-Path $ffDir $exe
            if (Test-Path $src) { Copy-Item $src $bin -Force; Write-Host "    + bin\$exe" }
        }
    } else {
        Write-Host "    ! ffmpeg tidak ada di PATH; taruh ffmpeg.exe & ffprobe.exe manual di $bin" -ForegroundColor Yellow
    }
}

if ($YtDlpExe) {
    Write-Host "==> Mengunduh yt-dlp.exe portable..." -ForegroundColor Cyan
    Invoke-WebRequest "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe" `
        -OutFile (Join-Path $bin "yt-dlp.exe")
    Write-Host "    + bin\yt-dlp.exe"
}

if ($Shortcut) {
    $lnk = Join-Path ([Environment]::GetFolderPath("Desktop")) "$name.lnk"
    $shell = New-Object -ComObject WScript.Shell
    $s = $shell.CreateShortcut($lnk)
    $s.TargetPath = Join-Path $dist "$name.exe"
    $s.WorkingDirectory = $dist
    $s.IconLocation = Join-Path $dist "$name.exe"
    $s.Save()
    Write-Host "    + Shortcut Desktop: $lnk"
}

Write-Host ""
Write-Host "Selesai! Jalankan: $dist\$name.exe" -ForegroundColor Green
