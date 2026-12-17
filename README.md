# YFT Downloader

Aplikasi desktop Windows untuk download video/audio dari YouTube, TikTok, Instagram, Facebook, X, dan situs lain (lewat **yt-dlp**), plus hapus metadata/label CapCut (lewat **ffmpeg**). Semua dengan klik, tanpa membuka CMD.

## Fitur

| Menu | Fungsi | Command asli |
| --- | --- | --- |
| Download → **Video Max** | Kualitas tertinggi (s.d. 4K) + audio terbaik → `.mp4` | `yt-dlp -f "bv*+ba/b" --merge-output-format mp4` |
| Download → **Video Editing Safe** | Kualitas tertinggi tanpa AV1 (VP9/H.264) + AAC → `.mp4` | `yt-dlp -f "bv*[vcodec!*=av01]+ba[ext=m4a]/bv*+ba/b" --merge-output-format mp4` |
| Download → **Audio Saja** | Ekstrak audio ke MP3 / FLAC / WAV / M4A / OPUS | `yt-dlp -x --audio-format ... --audio-quality ...` |
| **Anti-Label CapCut** | Hapus metadata tanpa re-encode (batch, drag & drop, pilih folder output) | `ffmpeg -i IN.mp4 -map_metadata -1 -c copy OUT.mp4` |

Fitur lain: pilih batas resolusi video (Auto/4K/2K/1080p/720p/480p/360p), banyak link sekaligus (satu per baris), antrean + progress bar (kecepatan, ETA), tombol batal, opsi auto-hapus metadata setelah download, opsi playlist, cookies browser, update yt-dlp sekali klik, mode gelap/terang.

## Menjalankan dari source

```powershell
py -m pip install -r requirements.txt
py src\main.py
```

## Build menjadi .exe

```powershell
.\build.ps1              # hasil: dist\YFT Downloader\YFT Downloader.exe (+ bin\ffmpeg.exe, bin\ffprobe.exe)
.\build.ps1 -Shortcut    # sekalian buat shortcut di Desktop
.\build.ps1 -YtDlpExe    # sekalian unduh yt-dlp.exe portable ke bin\ (agar tidak butuh Python)
```

Kalau PowerShell menolak menjalankan script: `powershell -ExecutionPolicy Bypass -File .\build.ps1`

Folder `dist\YFT Downloader\` bisa dipindah ke mana saja (mis. `D:\Apps\`). Jangan pisahkan `.exe` dari folder `_internal\` dan `bin\`.

## Cara kerja mesin download

`yt-dlp` dijalankan sebagai proses terpisah (tanpa jendela CMD), **tidak** dibundel ke dalam `.exe`, jadi bisa di-update kapan saja lewat **Pengaturan → Cek & Update yt-dlp** tanpa build ulang.

Urutan pencarian (mode *Otomatis*):
1. `bin\yt-dlp.exe` di samping aplikasi (update: `yt-dlp -U`)
2. Python yang punya modul `yt_dlp` (`py -m yt_dlp`, update: `pip install -U --pre yt-dlp[default]`)
3. `yt-dlp` di PATH

ffmpeg dicari di `bin\ffmpeg.exe` lalu PATH.

## Troubleshooting

- **Download YouTube/TikTok tiba-tiba gagal** → Pengaturan → *Cek & Update yt-dlp*.
- **Video private / age-restricted / butuh login** → Pengaturan → *Cookies Browser* (Firefox paling stabil; tutup Chrome/Edge saat download).
- **Detail error** → menu *Log* (berisi command lengkap yang dijalankan).
- Pengaturan tersimpan di `%APPDATA%\YFT Downloader\config.json`.

## Struktur

```
src/
  main.py               entry point
  config.py             config.json + path helper
  core/presets.py       3 preset download (mapping 1:1 command asli)
  core/downloader.py    wrapper yt-dlp + parsing progress + antrean
  core/cleaner.py       wrapper ffmpeg hapus metadata
  core/updater.py       update yt-dlp
  core/tools.py         deteksi yt-dlp/ffmpeg, subprocess tanpa jendela
  ui/                   CustomTkinter (Download, Anti-Label CapCut, Pengaturan, Log)
assets/icon.ico         icon aplikasi
build.ps1               script build PyInstaller
```
