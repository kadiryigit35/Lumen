"""Performans profilleri: aynı motor (mpv), bilgisayarın gücüne göre ayarlanmış."""
import ctypes
import os
import sys

LABELS = {
    "auto": "Otomatik (önerilen)",
    "low": "Hafif — eski bilgisayarlar",
    "mid": "Dengeli",
    "high": "Kaliteli — güçlü bilgisayarlar",
}

DESCRIPTIONS = {
    "auto": "Bilgisayarın işlemci ve RAM miktarına bakıp profili kendisi seçer. Ekran kartı gücü ölçülemediği için "
            "en fazla Dengeli seçilir; güçlü bir ekran kartın varsa Kaliteli'yi kendin seç.",
    "low": "Hafifletilmiş çözümleme, basit ölçekleme, gerekirse kare atlayarak akıcılığı korur. "
           "Online videolar en fazla 480p (H.264 öncelikli).",
    "mid": "Çoğu bilgisayar için denge. Online videolar en fazla 1080p (H.264 öncelikli).",
    "high": "Yüksek kaliteli ölçekleme, ekran yenilemesine eşleme, kare ara değerleme (akıcı hareket) "
            "ve renk bantlanması giderme. Online videolarda sınır yok.",
}

# mpv seçenekleri (çalışma anında değiştirilebilenler)
MPV_OPTIONS = {
    "low": {
        "vd-lavc-fast": "no", "vd-lavc-skiploopfilter": "nonref", "hr-seek": "no",
        "scale": "bilinear", "cscale": "bilinear", "dscale": "bilinear",
        "dither-depth": "no", "correct-downscaling": "no", "linear-downscaling": "no",
        "sigmoid-upscaling": "no", "deband": "no", "interpolation": "no",
        "video-sync": "audio", "framedrop": "vo",
        "demuxer-max-bytes": "32MiB", "demuxer-max-back-bytes": "16MiB",
    },
    "mid": {
        "vd-lavc-fast": "no", "vd-lavc-skiploopfilter": "default", "hr-seek": "absolute",
        "scale": "spline36", "cscale": "bilinear", "dscale": "mitchell",
        "dither-depth": "auto", "correct-downscaling": "no", "linear-downscaling": "no",
        "sigmoid-upscaling": "no", "deband": "no", "interpolation": "no",
        "video-sync": "audio", "framedrop": "vo",
        "demuxer-max-bytes": "100MiB", "demuxer-max-back-bytes": "50MiB",
    },
    "high": {
        "vd-lavc-fast": "no", "vd-lavc-skiploopfilter": "default", "hr-seek": "absolute",
        "scale": "ewa_lanczossharp", "cscale": "ewa_lanczossharp", "dscale": "mitchell",
        "dither-depth": "auto", "correct-downscaling": "yes", "linear-downscaling": "yes",
        "sigmoid-upscaling": "yes", "deband": "yes", "interpolation": "yes",
        "tscale": "oversample", "video-sync": "display-resample", "framedrop": "vo",
        "demuxer-max-bytes": "300MiB", "demuxer-max-back-bytes": "100MiB",
    },
}

PROFILE_HEIGHT = {"low": 480, "mid": 1080, "high": None}


def total_ram_gb():
    try:
        if sys.platform.startswith("win"):
            class MemStatus(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MemStatus()
            m.dwLength = ctypes.sizeof(MemStatus)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.ullTotalPhys / 2 ** 30
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal"):
                    return int(line.split()[1]) / 2 ** 20
    except Exception:
        pass
    return None


def auto_profile():
    """(profil_anahtarı, açıklama) döndürür. Basit bir tahmindir; Ayarlar'dan değiştirilebilir.

    'Kaliteli' profil (EWA ölçekleme, bantlanma giderme, kare ara değerleme, ekrana eşleme) ekran kartını çok yorar;
    entegre ekran kartlarında özellikle tam ekranda kare atlama ve ses kopması yapar. Ekran kartının gücü
    buradan ölçülemediği için otomatik seçim hiçbir zaman 'Kaliteli'ye çıkmaz."""
    cpus = os.cpu_count() or 2
    ram = total_ram_gb() or 4.0
    if cpus <= 2 or ram <= 3.5:
        key = "low"
    else:
        key = "mid"
    return key, f"Bu bilgisayar: {cpus} işlemci çekirdeği, {ram:.1f} GB RAM → {LABELS[key]}"


def effective(profile_key):
    return auto_profile()[0] if profile_key == "auto" else profile_key


def mpv_options(profile_key, hwdec=True):
    opts = dict(MPV_OPTIONS[effective(profile_key)])
    opts["hwdec"] = "auto-safe" if hwdec else "no"
    return opts


def ytdl_format(profile_key, quality="profile"):
    """yt-dlp format seçici: düşük profillerde çözünürlük sınırı + H.264 (donanım dostu) önceliği."""
    if quality == "profile":
        h = PROFILE_HEIGHT[effective(profile_key)]
    elif quality == "max":
        h = None
    else:
        h = int(quality)
    if not h:
        if quality == "max":   # açıkça 'en yüksek': çözünürlük sınırı yok ama AV1'den kaçın
            return "bestvideo[vcodec!^=av01]+bestaudio/bestvideo*+bestaudio/best"
        # 'Kaliteli' profil: AV1 (çoğu bilgisayarda yazılım çözmeye düşer, takılır) yerine önce H.264 ≤ 1080p,
        # sonra AV1 olmayan herhangi bir biçim; AV1 yalnızca başka seçenek kalmazsa
        return ("bestvideo[height<=1080][vcodec^=avc]+bestaudio/"
                "bestvideo[height<=1080][vcodec!^=av01]+bestaudio/"
                "bestvideo[vcodec!^=av01]+bestaudio/bestvideo*+bestaudio/best")
    return (f"bestvideo[height<={h}][vcodec^=avc]+bestaudio/"
            f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best")
