"""Dil kodu tabloları."""

# Arayüz kısa kodu -> (görünen ad, NLLB kodu)
TARGETS = {
    "tr": ("Türkçe", "tur_Latn"),
    "en": ("İngilizce", "eng_Latn"),
    "de": ("Almanca", "deu_Latn"),
    "fr": ("Fransızca", "fra_Latn"),
    "es": ("İspanyolca", "spa_Latn"),
    "it": ("İtalyanca", "ita_Latn"),
    "pt": ("Portekizce", "por_Latn"),
    "ru": ("Rusça", "rus_Cyrl"),
    "ar": ("Arapça", "arb_Arab"),
    "ja": ("Japonca", "jpn_Jpan"),
    "ko": ("Korece", "kor_Hang"),
    "zh": ("Çince (sadeleştirilmiş)", "zho_Hans"),
    "nl": ("Felemenkçe", "nld_Latn"),
    "pl": ("Lehçe", "pol_Latn"),
    "uk": ("Ukraynaca", "ukr_Cyrl"),
}

# ffprobe'un verdiği ISO 639-2 (3 harf) / 639-1 (2 harf) kodu -> NLLB kaynak dili
ISO_TO_NLLB = {
    "eng": "eng_Latn", "en": "eng_Latn",
    "tur": "tur_Latn", "tr": "tur_Latn",
    "jpn": "jpn_Jpan", "ja": "jpn_Jpan",
    "kor": "kor_Hang", "ko": "kor_Hang",
    "fre": "fra_Latn", "fra": "fra_Latn", "fr": "fra_Latn",
    "ger": "deu_Latn", "deu": "deu_Latn", "de": "deu_Latn",
    "spa": "spa_Latn", "es": "spa_Latn",
    "ita": "ita_Latn", "it": "ita_Latn",
    "por": "por_Latn", "pt": "por_Latn",
    "rus": "rus_Cyrl", "ru": "rus_Cyrl",
    "chi": "zho_Hans", "zho": "zho_Hans", "zh": "zho_Hans",
    "ara": "arb_Arab", "ar": "arb_Arab",
    "dut": "nld_Latn", "nld": "nld_Latn", "nl": "nld_Latn",
    "pol": "pol_Latn", "pl": "pol_Latn",
    "ukr": "ukr_Cyrl", "uk": "ukr_Cyrl",
}


def iso_to_nllb(code):
    """Dil etiketi yoksa ya da bilinmiyorsa İngilizce varsayılır."""
    return ISO_TO_NLLB.get((code or "").lower(), "eng_Latn")
