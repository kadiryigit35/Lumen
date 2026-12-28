"""Menüler: açma/son açılanlar, altyazı hızlı ayarları (sağ tık), 'Daha fazla'."""
import os

from PySide6.QtCore import QPoint, QTimer
from PySide6.QtWidgets import QProgressBar, QWidgetAction

from . import resolver, subtitles
from .i18n_widgets import QProgressBar
from .lyrics import open_lyrics
from .subtrans.langs import TARGETS as TR_TARGETS

ASPECTS = [("Otomatik", "-1"), ("16:9", "16:9"), ("4:3", "4:3"), ("21:9", "21:9"), ("1:1", "1:1")]


def _short(text, n=60):
    return text if len(text) <= n else text[: n - 1] + "…"


def fmt_time(t):
    t = int(max(0, t))
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class MenusMixin:
    def _add_translation_progress(self, menu):
        """Çeviri sürerken menüde canlı ilerleme çubuğu (menü açıkken güncellenir)."""
        if not self.sub_service.busy or self.sub_service.live:
            return
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(self._tr_pct)
        bar.setFormat("Çevriliyor %p%")
        bar.setMinimumWidth(200)
        timer = QTimer(bar)   # çubukla birlikte yok olur
        timer.timeout.connect(lambda: bar.setValue(self._tr_pct))
        timer.start(250)
        action = QWidgetAction(menu)
        action.setDefaultWidget(bar)
        menu.addAction(action)

    def _add_translation_actions(self, menu):
        preferred = self.cfg.get("auto_tr_lang")
        for code in sorted(TR_TARGETS, key=lambda code: code != preferred):
            name = TR_TARGETS[code][0]
            menu.addAction(name).triggered.connect(
                lambda _=False, c=code: self._request_translation(c))
        if self.sub_service.busy:
            menu.addSeparator()
            self._add_translation_progress(menu)
            label = "Canlı çeviriyi durdur" if self.sub_service.live else "Çeviriyi iptal et"
            menu.addAction(label, self._cancel_translation)

    # ---------------------------------------------------------------- açma menüsü
    def _rebuild_open_menu(self):
        m = self.open_menu
        m.clear()
        m.addAction("Dosya aç…\tCtrl+O", self._open_file_dialog)
        m.addAction("Bağlantı aç…\tCtrl+L", self._open_link_dialog)
        m.addAction("Panodan yapıştır ve aç\tCtrl+V", self._open_clipboard)
        m.addSeparator()
        m.addAction("Playlist'i kaydet…", self._save_playlist_dialog)
        self._fill_load_menu(m.addMenu("Playlist yükle"))
        recent = self.store.recent()
        if recent:
            sub = m.addMenu("Son açılanlar")
            for src in recent:
                name = src if resolver.is_url(src) else os.path.basename(src)
                sub.addAction(_short(name)).triggered.connect(lambda _=False, s=src: self.open_source(s))
            sub.addSeparator()
            sub.addAction("Listeyi temizle", self.store.recent_clear)
        m.addSeparator()
        m.addAction("Güncellemeleri denetle", lambda: self.updates.check(manual=True))

    # ------------------------------------------------------ altyazı hızlı ayarları (sağ tık)
    def _show_sub_menu(self, *_):
        self._rebuild_sub_menu()
        m = self.sub_menu
        size = m.sizeHint()
        btn = self.btn_sub
        pos = btn.mapToGlobal(QPoint(btn.width() - size.width(), -size.height() - 6))
        m.exec(pos)

    def _choice_menu(self, parent, title, key, options):
        sub = parent.addMenu(title)
        cur = self.cfg.get(key)
        for label, val in options:
            a = sub.addAction(label)
            a.setCheckable(True)
            a.setChecked(cur == val)
            a.triggered.connect(lambda _=False, k=key, v=val: self._quick_set(k, v))

    def _rebuild_sub_menu(self):
        m = self.sub_menu
        m.clear()
        tracks = self.backend.subtitle_tracks()
        visible = self.backend.sub_visible()

        a = m.addAction("Altyazı açık\tV")
        a.setCheckable(True)
        a.setChecked(visible)
        a.triggered.connect(self._toggle_sub)
        m.addSeparator()

        off = m.addAction("Kapalı")
        off.setCheckable(True)
        off.setChecked(not any(t["selected"] for t in tracks))
        off.triggered.connect(lambda _=False: self._set_sub_track(0))
        for t in tracks:
            act = m.addAction(_short(subtitles.track_label(t)))
            act.setCheckable(True)
            act.setChecked(t["selected"])
            act.triggered.connect(lambda _=False, i=t["id"]: self._set_sub_track(i))
        if not tracks:
            m.addAction("(bu videoda gömülü altyazı yok)").setEnabled(False)
        m.addAction("Altyazı dosyası yükle…", self._load_subtitle)

        tm = m.addMenu("Oto Çeviri (yerel / akış)")
        self._add_translation_actions(tm)
        self._add_translation_progress(m)   # alt menüyü açmadan da görünsün

        m.addSeparator()
        m.addAction(f"Gecikmeyi ayarla… ({self.backend.sub_delay():+.1f} sn)\tZ / X", self._open_sub_delay)

        m.addSeparator()
        self._choice_menu(m, "Boyut", "sub_size", subtitles.SIZES)
        self._choice_menu(m, "Renk", "sub_color", subtitles.COLORS)
        self._choice_menu(m, "Konum", "sub_pos", subtitles.POSITIONS)
        box = m.addAction("Arka plan kutusu")
        box.setCheckable(True)
        box.setChecked(self.cfg.get("sub_box"))
        box.triggered.connect(lambda _=False: self._quick_set("sub_box", not self.cfg.get("sub_box")))
        m.addSeparator()
        m.addAction("Tüm altyazı ayarları…", lambda: self._open_settings("Altyazı"))

    # ------------------------------------------------------------------ Daha fazla
    def _rebuild_more_menu(self):
        m = self.more_menu
        m.clear()
        b = self.backend

        # Ses
        am = m.addMenu("Ses")
        atracks = b.tracks("audio")
        for t in atracks:
            a = am.addAction(_short(subtitles.track_label(t)))
            a.setCheckable(True)
            a.setChecked(t["selected"])
            a.triggered.connect(lambda _=False, i=t["id"]: self._set_audio_track(i))
        if not atracks:
            am.addAction("(ses parçası yok)").setEnabled(False)
        am.addSeparator()
        d = float(b.prop("audio-delay", 0.0) or 0.0)
        am.addAction(f"Gecikme: {d * 1000:+.0f} ms").setEnabled(False)
        am.addAction("Sesi daha erken\tCtrl+Z", lambda: self._audio_delay(-0.1))
        am.addAction("Sesi daha geç\tCtrl+X", lambda: self._audio_delay(+0.1))
        am.addAction("Gecikmeyi sıfırla", lambda: self._audio_delay(0))
        am.addSeparator()
        norm = am.addAction("Ses dengeleme (seviyeyi eşitle)")
        norm.setCheckable(True)
        norm.setChecked(self.cfg.get("audio_norm"))
        norm.triggered.connect(lambda _=False: self._toggle_norm())

        # Altyazı
        sm = m.addMenu("Altyazı")
        sm.addAction("Altyazı aç / kapat\tV", self._toggle_sub)
        sm.addAction("Sonraki altyazı parçası\tJ", self._cycle_sub)
        sm.addAction("Altyazı dosyası yükle…", self._load_subtitle)
        sm.addAction("Gecikmeyi ayarla…\tZ / X", self._open_sub_delay)
        stracks = b.tracks("sub")
        if stracks:
            sm.addSeparator()
            for t in stracks:
                sa = sm.addAction(_short(subtitles.track_label(t)))
                sa.setCheckable(True)
                sa.setChecked(t["selected"])
                sa.triggered.connect(lambda _=False, i=t["id"]: self._set_sub_track(i))
        sm.addSeparator()
        stm = sm.addMenu("Oto Çeviri (NLLB-200)")
        self._add_translation_actions(stm)

        # Görüntü
        vm = m.addMenu("Görüntü")
        asp = vm.addMenu("En/boy oranı")
        for label, val in ASPECTS:
            a = asp.addAction(label)
            a.setCheckable(True)
            a.setChecked(self._aspect == val)
            a.triggered.connect(lambda _=False, v=val: self._set_aspect(v))
        vm.addAction(f"Döndür (şimdi {self._rot}°)", self._rotate)
        fill = vm.addAction("Ekranı doldur (kenarları kırp)")
        fill.setCheckable(True)
        fill.setChecked(self._fill)
        fill.triggered.connect(lambda _=False: self._toggle_fill())
        vm.addAction("Parlaklık / kontrast…", self._open_adjust)

        # Oynatma
        pm = m.addMenu("Oynatma")
        pm.addAction("A-B döngüsü\tL", self._ab_loop)
        pm.addAction("Bir kare ileri\t.", lambda: self._frame_step(True))
        pm.addAction("Bir kare geri\t,", lambda: self._frame_step(False))
        pm.addAction("Hızı sıfırla\tBackspace", self._reset_speed)

        # Bölümler
        chapters = b.prop("chapter-list", []) or []
        if chapters:
            cm = m.addMenu("Bölümler")
            cur = b.prop("chapter", 0)
            for i, ch in enumerate(chapters[:80]):
                title = ch.get("title") or f"Bölüm {i + 1}"
                a = cm.addAction(_short(f"{fmt_time(ch.get('time', 0))}   {title}", 50))
                a.setCheckable(True)
                a.setChecked(i == cur)
                a.triggered.connect(lambda _=False, n=i: self._set_chapter(n))

        m.addSeparator()
        m.addAction("Ekran görüntüsü al\tS", self._screenshot)
        m.addAction("Klip al / kırp…\tK", self._open_clip_tool)
        if self.kind != "image" and self.source and not resolver.is_url(self.source):
            m.addAction("Şarkı sözlerini dışa aktar (SRT)…", lambda: open_lyrics(self))
        top = m.addAction("Her zaman üstte\tT")
        top.setCheckable(True)
        top.setChecked(self._on_top)
        top.triggered.connect(lambda _=False: self._toggle_on_top())
        m.addAction("Medya bilgisi…\tI", self._open_info)
        m.addSeparator()
        m.addAction("⚙  Tercihler (Ayarlar)…\tCtrl+,", self._open_settings)
