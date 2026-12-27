"""Sesten metne (STT): faster-whisper. Qt'ye bağımlı DEĞİL; worker işleminde çalışır (bitince RAM / VRAM işletim sistemi tarafından boşaltılır).

- Donanım otomatik seçilir: NVIDIA GPU (CUDA) + yeterli boş VRAM varsa GPU (int8_float16), aksi halde CPU (int8).
- Model Tercihler'den indirilir ve models/whisper-<boyut> altında saklanır.
- Ağır içe aktarmalar (faster_whisper, ctranslate2) yalnızca fonksiyon içinde yapılır.
"""
from __future__ import annotations

import gc
import json
import os
import shutil
import subprocess
import threading
import wave
from pathlib import Path

from ..paths import models_dir
from .engine import _safe_path, pick_device
from .langs import ISO_TO_NLLB
from .model_manager import _dir_bytes
from .probe import NOWIN, SubtitleError, media_tool, _hdr_args

# Hafif modeller (CTranslate2): yaklaşık indirme boyutları
WHISPER_BYTES = {"base": 145 * 1024 * 1024, "small": 484 * 1024 * 1024}
MIN_FREE_VRAM_MB = {"base": 900, "small": 1600}     # bundan az boş VRAM varsa GPU yerine CPU
MODEL_FILES = ("model.bin", "config.json", "tokenizer.json")
MIN_BATCH_SECONDS = 30
LYRICS_RETRY_SECONDS = 10

KEEP_LOADED = False   # kalıcı işçide (server.py) True: model parçalar arasında bellekte kalır
_models: dict = {}


# ------------------------------------------------------------------ model / donanım
def whisper_dir(size: str) -> Path:
    return models_dir() / f"whisper-{size}"


def _complete(d: Path) -> bool:
    return all((d / n).is_file() for n in MODEL_FILES)


def is_installed(size: str) -> bool:
    return _complete(whisper_dir(size))


def installed_model(choice: str, prefer_small=False) -> str | None:
    if choice in WHISPER_BYTES:
        return choice if is_installed(choice) else None
    sizes = ("small", "base") if prefer_small else ("base", "small")
    return next((size for size in sizes if is_installed(size)), None)


def _cuda_free_mb():
    """İlk GPU'nun boş VRAM'i (MB); nvidia-smi yoksa / okunamazsa None."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=8, creationflags=NOWIN)
        vals = [int(x.strip()) for x in r.stdout.splitlines() if x.strip().isdigit()]
        return vals[0] if vals else None
    except Exception:
        return None


def pick_stt_device(choice: str = "auto"):
    """(device, compute_type, model_boyutu). CUDA + yeterli VRAM → GPU; yoksa CPU int8."""
    device, ctype = pick_device()       # CUDA DLL'lerini de kaydeder
    size = installed_model(choice, prefer_small=device == "cuda")
    if (device, ctype, size) in _models:
        return device, ctype, size      # zaten yüklü: boş VRAM'e bakıp CPU'ya düşme
    if device == "cuda" and size:
        need = MIN_FREE_VRAM_MB[size]
        free = _cuda_free_mb()
        if free is not None and free < need:
            device, ctype = "cpu", "int8"
            size = installed_model(choice)
    return device, ctype, size


def download_model_files(size: str, progress) -> Path:
    """Model yoksa indirir. progress(yüzde, mesaj) çağrılır. Hazır model klasörünü döner."""
    target = whisper_dir(size)
    if _complete(target):
        return target
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    try:
        from faster_whisper.utils import download_model
    except ImportError as e:
        raise SubtitleError(f"faster-whisper yüklü değil ({e}). Kurulum: pip install faster-whisper")

    tmp = target.with_name(target.name + ".partial")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    total = WHISPER_BYTES[size]
    progress(1, f"Ses tanıma modeli ({size}) indiriliyor…")
    stop = threading.Event()

    def watch():
        while not stop.wait(0.5):
            done = _dir_bytes(tmp) if tmp.exists() else 0
            progress(min(99, max(1, int(done * 100 / total))),
                     f"Ses tanıma modeli ({size}) indiriliyor… {done / 1e6:.0f} / {total / 1e6:.0f} MB")

    t = threading.Thread(target=watch, daemon=True)
    t.start()
    try:
        download_model(size, output_dir=str(tmp))
    except Exception as e:
        raise SubtitleError(f"Ses tanıma modeli indirilemedi: {e}")
    finally:
        stop.set()
        t.join(1)
    if not _complete(tmp):
        raise SubtitleError("İndirilen ses tanıma modeli eksik görünüyor; lütfen tekrar deneyin.")
    shutil.rmtree(tmp / ".cache", ignore_errors=True)
    shutil.rmtree(target, ignore_errors=True)
    tmp.rename(target)
    progress(100, "Ses tanıma modeli hazır.")
    return target


# ------------------------------------------------------------------ ses ayıklama (ffmpeg)
def build_audio_cmd(src, out, is_url=False, headers=None, ff_index=None, *, start=None, length=None) -> list:
    """Whisper'ın istediği biçim: 16 kHz mono PCM WAV. ff_index (mpv'nin seçili ses parçası) varsa o akış alınır."""
    cmd = [media_tool("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-v", "error", "-nostats",
           "-progress", "pipe:1"]
    if is_url:
        cmd += _hdr_args(headers) + ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5"]
    ok_idx = isinstance(ff_index, int) and not isinstance(ff_index, bool) and ff_index >= 0
    amap = f"0:{ff_index}" if ok_idx else "0:a:0"
    if start is not None:
        cmd += ["-ss", str(start)]
    cmd += ["-i", str(src)]
    if length is not None:
        cmd += ["-t", str(length)]
    cmd += ["-map", amap, "-vn", "-sn", "-dn", "-ac", "1", "-ar", "16000",
            "-af", "aresample=16000:async=1:first_pts=0", "-c:a", "pcm_s16le", str(out)]
    return cmd


# ------------------------------------------------------------------ yazıya dökme
def _fmt_ts(t: float) -> str:
    ms = int(round(max(0.0, t) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _clock(t: float) -> str:
    t = int(max(0, t))
    return f"{t // 60:02d}:{t % 60:02d}"


def _lyrics_clips(segments, duration):
    """Uzun boşlukları ikinci geçiş için kısa, çakışmayan mutlak zaman aralıklarına böl."""
    cursor = 0.0
    clips = []
    for seg in [*segments, None]:
        end = min(duration, float(seg.start)) if seg else duration
        if end - cursor >= LYRICS_RETRY_SECONDS:
            while cursor < end:
                stop = min(cursor + LYRICS_RETRY_SECONDS, end)
                if stop - cursor >= 0.1:
                    clips.extend((cursor, stop))
                cursor = stop
        if seg:
            cursor = max(cursor, float(seg.end))
    return clips


def _collapsed_words(seg):
    """Hizalama bozulduğunda onlarca kelime aynı ana yığılabilir."""
    words = seg.words or []
    return len(words) >= 3 and sum(w.end <= w.start for w in words) > len(words) / 2


def _recover_lyrics(model, audio, segments, info, options, report):
    # Kısa bir klipte bile aynı nakarat tekrar edebilir. İlk geçişte yalnızca
    # zamanlaması da çökmüş, aşırı tekrarlı parçaları yeniden değerlendir.
    suspect = {s.id for s in segments if _collapsed_words(s) and s.compression_ratio > 2.4}
    good = [s for s in segments if s.id not in suspect]
    clips = _lyrics_clips(good, info.duration)
    if not clips:
        return segments
    report(90, "Uzun boşluklar yeniden dinleniyor…")
    # clip_timestamps zaten dosyanın zaman çizelgesini kullanır. Tüm aralıkları
    # tek çağrıda vererek WAV'ın her boşluk için tekrar okunmasını önle.
    recovered = []
    try:
        retry, _ = model.transcribe(audio, **options, language=info.language, clip_timestamps=clips,
                                    temperature=0.0, no_repeat_ngram_size=6)
        clip = 0
        for seg in retry:
            while clip < len(clips) and seg.start >= clips[clip + 1]:
                clip += 2
            if clip >= len(clips):
                break
            # Enstrümantal bölümlere zayıf tahmin, tekrar döngüsü veya komşu satır ekleme.
            if (not seg.text.strip() or not seg.words or seg.avg_logprob < -1.0
                    or seg.compression_ratio > 2.4 or _collapsed_words(seg)
                    or seg.start < clips[clip] - 0.001 or seg.end > clips[clip + 1] + 0.001
                    or (recovered and seg.start < recovered[-1].end)):
                continue
            recovered.append(seg)
    except Exception as exc:
        # İsteğe bağlı ikinci geçiş başarısız olsa bile ilk sonuç kaybolmasın.
        print(f"[Lyrics] Yeniden dinleme başarısız: {exc}", flush=True)
        return segments
    if not recovered:
        return segments
    # İlk geçişteki sorunlu bir parçayı ancak yerine yeni bir sonuç varsa değiştir.
    keep = [s for s in segments if s.id not in suspect
            or not any(r.start < s.end and r.end > s.start for r in recovered)]
    return sorted(keep + recovered, key=lambda s: s.start)


def transcribe_words(audio, dst, choice, report, force_cpu=False):
    """Şarkı sözü: audio (wav) → dst (.json): [{"start", "end", "text", "words": [[baş, son, kelime]]}]."""
    if force_cpu:
        device, ctype, size = "cpu", "int8", installed_model(choice)
    else:
        device, ctype, size = pick_stt_device(choice)
    if size is None:
        raise SubtitleError("Önce Tercihler → Çeviri bölümünden bir Whisper modeli indirmelisiniz.")
    report(1, f"Ses tanıma hazırlanıyor ({size} · {'GPU' if device == 'cuda' else 'CPU'})…")
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise SubtitleError(f"faster-whisper yüklü değil ({e}). Kurulum: pip install faster-whisper")
    model = WhisperModel(_safe_path(whisper_dir(size)), device=device, compute_type=ctype)
    # vad_filter kapalı: müzik üstündeki şarkı sesi "sessizlik" sanılıp atılmasın
    # no_speech_threshold=None: müziğin bastırdığı vokal içeren 30 sn'lik pencere "konuşma yok" diye tamamen atlanmasın
    options = dict(task="transcribe", beam_size=5, word_timestamps=True, vad_filter=False,
                   condition_on_previous_text=False, no_speech_threshold=None)
    audio = _safe_path(audio)
    segments, info = model.transcribe(audio, **options)
    total = max(1.0, float(info.duration or 0))
    first = []
    for seg in segments:
        if (seg.text or "").strip():
            first.append(seg)
        done = min(total, float(seg.end))
        report(10 + int(79 * done / total), f"Sözler çıkarılıyor… {_clock(done)} / {_clock(total)}")
    result = []
    for seg in _recover_lyrics(model, audio, first, info, options, report):
        words = [[float(w.start), float(w.end), w.word.strip()] for w in (seg.words or []) if w.word.strip()]
        result.append({"start": float(seg.start), "end": float(seg.end), "text": seg.text.strip(), "words": words})
    if not result:
        raise SubtitleError("Söz algılanamadı.")
    Path(dst).write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    report(100, "Sözler çıkarıldı.")


def transcribe_to_srt(audio, dst, choice, report, force_cpu=False, live_chunk=False):
    """audio (wav) → dst (.srt, kaynak dilde). Döner: (whisper dil kodu, NLLB kaynak dil kodu).
    report(yüzde, mesaj): model yükleme, ses tanıma ve çıktı yazma ilerlemesi."""
    if force_cpu:
        device, ctype = "cpu", "int8"
        size = installed_model(choice)
    else:
        device, ctype, size = pick_stt_device(choice)
    if size is None:
        model = f"Whisper {choice}" if choice in WHISPER_BYTES else "bir Whisper modeli"
        raise SubtitleError(f"Önce Tercihler → Çeviri bölümünden {model} indirmelisiniz.")
    report(1, f"Ses tanıma hazırlanıyor ({size} · {'GPU' if device == 'cuda' else 'CPU'})…")
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise SubtitleError(f"faster-whisper yüklü değil ({e}). Kurulum: pip install faster-whisper")

    try:
        from faster_whisper import BatchedInferencePipeline
    except ImportError:  # mevcut eski kurulumlar tekli işleme ile çalışmaya devam eder
        BatchedInferencePipeline = None

    duration = 0.0
    if live_chunk:
        try:
            with wave.open(str(audio), "rb") as wav:
                duration = wav.getnframes() / wav.getframerate()
        except (OSError, EOFError, wave.Error):
            pass

    def run(dev, ct, model_size, batch_size):
        capture = "GPU" if dev == "cuda" else "CPU"
        report(5, f"Ses tanıma modeli yükleniyor ({model_size} · {capture})…")
        model = _models.get((dev, ct, model_size))
        if model is None:
            _models.clear()
            model = WhisperModel(_safe_path(whisper_dir(model_size)), device=dev, compute_type=ct)
            if KEEP_LOADED:
                _models[(dev, ct, model_size)] = model
        recognizer = model
        try:
            options = dict(task="transcribe", beam_size=5 if dev == "cuda" and not live_chunk else 1,
                           vad_filter=True, condition_on_previous_text=False)
            if batch_size > 1:
                recognizer = BatchedInferencePipeline(model=model)
                options.update(batch_size=batch_size, chunk_length=15, without_timestamps=False)
                report(8, f"Ses toplu işleme için hazırlanıyor ({capture})…")
            else:
                options["vad_parameters"] = {"min_silence_duration_ms": 650, "speech_pad_ms": 220}
            segments, info = recognizer.transcribe(_safe_path(audio), **options)
            total = max(1.0, float(getattr(info, "duration", 0) or 0))
            cues = []
            last_pct = 0
            for seg in segments:               # üreteç: asıl iş burada, parça parça yapılır
                text = (seg.text or "").strip()
                if text:
                    start = max(0.0, float(seg.start))
                    if cues and cues[-1][0] < start < cues[-1][1]:
                        previous_start, _, previous_text = cues[-1]
                        cues[-1] = (previous_start, start, previous_text)
                    cues.append((start, max(float(seg.end), start + 0.1), text))
                done = min(total, float(seg.end))
                pct = 10 + int(89 * done / total)
                if pct > last_pct:
                    report(pct, f"Konuşma yazıya dökülüyor ({capture})… {_clock(done)} / {_clock(total)}")
                    last_pct = pct
            return cues, info.language
        finally:
            del recognizer
            del model
            gc.collect()

    batch_size = 4 if BatchedInferencePipeline and duration >= MIN_BATCH_SECONDS else 1
    cpu_size = installed_model(choice) or size
    attempts = [(device, ctype, size, batch_size, "")]
    if device == "cuda":
        attempts.append(("cpu", "int8", cpu_size, batch_size, "GPU kullanılamadı, CPU ile devam ediliyor…"))
    if batch_size > 1:
        attempts.append(("cpu", "int8", cpu_size, 1, "Toplu ses tanıma başarısız, tekli işleme deneniyor…"))
    for dev, ct, model_size, batch, retry_msg in attempts:
        if retry_msg:
            report(5, retry_msg)
        try:
            cues, lang = run(dev, ct, model_size, batch)
            break
        except Exception as e:
            _models.clear()
            failure = str(e)
            print(f"[STT] {dev}, batch={batch}: {failure}", flush=True)
    else:
        raise SubtitleError(f"Ses tanıma başarısız: {failure}")

    if not cues:
        if live_chunk:
            Path(dst).write_text("", encoding="utf-8")
            return None, None
        raise SubtitleError("Videoda konuşma algılanamadı (ses boş ya da yalnızca müzik olabilir).")
    nllb = ISO_TO_NLLB.get((lang or "").lower())
    if not nllb:
        raise SubtitleError(f"Konuşulan dil ('{lang}') çeviri motoru tarafından desteklenmiyor.")
    with open(dst, "w", encoding="utf-8") as f:
        for i, (a, b, text) in enumerate(cues, 1):
            f.write(f"{i}\n{_fmt_ts(a)} --> {_fmt_ts(b)}\n{text}\n\n")
    report(100, "Konuşma yazıya döküldü.")
    return lang, nllb
