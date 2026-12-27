"""İşçi süreci girişi: <Lumen.exe | python main.py> --subtrans-worker <komut> ...

Ağır işler (NLLB çevirisi, model indirme) ana arayüzden ayrı bir işlemde çalışır. İşlem bitince RAM ve
VRAM (CUDA bağlamı dahil) işletim sistemi tarafından tamamen geri alınır.
Protokol: stdout'un bir kopyası (fd) üzerinden satır başına bir JSON yazılır; diğer her çıktı log dosyasına gider.
"""
import argparse
import json
import os
import sys
import traceback
from pathlib import Path

from .proc import EVENT_FILE_ENV


def _setup_channel():
    """Protokol için stdout'un kopyasını al; fd 1'i stderr'e (parent'ın log dosyası) yönlendir.
    Böylece kazara print'ler ya da C kütüphanelerinin yazdıkları protokolü bozmaz.
    (Pencereli PyInstaller exe'sinde sys.stdout/sys.stderr None olabilir; fd'ler yine geçerlidir.)"""
    chan = None
    try:
        chan = os.dup(1)
        os.dup2(2, 1)
    except OSError:
        pass
    if sys.stderr is None:
        try:
            sys.stderr = os.fdopen(2, "w", encoding="utf-8", errors="replace", closefd=False)
        except OSError:
            sys.stderr = open(os.devnull, "w")
    sys.stdout = sys.stderr
    return chan


def _emitter(chan, events=None):
    def emit(**kw):
        payload = json.dumps(kw) + "\n"
        if events is not None:
            with events.open("a", encoding="ascii", newline="\n") as stream:
                stream.write(payload)
            return
        if chan is None:
            return
        try:
            os.write(chan, payload.encode("ascii"))
        except OSError:
            pass
    return emit


def main(argv=None, event_file=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["serve"]:          # kalıcı işçi: modeller bellekte kalır
        _setup_channel()
        from .server import serve
        serve(argv[1], main)
        return
    chan = None if event_file else _setup_channel()
    event_file = event_file or os.environ.get(EVENT_FILE_ENV)
    emit = _emitter(chan, Path(event_file) if event_file else None)

    ap = argparse.ArgumentParser(prog="lumen-worker")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("translate")
    t.add_argument("--live-chunk", action="store_true")
    t.add_argument("--start-ms", type=int, default=0)
    for a in ("src", "dst", "src-lang", "tgt-lang", "model-dir"):
        t.add_argument(f"--{a}", required=True)
    sub.add_parser("download")
    d = sub.add_parser("download-stt")
    d.add_argument("--model", choices=("base", "small"), required=True)
    s = sub.add_parser("stt")          # faster-whisper: ses -> kaynak dilde .srt
    for a in ("audio", "dst"):
        s.add_argument(f"--{a}", required=True)
    s.add_argument("--model", default="auto")
    s.add_argument("--cpu", action="store_true")
    s.add_argument("--live-chunk", action="store_true")
    ly = sub.add_parser("lyrics")     # kelime zamanlı şarkı sözü: ses -> .json
    for a in ("audio", "dst"):
        ly.add_argument(f"--{a}", required=True)
    ly.add_argument("--model", default="auto")
    ly.add_argument("--cpu", action="store_true")
    args = ap.parse_args(argv)

    try:
        from .probe import SubtitleError
    except Exception as e:
        emit(t="error", msg=f"Modül yüklenemedi: {e}")
        return
    try:
        if args.cmd == "translate":
            from .pipeline import translate_file
            translate_file(args.src, args.dst, args.src_lang, args.tgt_lang, args.model_dir,
                           report=lambda pct, msg: emit(t="progress", pct=pct, msg=msg),
                           live=args.live_chunk, start_ms=args.start_ms,
                           partial=None if args.live_chunk else lambda: emit(t="partial"))
            emit(t="done", path=args.dst)
        elif args.cmd == "stt":
            from .stt import transcribe_to_srt
            lang, nllb = transcribe_to_srt(args.audio, args.dst, args.model,
                                           report=lambda pct, msg: emit(t="progress", pct=pct, msg=msg),
                                           force_cpu=args.cpu, live_chunk=args.live_chunk)
            emit(t="done", path=args.dst, lang=lang, nllb=nllb)
        elif args.cmd == "lyrics":
            from .stt import transcribe_words
            transcribe_words(args.audio, args.dst, args.model,
                             report=lambda pct, msg: emit(t="progress", pct=pct, msg=msg), force_cpu=args.cpu)
            emit(t="done", path=args.dst)
        elif args.cmd == "download-stt":
            from .stt import download_model_files
            download_model_files(args.model, lambda pct, msg: emit(t="progress", pct=pct, msg=msg))
            emit(t="done")
        else:
            from .model_manager import download
            download(lambda pct, msg: emit(t="progress", pct=pct, msg=msg))
            emit(t="done")
    except SubtitleError as e:
        emit(t="error", msg=str(e))
    except Exception as e:
        traceback.print_exc()
        emit(t="error", msg=f"Beklenmeyen hata: {e}")


if __name__ == "__main__":
    main()
