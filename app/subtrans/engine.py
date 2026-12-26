"""NLLB-200 (CTranslate2) motoru: lazy yükleme + agresif tahliye.

ctranslate2 / sentencepiece yalnızca load() içinde import edilir; bu modül import edilince RAM/VRAM'e
hiçbir şey yüklenmez. torch/transformers gerekmez (sentencepiece ile doğrudan tokenizasyon).
"""
from __future__ import annotations

import gc
import os
import re
import sys
from pathlib import Path

from ..paths import app_dir

_LANG_TOKEN = re.compile(r"^[a-z]{3}_[A-Z][a-z]{3}$")      # tur_Latn, eng_Latn …
_SPECIAL = {"</s>", "<s>", "<pad>", "<unk>"}
_dll_directories = {}


def _register_cuda_dlls():
    """GPU için cuBLAS/cuDNN DLL'lerini bul: pip'teki nvidia-* paketleri ya da exe yanındaki 'cuda' klasörü."""
    if os.name != "nt":
        return
    dirs = [app_dir() / "cuda"]
    try:
        import importlib.util
        spec = importlib.util.find_spec("nvidia")
        for base in (spec.submodule_search_locations or []) if spec else []:
            dirs += list(Path(base).glob("*/bin"))
    except Exception:
        pass
    for d in dirs:
        if d.is_dir() and d not in _dll_directories:
            try:
                _dll_directories[d] = os.add_dll_directory(str(d))
            except OSError:
                pass
            os.environ["PATH"] = str(d) + os.pathsep + os.environ.get("PATH", "")


def _safe_path(p) -> str:
    """Bazı yerel kütüphaneler Windows'ta ASCII olmayan yolları (ör. C:\\Users\\Çağlar) açamaz;
    gerekirse kısa (8.3) yola çevir."""
    p = str(p)
    if os.name != "nt" or p.isascii():
        return p
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.kernel32.GetShortPathNameW(p, buf, 1024) and buf.value.isascii():
            return buf.value
    except Exception:
        pass
    return p


def pick_device() -> tuple[str, str]:
    """NVIDIA GPU (CUDA) varsa cuda + int8_float16, yoksa cpu + int8."""
    _register_cuda_dlls()
    try:
        import ctranslate2
        if ctranslate2.get_cuda_device_count() > 0:
            if os.name == "nt":
                # A working display driver alone cannot run CTranslate2.
                # Detect missing cuBLAS before queuing any inference batches.
                import ctypes
                ctypes.WinDLL("cublas64_12.dll", winmode=0)
            return "cuda", "int8_float16"
    except Exception:
        pass
    return "cpu", "int8"


def cpu_threads() -> int:
    """Fiziksel çekirdek sayısına yakın değer (CTranslate2 varsayılanı 4'te kalıyor)."""
    n = os.cpu_count() or 4
    return max(min(4, n), n // 2)


class NllbEngine:
    def __init__(self, model_dir):
        self.model_dir = Path(model_dir)
        self._tr = None
        self._sp = None
        self._src_lang = "eng_Latn"
        self.device = "cpu"

    # --- yaşam döngüsü ---
    def load(self, src_lang: str):
        import ctranslate2
        import sentencepiece as spm

        device, ctype = pick_device()
        path = _safe_path(self.model_dir)
        try:
            self._tr = ctranslate2.Translator(path, device=device, compute_type=ctype, intra_threads=cpu_threads())
        except Exception:
            if device == "cpu":
                raise
            device = "cpu"          # CUDA yüklenemedi (DLL yok, VRAM yok…) -> CPU'ya düş
            self._tr = ctranslate2.Translator(path, device="cpu", compute_type="int8", intra_threads=cpu_threads())
        self.device = device
        self._sp = spm.SentencePieceProcessor()
        # dosyayı kendimiz okuyup bayt olarak veriyoruz (yol/kodlama sorunu yaşanmasın)
        self._sp.load_from_serialized_proto((self.model_dir / "sentencepiece.bpe.model").read_bytes())
        self._src_lang = src_lang

    def unload(self):
        """Model ve tokenizer'ı bellekten tamamen sil, önbellekleri boşalt."""
        tr, self._tr = self._tr, None
        self._sp = None
        if tr is not None:
            try:
                tr.unload_model()
            except Exception:
                pass
            del tr
        gc.collect()
        torch = sys.modules.get("torch")      # yüklüyse (başka bir kütüphane getirdiyse) CUDA önbelleğini de boşalt
        if torch is not None:
            try:
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    torch.cuda.ipc_collect()
            except Exception:
                pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.unload()               # hata olsa bile tahliye
        return False

    # --- çeviri ---
    def translate(self, texts: list[str], tgt_lang: str, beam_size: int = 4, batch: int = 16) -> list[str]:
        sp = self._sp
        # NLLB kaynak biçimi: [kaynak_dil] + parçalar + </s>
        src = [[self._src_lang] + sp.encode(t, out_type=str)[:250] + ["</s>"] for t in texts]
        prefix = [[tgt_lang]] * len(src)
        while True:
            try:
                res = self._tr.translate_batch(
                    src, target_prefix=prefix, beam_size=beam_size, max_batch_size=batch,
                    batch_type="examples", max_decoding_length=256)
                break
            except RuntimeError as e:   # VRAM yetmezse batch'i yarıya indirip tekrar dene
                if "out of memory" in str(e).lower() and batch > 1:
                    batch //= 2
                    continue
                if self.device != "cuda":
                    raise
                # CUDA libraries may be loaded only on the first inference call.
                import ctranslate2

                print(f"[Çeviri] GPU kullanılamadı ({e}); CPU ile devam ediliyor.", flush=True)
                self._tr.unload_model()
                self._tr = None
                self.device = "cpu"
                self._tr = ctranslate2.Translator(_safe_path(self.model_dir), device="cpu", compute_type="int8",
                                                  intra_threads=cpu_threads())
        out = []
        for r in res:
            toks = [t for t in r.hypotheses[0] if t not in _SPECIAL and not _LANG_TOKEN.match(t)]
            out.append(sp.decode(toks).strip())
        return out
