# Paketleme ön incelemesi

Komutları proje kökünde çalıştır. Her çalıştırma için yeni bir geçici klasör kullanılır. Mevcut geliştirme ortamı, modeller ve paket çıktıları üzerinde silme veya paket kaldırma işlemi gerekmez.

## 1. Temiz paket ölçümü

### Windows PowerShell

```powershell
$audit = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ("lumen-audit-" + [guid]::NewGuid()))
$base = if (Test-Path '.venv/Scripts/python.exe') { '.venv/Scripts/python.exe' } else { 'python' }
& $base packaging/audit_bundle.py | Set-Content -Encoding utf8 (Join-Path $audit.FullName 'development.json')
& $base -m venv (Join-Path $audit.FullName 'venv')
if ($LASTEXITCODE -ne 0) { throw 'Sanal ortam oluşturulamadı.' }
$auditPython = Join-Path $audit.FullName 'venv/Scripts/python.exe'
& $auditPython -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw 'Bağımlılık kurulumu başarısız.' }
& $auditPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Bağımlılık kontrolü başarısız.' }
& $auditPython -m PyInstaller --noconfirm --clean --workpath (Join-Path $audit.FullName 'build') --distpath (Join-Path $audit.FullName 'dist') lumen.spec
if ($LASTEXITCODE -ne 0) { throw 'Paket ölçümü için derleme başarısız.' }
$bundle = Join-Path $audit.FullName 'dist/Lumen'
& $auditPython packaging/audit_bundle.py --bundle $bundle | Set-Content -Encoding utf8 (Join-Path $audit.FullName 'baseline.json')
& $auditPython -m PyInstaller.utils.cliutils.archive_viewer -l -r (Join-Path $bundle 'Lumen.exe') | Set-Content -Encoding utf8 (Join-Path $audit.FullName 'archive.txt')
$audit.FullName
```

### Linux Mint

Önce Mint sürümündeki `libmpv2` veya `libmpv1` paketini, `python3-venv`, `ffmpeg` ve `libxcb-cursor0` paketlerini hazırla. Ölçümü desteklemeyi hedeflediğin en eski Mint sürümünde al.

```bash
set -e
audit_dir=$(mktemp -d "${TMPDIR:-/tmp}/lumen-audit.XXXXXX")
python3 -m venv "$audit_dir/venv"
audit_python="$audit_dir/venv/bin/python"
"$audit_python" -m pip install -r requirements-build.txt
"$audit_python" -m pip check
"$audit_python" -m PyInstaller --noconfirm --clean --workpath "$audit_dir/build" --distpath "$audit_dir/dist" lumen.spec
"$audit_python" packaging/audit_bundle.py --bundle "$audit_dir/dist/Lumen" > "$audit_dir/baseline.json"
"$audit_python" -m PyInstaller.utils.cliutils.archive_viewer -l -r "$audit_dir/dist/Lumen/Lumen" > "$audit_dir/archive.txt"
printf '%s\n' "$audit_dir"
```

## 2. Temizlik adaylarını karşılaştır

- `development.json` ve `baseline.json` içindeki `installed_review_candidates` alanı yorumlayıcıda bulunan adayları gösterir. Pakete gerçekten girip girmediklerini `baseline.json` dosya listesi ve `archive.txt` ile doğrula.
- `legacy_references` alanı eski arka uçlara ve işçiye ait statik içe aktarmaları ve spec kayıtlarını gösterir. Dinamik çağrılar için ayrıca aşağıdaki aramayı ve PyInstaller'ın `build/lumen` altında oluşturduğu `xref-lumen.html` ile `warn-lumen.txt` dosyalarını incele.
- Geliştirme ortamındaki Torch, Transformers ve ek Qt paketlerini tek tek kaldırmak yerine yeni ortamı `requirements-build.txt` üzerinden üret. PySide6 Essentials, PyAV, ONNX Runtime, Whisper VAD verisi ve SentencePiece DLL'lerini işlev testleriyle doğrula.
- Harici araçlar için temel ölçüm aynı spec üzerinden alınır. Windows'ta dağıtım `tools/` veya `cuda/` içeriyorsa bunları ayrıca ölç ve karşılaştırmada aynı kapsamı kullan.

```text
rg -n --glob '*.py' --glob '*.spec' -- 'web_backend|vlc_backend|live_worker|--subtrans-worker|import_module|find_spec' app main.py lumen.spec
```

Sonraki aşamada her aday ayrı değişiklik olarak denenir. Windows ve Mint temel ölçümlerine karşı paket boyutunu karşılaştır ve oynatma, metin çevirisi, tam ve canlı ses çevirisi ile model indirme yollarını sınamadan dosya kaldırma kararını kesinleştirme.
