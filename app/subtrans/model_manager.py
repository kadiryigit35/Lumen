"""NLLB-200 çeviri modelinin (CTranslate2, int8) diskte yönetimi. Qt'ye bağımlı DEĞİL (worker da kullanır).

Model uygulamaya gömülmez ve açılışta indirilmez; yalnızca kullanıcı isteyince `download()` çalışır.
Hazır CTranslate2 dönüşümü indirildiği için torch/transformers gerekmez.
"""
from __future__ import annotations

import fnmatch
import os
import shutil
import threading
from pathlib import Path

from ..paths import nllb_dir
from .probe import SubtitleError

REPO_ID = "JustFrederik/nllb-200-distilled-600M-ct2-int8"   # facebook/nllb-200-distilled-600M, CT2 int8 (CC-BY-NC-4.0)
ALLOW_PATTERNS = ["config.json", "model.bin", "sentencepiece.bpe.model", "shared_vocabulary.*"]
APPROX_BYTES = 650 * 1024 * 1024
SIZE_TEXT = "yaklaşık 650 MB"


def model_dir() -> Path:
    return nllb_dir()


def _partial_dir() -> Path:
    d = nllb_dir()
    return d.with_name(d.name + ".partial")


def is_installed(d=None) -> bool:
    d = Path(d) if d else nllb_dir()
    return ((d / "model.bin").is_file() and (d / "sentencepiece.bpe.model").is_file()
            and any((d / n).is_file() for n in ("shared_vocabulary.txt", "shared_vocabulary.json")))


def _dir_bytes(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def installed_bytes() -> int:
    return _dir_bytes(nllb_dir()) if nllb_dir().exists() else 0


def remove():
    """Kurulu modeli ve yarım kalan indirmeyi sil."""
    shutil.rmtree(nllb_dir(), ignore_errors=True)
    shutil.rmtree(_partial_dir(), ignore_errors=True)


def _remote_total() -> int:
    try:
        from huggingface_hub import HfApi
        info = HfApi().model_info(REPO_ID, files_metadata=True)
        total = sum((s.size or 0) for s in info.siblings
                    if any(fnmatch.fnmatch(s.rfilename, p) for p in ALLOW_PATTERNS))
        return total or APPROX_BYTES
    except Exception:
        return APPROX_BYTES


def download(progress):
    """Modeli huggingface_hub.snapshot_download ile models/nllb-200 altına indirir.
    progress(yüzde, mesaj) çağrılır. Yarım kalan indirme (.partial) bir sonraki denemede kaldığı yerden sürer."""
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    try:
        from huggingface_hub import snapshot_download
    except ImportError as e:
        raise SubtitleError(f"huggingface_hub yüklenemedi: {e}")

    target, tmp = nllb_dir(), _partial_dir()
    tmp.parent.mkdir(parents=True, exist_ok=True)
    progress(1, "Sunucuya bağlanılıyor…")
    total = _remote_total()

    # snapshot_download dosya başına ilerleme vermez; indirilen baytları geçici klasörden ölçeriz
    stop = threading.Event()

    def watch():
        while not stop.wait(0.5):
            done = _dir_bytes(tmp) if tmp.exists() else 0
            progress(min(99, max(1, int(done * 100 / total))), f"{done / 1e6:.0f} / {total / 1e6:.0f} MB")

    t = threading.Thread(target=watch, daemon=True)
    t.start()
    try:
        snapshot_download(repo_id=REPO_ID, local_dir=str(tmp), allow_patterns=ALLOW_PATTERNS)
    except Exception as e:
        raise SubtitleError(f"Model indirilemedi: {e}")
    finally:
        stop.set()
        t.join(1)

    if not is_installed(tmp):
        raise SubtitleError("İndirilen model eksik görünüyor; lütfen tekrar deneyin.")
    shutil.rmtree(tmp / ".cache", ignore_errors=True)      # huggingface_hub'ın yardımcı klasörü
    shutil.rmtree(target, ignore_errors=True)
    tmp.rename(target)                                     # yarım indirme asla "hazır" sayılmaz
    progress(100, "Model hazır.")
