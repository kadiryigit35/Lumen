"""Düzenlenebilir klavye kısayolları. Her eylem varsayılan tuşuyla tanınır; ayarda yalnızca değişenler saklanır."""
import json

ACTIONS = [
    ("Space", "Oynat / duraklat"), ("Left", "Geri sar"), ("Right", "İleri sar"),
    ("Shift+Left", "30 sn geri"), ("Shift+Right", "30 sn ileri"),
    ("Up", "Sesi artır"), ("Down", "Sesi azalt"), ("M", "Sessiz"),
    ("PgUp", "Önceki video"), ("PgDown", "Sonraki video"),
    ("F", "Tam ekran"), ("P", "Oynatma listesi"), ("R", "Tekrar modu"), ("Shift+R", "Karıştır"),
    ("V", "Altyazı aç / kapat"), ("J", "Sonraki altyazı"),
    ("Z", "Altyazı −0.1 sn"), ("X", "Altyazı +0.1 sn"),
    ("Shift+Z", "Altyazı −0.5 sn"), ("Shift+X", "Altyazı +0.5 sn"),
    ("C", "Altyazı gecikmesini sıfırla"), ("G", "Gecikme panelini aç / kapat"),
    ("Ctrl+Z", "Ses −100 ms"), ("Ctrl+X", "Ses +100 ms"), ("A", "Sonraki ses parçası"),
    ("L", "A-B döngüsü"), (".", "Kare ileri"), (",", "Kare geri"),
    ("[", "Yavaşlat"), ("]", "Hızlandır"), ("Backspace", "Normal hız"),
    ("S", "Ekran görüntüsü"), ("K", "Klip aracı"), ("T", "Her zaman üstte"), ("I", "Medya bilgisi"),
]


# Programın kendi sabit kısayolları (window._build_shortcuts): başka eyleme atanırsa Qt ikisini de çalıştırmaz
RESERVED = ("Esc", "F11", "Delete", "Ctrl+O", "Ctrl+L", "Ctrl+V", "Ctrl+,", "Ctrl+Left", "Ctrl+Right",
            "Media Previous", "Media Next", "Media Play", "Media Stop", "Toggle Media Play/Pause")


def overrides(cfg) -> dict:
    try:
        data = json.loads(cfg.get("keymap"))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def key_for(cfg, default) -> str:
    return overrides(cfg).get(default, default)
