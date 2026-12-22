"""Altyazı ayarları: seçenek listeleri ve mpv seçeneklerine çeviri."""

SIZES = [("Küçük", 40), ("Normal", 55), ("Büyük", 70), ("Çok büyük", 90)]
COLORS = [("Beyaz", "#FFFFFF"), ("Sarı", "#FFEB3B"), ("Açık yeşil", "#B9F6CA"), ("Turkuaz", "#80DEEA")]
OUTLINES = [("Yok", 0.0), ("İnce", 1.5), ("Normal", 3.0), ("Kalın", 4.5)]
POSITIONS = [("Altta", 100), ("Biraz yukarıda", 94), ("Yukarıda", 86)]
CODEPAGES = [
    ("Otomatik (UTF-8, değilse Türkçe)", "utf8:cp1254"),
    ("UTF-8", "utf8"),
    ("Türkçe (Windows-1254)", "cp1254"),
    ("Türkçe (ISO-8859-9)", "iso-8859-9"),
]
LANGS = [("Türkçe öncelikli", "tr"), ("İngilizce öncelikli", "en"), ("Otomatik", "auto")]
SLANG = {"tr": "tr,tur,en,eng", "en": "en,eng,tr,tur", "auto": ""}

LANG_NAMES = {
    "tr": "Türkçe", "tur": "Türkçe", "en": "İngilizce", "eng": "İngilizce", "de": "Almanca",
    "ger": "Almanca", "deu": "Almanca", "fr": "Fransızca", "fre": "Fransızca", "fra": "Fransızca",
    "es": "İspanyolca", "spa": "İspanyolca", "ru": "Rusça", "rus": "Rusça", "ar": "Arapça",
    "ara": "Arapça", "ja": "Japonca", "jpn": "Japonca", "ko": "Korece", "kor": "Korece",
    "it": "İtalyanca", "ita": "İtalyanca", "pt": "Portekizce", "por": "Portekizce",
}


def track_label(t: dict) -> str:
    lang = LANG_NAMES.get(t["lang"].lower(), t["lang"].upper()) if t["lang"] else ""
    parts = [p for p in (lang, t["title"]) if p]
    label = " — ".join(parts) if parts else f"Parça {t['id']}"
    return label + (" (harici)" if t["external"] else "")


def mpv_options(c: dict) -> dict:
    """c: config değerleri → mpv seçenekleri."""
    opts = {
        "sub-font-size": int(c["sub_size"]),
        "sub-color": c["sub_color"],
        "sub-border-color": "#000000",
        "sub-border-size": float(c["sub_border"]),
        "sub-bold": "yes" if c["sub_bold"] else "no",
        "sub-font": c["sub_font"] or "sans-serif",
        "sub-pos": int(c["sub_pos"]),
        "sub-codepage": c["sub_codepage"],
        "sub-auto": "fuzzy" if c["sub_auto"] else "no",
        "slang": SLANG.get(c["sub_lang"], ""),
    }
    if c["sub_box"]:
        opts["sub-border-style"] = "background-box"
        opts["sub-back-color"] = "#B0000000"
    else:
        opts["sub-border-style"] = "outline-and-shadow"
        opts["sub-back-color"] = "#00000000"
    return opts
