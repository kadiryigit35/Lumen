"""Video alanındaki fare olayları (tıklama, çift tıklama, orta tuş, tekerlek) için Windows düşük seviyeli fare kancası.

mpv, gömülü video penceresinde fare olaylarını kendi içinde yutar: Qt'ye hiç ulaşmazlar ve mpv'nin tuş
bağlamaları da bu gömülü pencerede güvenilir çalışmaz. Kanca (WH_MOUSE_LL) olayı olduğu gibi geçirir, yalnızca
dinler; olayın bizim pencerede olup olmadığına çağıran taraftaki `accept(kind, x, y)` karar verir.
Kanca geri çağrısı hızlı dönmek zorundadır (yoksa Windows kancayı sessizce kaldırır): iş, sinyal ile sıraya alınır.
"""
from __future__ import annotations

import ctypes
import sys
import time

from PySide6.QtCore import QObject, Signal

IS_WIN = sys.platform.startswith("win")

WH_MOUSE_LL = 14
WM_LBUTTONDOWN, WM_MBUTTONDOWN, WM_MOUSEWHEEL = 0x0201, 0x0207, 0x020A
GA_ROOT = 2
WHEEL_NOTCH = 120       # tekerleğin bir "tık"ı
DBL_DIST = 12           # iki tıklama arası en fazla sapma (px) — çift tıklama sayılsın

if IS_WIN:
    from ctypes import wintypes

    class _MSLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    _LRESULT = ctypes.c_ssize_t
    _HOOKPROC = ctypes.WINFUNCTYPE(_LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
    # kendi WinDLL örneğimiz: ctypes.windll.user32'nin (başka yerlerde kullanılan) tanımlarını bozmasın
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _user32.SetWindowsHookExW.argtypes = [ctypes.c_int, _HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
    _user32.SetWindowsHookExW.restype = wintypes.HHOOK
    _user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    _user32.CallNextHookEx.restype = _LRESULT
    _user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
    _user32.UnhookWindowsHookEx.restype = wintypes.BOOL
    _user32.WindowFromPoint.argtypes = [wintypes.POINT]
    _user32.WindowFromPoint.restype = wintypes.HWND
    _user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    _user32.GetAncestor.restype = wintypes.HWND
    _kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    _kernel32.GetModuleHandleW.restype = wintypes.HMODULE


def root_hwnd_at(x: int, y: int) -> int:
    """(x, y) ekran noktasındaki pencerenin en üst (kök) pencere kimliği; yoksa 0."""
    if not IS_WIN:
        return 0
    h = _user32.WindowFromPoint(wintypes.POINT(int(x), int(y)))
    if not h:
        return 0
    return int(_user32.GetAncestor(h, GA_ROOT) or 0)


class VideoMouseHook(QObject):
    """action: 'click' | 'dblclick' | 'mid' | 'wheel_up' | 'wheel_down'
    (Çift tıklamayı biz sayarız: ikinci tıklamada 'click' yerine 'dblclick' gelir.)"""

    action = Signal(str)

    def __init__(self, accept, dbl_seconds=0.35, parent=None):
        super().__init__(parent)
        self._accept = accept                 # accept(kind: 'click'|'wheel', x, y) -> bool
        self._dbl = dbl_seconds
        self._last = (0, 0, 0.0)              # son tıklamanın (x, y, zaman)
        self._wheel_acc = 0
        self._hook = None
        self._proc = None                     # C geri çağrısı çöp toplanmasın diye tutulur

    def start(self) -> bool:
        if not IS_WIN:
            return False
        if self._hook:
            return True
        proc = _HOOKPROC(self._callback)
        h = _user32.SetWindowsHookExW(WH_MOUSE_LL, proc, _kernel32.GetModuleHandleW(None), 0)
        if not h:
            return False
        self._proc, self._hook = proc, h
        return True

    def stop(self):
        if self._hook:
            _user32.UnhookWindowsHookEx(self._hook)
        self._hook = None
        self._proc = None

    # ---------------------------------------------------------------- iç
    def _callback(self, code, wparam, lparam):
        try:
            if code == 0 and wparam in (WM_LBUTTONDOWN, WM_MBUTTONDOWN, WM_MOUSEWHEEL):
                st = ctypes.cast(lparam, ctypes.POINTER(_MSLLHOOKSTRUCT)).contents
                self._dispatch(wparam, st.pt.x, st.pt.y, st.mouseData)
        except Exception:
            pass
        return _user32.CallNextHookEx(self._hook, code, wparam, lparam)   # olayı hiç yutmadan geçir

    def _dispatch(self, wparam, x, y, data):
        if wparam == WM_MOUSEWHEEL:
            delta = ctypes.c_short((data >> 16) & 0xFFFF).value
            if not delta or not self._accept("wheel", x, y):
                return
            if self._wheel_acc * delta < 0:
                self._wheel_acc = 0            # yön değişti
            self._wheel_acc += delta           # hassas dokunmatik yüzeyler küçük değerler gönderir: biriktir
            while abs(self._wheel_acc) >= WHEEL_NOTCH:
                up = self._wheel_acc > 0
                self._wheel_acc -= WHEEL_NOTCH if up else -WHEEL_NOTCH
                self.action.emit("wheel_up" if up else "wheel_down")
        elif wparam == WM_MBUTTONDOWN:
            if self._accept("click", x, y):
                self.action.emit("mid")
        else:
            if not self._accept("click", x, y):
                return
            now = time.monotonic()
            lx, ly, lt = self._last
            if now - lt <= self._dbl and abs(x - lx) <= DBL_DIST and abs(y - ly) <= DBL_DIST:
                self._last = (0, 0, 0.0)       # üçüncü tıklama yeni bir seri başlatır
                self.action.emit("dblclick")
            else:
                self._last = (x, y, now)
                self.action.emit("click")
