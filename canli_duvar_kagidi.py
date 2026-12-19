#!/usr/bin/env python3
"""
Canlı Duvar Kağıdı — GNOME (Wayland/X11) için hareketli masaüstü arka planı.

* Video verilirse videoyu döngüde oynatır, verilmezse kendi animasyonunu çizer.
* Masaüstüne sağ tıklayınca açılan menüden video seçilebilir; seçim hatırlanır.
* Masaüstü klasöründeki (~/Masaüstü) uygulama ve dosyaları simge olarak gösterir;
  çift tıklayınca açar. Klasör değişince simgeler kendiliğinden yenilenir.

Kullanım:
    python3 canli_duvar_kagidi.py                 # animasyonlu arka plan
    python3 canli_duvar_kagidi.py video.mp4       # video arka plan
    python3 canli_duvar_kagidi.py --fps 24 ...    # kare hızı (varsayılan 30)
    python3 canli_duvar_kagidi.py --kur [video]   # oturum açılışında otomatik başlat
    python3 canli_duvar_kagidi.py --kaldir        # otomatik başlatmayı kaldır
    python3 canli_duvar_kagidi.py --guncelle      # yeni sürüm varsa indir
"""
SURUM = "1.3.0"
import os
import sys

# Wayland'da sıradan uygulamalar kendini "masaüstü katmanına" koyamaz;
# XWayland üzerinden açılıp DESKTOP pencere tipiyle en alta yerleşiyoruz.
os.environ["GDK_BACKEND"] = "x11"

import math
import random
import shutil
import signal
import subprocess
import argparse
import json
import re
import threading
import urllib.request

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Gst", "1.0")
from gi.repository import Gtk, Gdk, GLib, Gio, Gst, GdkPixbuf, Pango  # noqa: E402
import cairo  # noqa: E402
try:
    gi.require_version("GioUnix", "2.0")
    from gi.repository import GioUnix  # noqa: E402
    DesktopAppInfo = GioUnix.DesktopAppInfo
except (ValueError, ImportError):
    DesktopAppInfo = Gio.DesktopAppInfo

# Üst çubuk (sistem tepsisi) simgesi için AppIndicator; yoksa sessizce atlanır
AppIndicator = None
for _ad, _surum in (("AyatanaAppIndicator3", "0.1"), ("AppIndicator3", "0.1")):
    try:
        gi.require_version(_ad, _surum)
        AppIndicator = getattr(__import__("gi.repository", fromlist=[_ad]), _ad)
        break
    except (ValueError, ImportError):
        continue

UYGULAMA_ADI = "canli-duvar-kagidi"
KURULUM_DIZINI = os.path.expanduser(f"~/.local/share/{UYGULAMA_ADI}")
AUTOSTART = os.path.expanduser(f"~/.config/autostart/{UYGULAMA_ADI}.desktop")
AYAR_DOSYASI = os.path.expanduser(f"~/.config/{UYGULAMA_ADI}/ayarlar.json")
VIDEO_UZANTILARI = ("*.mp4", "*.webm", "*.mkv", "*.mov", "*.avi", "*.m4v", "*.ogv", "*.gif")


ONBELLEK_DIZINI = os.path.expanduser(f"~/.cache/{UYGULAMA_ADI}")

DEPO = "Denizstyy/canli-duvar-kagidi"
GUNCELLEME_URL = f"https://raw.githubusercontent.com/{DEPO}/main/canli_duvar_kagidi.py"
DEGISIKLIK_URL = f"https://raw.githubusercontent.com/{DEPO}/main/CHANGELOG.md"
SURUMLER_SAYFASI = f"https://github.com/{DEPO}/releases"
GUNCELLEME_ARALIGI = 6 * 60 * 60  # saniye


# --------------------------------------------------------------------------- #
#  Dağıtım (Ubuntu / Fedora) — eksik paketler için doğru komutu önermek
# --------------------------------------------------------------------------- #
def dagitim():
    """'fedora', 'ubuntu' (Debian ailesi) ya da 'diger'."""
    try:
        bilgi = dict(s.rstrip().split("=", 1) for s in open("/etc/os-release") if "=" in s)
    except OSError:
        return "diger"
    kimlik = " ".join(bilgi.get(k, "").strip('"') for k in ("ID", "ID_LIKE")).lower()
    if "fedora" in kimlik or "rhel" in kimlik:
        return "fedora"
    if "debian" in kimlik or "ubuntu" in kimlik:
        return "ubuntu"
    return "diger"


EKSIK_PAKET_KOMUTU = {
    "tepsi": {
        "fedora": "sudo dnf install libayatana-appindicator-gtk3 gnome-shell-extension-appindicator\n"
                  "gnome-extensions enable appindicatorsupport@rgcjonas.gmail.com\n"
                  "Sonra oturumu kapatıp yeniden açın.",
        "ubuntu": "sudo apt install gir1.2-ayatanaappindicator3-0.1 gnome-shell-extension-appindicator",
    },
    "video": {
        "fedora": "MP4 (H.264) için RPM Fusion deposunu açıp şunu kurun:\n"
                  "sudo dnf install gstreamer1-plugin-libav libavcodec-freeworld\n"
                  "WebM videolar ek paket olmadan oynar.",
        "ubuntu": "sudo apt install gstreamer1.0-libav gstreamer1.0-plugins-good gstreamer1.0-plugins-ugly",
    },
}


def eksik_paket_komutu(ne):
    return EKSIK_PAKET_KOMUTU[ne].get(dagitim(), EKSIK_PAKET_KOMUTU[ne]["ubuntu"])


# --------------------------------------------------------------------------- #
#  Otomatik güncelleme
# --------------------------------------------------------------------------- #
def surum_demeti(metin):
    return tuple(int(x) for x in re.findall(r"\d+", metin)[:3])


def _indir(url):
    istek = urllib.request.Request(url, headers={"User-Agent": f"{UYGULAMA_ADI}/{SURUM}",
                                                 "Cache-Control": "no-cache"})
    with urllib.request.urlopen(istek, timeout=20) as yanit:
        return yanit.read().decode("utf-8")


def degisiklik_ozeti(surum):
    """CHANGELOG.md içinden verilen sürümün maddelerini döndürür."""
    try:
        metin = _indir(DEGISIKLIK_URL)
    except Exception:
        return ""
    m = re.search(r"^## \[?v?" + re.escape(surum) + r"\b.*?\n(.*?)(?=^## |\Z)", metin, re.M | re.S)
    if not m:
        return ""
    satirlar = [s.strip()[2:] for s in m.group(1).splitlines() if s.strip().startswith(("- ", "* "))]
    return "\n".join("• " + re.sub(r"[*`]", "", s) for s in satirlar[:5])


def guncellemeyi_denetle():
    """(yeni_surum, kaynak) ya da (None, None). Ağ hatasında istisna fırlatır."""
    kaynak = _indir(GUNCELLEME_URL)
    m = re.search(r'^SURUM = "([0-9.]+)"', kaynak, re.M)
    if not m or surum_demeti(m.group(1)) <= surum_demeti(SURUM):
        return None, None
    compile(kaynak, "canli_duvar_kagidi.py", "exec")  # bozuk dosyayı asla kurma
    return m.group(1), kaynak


def kurulu_kopya_mi():
    """Yalnızca --kur ile kurulan kopya kendini günceller (git klonuna dokunulmaz)."""
    return os.path.dirname(os.path.realpath(__file__)) == os.path.realpath(KURULUM_DIZINI)


def yeniden_baslatma_argumanlari():
    tek_seferlik = {"--ac-kapa", "--kapat", "--animasyon", "--guncelle", "--kur", "--kaldir"}
    return [a for a in sys.argv[1:] if a not in tek_seferlik]


def guncellemeyi_kur(kaynak):
    """Çalışan dosyanın yerine yenisini koyar. Yazılan yolu döndürür."""
    hedef = os.path.realpath(__file__)
    gecici = hedef + ".yeni"
    with open(gecici, "w") as f:
        f.write(kaynak)
    os.chmod(gecici, 0o755)
    os.replace(gecici, hedef)
    return hedef


def bildir(baslik, govde=""):
    simge = os.path.expanduser(f"~/.local/share/icons/hicolor/256x256/apps/{UYGULAMA_ADI}.png")
    try:
        subprocess.Popen(["notify-send", "-a", "Canlı Duvar Kağıdı", "-i", simge, baslik, govde],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        print(baslik, govde, sep="\n")


def video_boyutu(yol):
    """(genişlik, yükseklik) ya da bilinmiyorsa None."""
    Gst.init(None)
    try:
        boru = Gst.parse_launch(f'uridecodebin uri="{Gio.File.new_for_path(yol).get_uri()}" '
                                '! appsink name=s caps=video/x-raw(ANY)')
    except GLib.Error:
        return None
    try:
        boru.set_state(Gst.State.PAUSED)
        if boru.get_state(5 * Gst.SECOND)[0] != Gst.StateChangeReturn.SUCCESS:
            return None
        ornek = boru.get_by_name("s").emit("pull-preroll")
        if not ornek:
            return None
        yapi = ornek.get_caps().get_structure(0)
        return yapi.get_value("width"), yapi.get_value("height")
    finally:
        boru.set_state(Gst.State.NULL)


def kucultme_kodlayicisi():
    """Sistemde bulunan ilk kodlayıcı: (gst-launch parçaları, uzantı).

    x264enc Ubuntu'da plugins-ugly ile gelir; Fedora'da yoktur, orada OpenH264
    (Fedora'nın Cisco deposu) ya da her yerde bulunan VP8 kullanılır."""
    Gst.init(None)
    if Gst.ElementFactory.find("x264enc"):
        return (["x264enc", "speed-preset=fast", "bitrate=12000", "key-int-max=60", "!",
                 "video/x-h264,profile=high", "!", "mp4mux"], "mp4")
    # openh264enc düz akış verir; mp4mux için h264parse (plugins-bad) gerekir
    if Gst.ElementFactory.find("openh264enc") and Gst.ElementFactory.find("h264parse"):
        return (["openh264enc", "bitrate=12000000", "complexity=low", "!", "h264parse", "!",
                 "mp4mux"], "mp4")
    return (["vp8enc", "deadline=1", "cpu-used=8", "threads=4", "target-bitrate=10000000",
             "keyframe-max-dist=60", "!", "webmmux"], "webm")


def onbellek_yolu(yol, genislik):
    """Büyük videonun ekran boyutuna küçültülmüş kopyasının yolu (dosya adı kaynağa göre değişir)."""
    st = os.stat(yol)
    ad = os.path.splitext(os.path.basename(yol))[0]
    uzanti = kucultme_kodlayicisi()[1]
    return os.path.join(ONBELLEK_DIZINI, f"{ad}-{st.st_size}-{int(st.st_mtime)}-{genislik}.{uzanti}")


def ayarlari_oku():
    try:
        with open(AYAR_DOSYASI) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def ayarlari_yaz(**degerler):
    ayar = ayarlari_oku()
    ayar.update(degerler)
    os.makedirs(os.path.dirname(AYAR_DOSYASI), exist_ok=True)
    with open(AYAR_DOSYASI, "w") as f:
        json.dump(ayar, f, ensure_ascii=False, indent=2)

SIMGE_BOYUTU = 64
HUCRE_G, HUCRE_Y = 110, 112
KENAR = 16


def masaustu_dizini():
    yol = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP)
    if yol and os.path.isdir(yol):
        return yol
    for aday in ("~/Masaüstü", "~/Desktop"):
        aday = os.path.expanduser(aday)
        if os.path.isdir(aday):
            return aday
    return os.path.expanduser("~")


# --------------------------------------------------------------------------- #
#  Arka plan kaynakları
# --------------------------------------------------------------------------- #
class AnimasyonArkaPlan:
    """Video yoksa çizilen, yavaşça akan renkli bulutlar + parçacıklar."""

    RENKLER = [(0.95, 0.35, 0.55), (0.35, 0.45, 0.95), (0.25, 0.85, 0.75),
               (0.75, 0.40, 0.95), (0.98, 0.65, 0.30)]

    def __init__(self):
        self.t = 0.0
        self.bulutlar = [dict(renk=r, fx=random.uniform(.05, .12), fy=random.uniform(.05, .12),
                              px=random.uniform(0, 6.28), py=random.uniform(0, 6.28),
                              r=random.uniform(.35, .6)) for r in self.RENKLER]
        self.parcaciklar = [[random.random(), random.random(), random.uniform(.6, 2.4),
                             random.uniform(.004, .02)] for _ in range(90)]

    def ilerle(self, dt):
        self.t += dt
        for p in self.parcaciklar:
            p[1] -= p[3] * dt
            p[0] += math.sin(self.t * .5 + p[2] * 3) * .0006
            if p[1] < -0.02:
                p[0], p[1] = random.random(), 1.02

    def ciz(self, cr, w, h):
        cr.set_source_rgb(0.04, 0.03, 0.09)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_ADD)
        for b in self.bulutlar:
            x = w * (0.5 + 0.42 * math.sin(self.t * b["fx"] * 6.28 + b["px"]))
            y = h * (0.5 + 0.42 * math.cos(self.t * b["fy"] * 6.28 + b["py"]))
            r = max(w, h) * b["r"]
            g = cairo.RadialGradient(x, y, 0, x, y, r)
            cr_, cg, cb = b["renk"]
            g.add_color_stop_rgba(0, cr_, cg, cb, 0.38)
            g.add_color_stop_rgba(1, cr_, cg, cb, 0.0)
            cr.set_source(g)
            cr.paint()
        for x, y, s, _ in self.parcaciklar:
            parlak = 0.35 + 0.35 * math.sin(self.t * 2 + s * 10)
            cr.set_source_rgba(1, 1, 1, parlak)
            cr.arc(x * w, y * h, s, 0, 6.2832)
            cr.fill()
        cr.set_operator(cairo.OPERATOR_OVER)


class VideoArkaPlan:
    """GStreamer ile videoyu ekran boyutunda, sessiz ve döngüde çözer."""

    def __init__(self, yol, w, h, fps, hata_bildir=None):
        Gst.init(None)
        self.hata_bildir = hata_bildir
        uri = Gio.File.new_for_path(os.path.abspath(yol)).get_uri()
        self.w, self.h = w, h
        self.kare = None
        self.kare_g = self.kare_y = 0
        # Yalnızca genişliği sabitliyoruz; yükseklik videonun oranından gelir,
        # çizerken ekranı dolduracak şekilde büyütüp ortalıyoruz.
        self.pipeline = Gst.parse_launch(
            f'uridecodebin uri="{uri}" name=d ! videoconvert ! videoscale ! videorate ! '
            f'video/x-raw,format=BGRx,width={w},pixel-aspect-ratio=1/1,framerate={fps}/1 ! '
            'appsink name=s emit-signals=true max-buffers=2 drop=true sync=true')
        self.yol = yol
        sink = self.pipeline.get_by_name("s")
        sink.connect("new-sample", self._yeni_kare)
        bus = self.pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message::eos", lambda *_: self.pipeline.seek_simple(
            Gst.Format.TIME, Gst.SeekFlags.FLUSH | Gst.SeekFlags.KEY_UNIT, 0))
        bus.connect("message::error", self._hata)
        self.pipeline.set_state(Gst.State.PLAYING)

    def _hata(self, _bus, msg):
        err, dbg = msg.parse_error()
        print("Video hatası:", err.message, dbg or "", file=sys.stderr)
        cozucu_yok = (err.matches(Gst.CoreError.quark(), Gst.CoreError.MISSING_PLUGIN) or
                      err.matches(Gst.StreamError.quark(), Gst.StreamError.CODEC_NOT_FOUND) or
                      err.matches(Gst.StreamError.quark(), Gst.StreamError.DECODE))
        if self.hata_bildir and not getattr(self, "_bildirildi", False):
            self._bildirildi = True
            GLib.idle_add(self.hata_bildir, self.yol, err.message, cozucu_yok)

    def _yeni_kare(self, sink):
        sample = sink.emit("pull-sample")
        yapi = sample.get_caps().get_structure(0)
        self.kare_g, self.kare_y = yapi.get_value("width"), yapi.get_value("height")
        buf = sample.get_buffer()
        ok, info = buf.map(Gst.MapFlags.READ)
        if ok:
            self.kare = bytearray(info.data)
            buf.unmap(info)
        return Gst.FlowReturn.OK

    def ilerle(self, dt):
        pass

    def ciz(self, cr, w, h):
        if self.kare is None:
            cr.set_source_rgb(0, 0, 0)
            cr.paint()
            return
        kg, ky = self.kare_g, self.kare_y
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_RGB24, kg)
        if len(self.kare) < stride * ky:
            return
        yuzey = cairo.ImageSurface.create_for_data(self.kare, cairo.FORMAT_RGB24, kg, ky, stride)
        olcek = max(w / kg, h / ky)
        cr.save()
        cr.translate((w - kg * olcek) / 2, (h - ky * olcek) / 2)
        cr.scale(olcek, olcek)
        cr.set_source_surface(yuzey, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_GOOD)
        cr.paint()
        cr.restore()

    def durdur(self):
        self.pipeline.set_state(Gst.State.NULL)


# --------------------------------------------------------------------------- #
#  Masaüstü simgeleri
# --------------------------------------------------------------------------- #
class Simge(Gtk.EventBox):
    def __init__(self, yol):
        super().__init__()
        self.yol = yol
        self.appinfo = None
        ad, gicon = os.path.basename(yol), None

        if yol.endswith(".desktop"):
            try:
                self.appinfo = DesktopAppInfo.new_from_filename(yol)
            except TypeError:
                self.appinfo = None
            if self.appinfo:
                ad = self.appinfo.get_display_name() or ad
                gicon = self.appinfo.get_icon()
        if gicon is None:
            try:
                bilgi = Gio.File.new_for_path(yol).query_info(
                    "standard::icon", Gio.FileQueryInfoFlags.NONE, None)
                gicon = bilgi.get_icon()
            except GLib.Error:
                pass

        kutu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        kutu.set_margin_top(6)
        kutu.set_margin_bottom(6)
        resim = Gtk.Image()
        pix = self._pixbuf(gicon)
        if pix:
            resim.set_from_pixbuf(pix)
        else:
            resim.set_from_icon_name("text-x-generic", Gtk.IconSize.DIALOG)
        etiket = Gtk.Label(label=ad)
        etiket.set_line_wrap(True)
        etiket.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        etiket.set_lines(2)
        etiket.set_ellipsize(Pango.EllipsizeMode.END)
        etiket.set_justify(Gtk.Justification.CENTER)
        etiket.set_max_width_chars(12)
        kutu.pack_start(resim, False, False, 0)
        kutu.pack_start(etiket, False, False, 0)
        self.add(kutu)
        self.set_size_request(HUCRE_G - 8, HUCRE_Y - 8)
        self.set_tooltip_text(ad)
        self.get_style_context().add_class("simge")
        self.set_visible_window(True)

        self.connect("button-press-event", self._tik)
        self.connect("enter-notify-event", lambda *_: self.set_state_flags(Gtk.StateFlags.PRELIGHT, False))
        self.connect("leave-notify-event", lambda *_: self.unset_state_flags(Gtk.StateFlags.PRELIGHT))

    @staticmethod
    def _pixbuf(gicon):
        if gicon is None:
            return None
        try:
            if isinstance(gicon, Gio.FileIcon):
                return GdkPixbuf.Pixbuf.new_from_file_at_size(
                    gicon.get_file().get_path(), SIMGE_BOYUTU, SIMGE_BOYUTU)
            tema = Gtk.IconTheme.get_default()
            ib = tema.lookup_by_gicon(gicon, SIMGE_BOYUTU, Gtk.IconLookupFlags.FORCE_SIZE)
            return ib.load_icon() if ib else None
        except GLib.Error:
            return None

    def _tik(self, _w, olay):
        if olay.type == Gdk.EventType._2BUTTON_PRESS and olay.button == 1:
            self.ac()
        return True

    def ac(self):
        try:
            if self.appinfo:
                self.appinfo.launch([], None)
            else:
                Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(self.yol).get_uri(), None)
        except GLib.Error as e:
            print("Açılamadı:", self.yol, e.message, file=sys.stderr)


CSS = b"""
.simge { background-color: transparent; border-radius: 10px; }
.simge:hover { background-color: rgba(255,255,255,0.18); }
.simge label { color: white; text-shadow: 0 1px 3px rgba(0,0,0,0.9); font-weight: 600; }
"""


# --------------------------------------------------------------------------- #
#  Ana pencere
# --------------------------------------------------------------------------- #
class Masaustu(Gtk.Window):
    def __init__(self, video, fps, dizin=None, zamanlayici=True):
        super().__init__(title="Canlı Duvar Kağıdı")
        ekran = Gdk.Screen.get_default()
        monitor = Gdk.Display.get_default().get_primary_monitor() or \
            Gdk.Display.get_default().get_monitor(0)
        geo = monitor.get_geometry()
        self.w, self.h = geo.width, geo.height
        self.monitor = monitor
        self._calisma_alani_guncelle()
        # Dock veya üst çubuk yer değiştirince simgeleri yeniden diz
        monitor.connect("notify::workarea", lambda *_: (self._calisma_alani_guncelle(),
                                                        self._yenile_planla()))

        self.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_below(True)
        self.stick()
        self.set_default_size(self.w, self.h)
        self.move(geo.x, geo.y)
        self.set_app_paintable(True)

        saglayici = Gtk.CssProvider()
        saglayici.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(ekran, saglayici,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.fps = fps
        self.arkaplan = None
        self.gosterge = None
        self._guncelleniyor = False
        self.arkaplani_degistir(video, kaydet=False)

        # Boş masaüstüne sağ tık -> menü (simgeler kendi tıklamalarını tüketir)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("button-press-event", self._masaustu_tik)

        overlay = Gtk.Overlay()
        self.alan = Gtk.DrawingArea()
        self.alan.connect("draw", self._ciz)
        overlay.add(self.alan)
        self.izgara = Gtk.Fixed()
        self.izgara.set_halign(Gtk.Align.FILL)
        self.izgara.set_valign(Gtk.Align.FILL)
        overlay.add_overlay(self.izgara)
        self.add(overlay)

        self._yenile_id = None
        self.dizin = dizin or masaustu_dizini()
        self.simgeleri_yukle()
        self.izleyici = Gio.File.new_for_path(self.dizin).monitor_directory(
            Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.izleyici.connect("changed", lambda *_: self._yenile_planla())

        self._gosterge_kur()
        if ayarlari_oku().get("otomatik_guncelleme", True):
            GLib.timeout_add_seconds(45, lambda: self._oto_guncelle() and False)
        GLib.timeout_add_seconds(GUNCELLEME_ARALIGI, self._oto_guncelle)

        self.connect("destroy", self._kapat)
        self._son = GLib.get_monotonic_time()
        if zamanlayici:
            GLib.timeout_add(max(1, int(1000 / fps)), self._tik)

    # -- arka plan --
    def arkaplani_degistir(self, video, kaydet=True):
        if video and not os.path.isfile(video):
            print("Video bulunamadı, animasyona dönülüyor:", video, file=sys.stderr)
            video = None
        self.video_kaynak = video
        oynatilacak = video
        if video:
            # 4K gibi ekrandan büyük videoları her karede küçültmek işlemciyi yorar;
            # ekran boyutunda bir kopya varsa onu oynat, yoksa arka planda hazırla.
            kopya = onbellek_yolu(video, self.w)
            if os.path.isfile(kopya):
                oynatilacak = kopya
            else:
                boyut = video_boyutu(video)
                if boyut and boyut[0] > self.w * 1.2:
                    self._kucult(video, kopya)
        self._oynat(oynatilacak)
        if kaydet:
            ayarlari_yaz(video=video)
        self._gosterge_guncelle()

    def _oynat(self, yol):
        if isinstance(self.arkaplan, VideoArkaPlan):
            self.arkaplan.durdur()
        self.arkaplan = VideoArkaPlan(yol, self.w, self.h, self.fps, self._video_hatasi) if yol \
            else AnimasyonArkaPlan()

    def _video_hatasi(self, yol, mesaj, cozucu_yok):
        """Video oynamazsa boş ekranda kalma: animasyona dön ve nedenini söyle.
        Seçim kaydı silinmez; paket kurulunca bir sonraki açılışta video yine oynar."""
        if not (isinstance(self.arkaplan, VideoArkaPlan) and self.arkaplan.yol == yol):
            return False
        self.arkaplan.durdur()
        self.arkaplan = AnimasyonArkaPlan()
        self._gosterge_guncelle()
        if cozucu_yok:
            bildir("Bu video için çözücü eksik", eksik_paket_komutu("video"))
        else:
            bildir("Video oynatılamadı", f"{os.path.basename(yol)}: {mesaj}")
        return False

    def _kucult(self, kaynak, hedef):
        os.makedirs(ONBELLEK_DIZINI, exist_ok=True)
        gecici = hedef + ".yarim"
        komut = ["nice", "-n", "15", "gst-launch-1.0", "-q",
                 "filesrc", f"location={kaynak}", "!", "decodebin", "!", "queue", "!",
                 "videoconvert", "!", "videoscale", "!",
                 f"video/x-raw,width={self.w},pixel-aspect-ratio=1/1", "!",
                 *kucultme_kodlayicisi()[0], "!", "filesink", f"location={gecici}"]
        try:
            pid, *_ = GLib.spawn_async(komut, flags=GLib.SpawnFlags.SEARCH_PATH |
                                       GLib.SpawnFlags.DO_NOT_REAP_CHILD |
                                       GLib.SpawnFlags.STDOUT_TO_DEV_NULL)
        except GLib.Error as e:
            print("Video küçültülemedi:", e.message, file=sys.stderr)
            return
        print("Video ekran boyutuna küçültülüyor (bir kez):", os.path.basename(kaynak))

        def bitti(pid_, durum):
            GLib.spawn_close_pid(pid_)
            if durum == 0 and os.path.getsize(gecici) > 0:
                os.replace(gecici, hedef)
                if self.video_kaynak == kaynak:
                    self._oynat(hedef)
            elif os.path.exists(gecici):
                os.remove(gecici)

        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, pid, bitti)

    def _masaustu_tik(self, _w, olay):
        if olay.type == Gdk.EventType.BUTTON_PRESS and olay.button == 3:
            self._menu_ac(olay)
            return True
        return False

    def _menu_ac(self, olay=None):
        menu = self._menu_olustur()
        menu.attach_to_widget(self, None)
        if olay is not None:
            menu.popup_at_pointer(olay)
        else:
            menu.popup_at_widget(self, Gdk.Gravity.CENTER, Gdk.Gravity.CENTER, None)
        self._menu = menu  # çöp toplayıcı silmesin

    def _menu_olustur(self):
        menu = Gtk.Menu()
        video_var = isinstance(self.arkaplan, VideoArkaPlan)

        def oge(etiket, islev, etkin=True):
            m = Gtk.MenuItem(label=etiket)
            m.set_sensitive(etkin)
            m.connect("activate", lambda *_: islev())
            menu.append(m)

        if video_var:
            baslik = Gtk.MenuItem(label="Oynayan: " + os.path.basename(self.video_kaynak or self.arkaplan.yol))
            baslik.set_sensitive(False)
            menu.append(baslik)
            menu.append(Gtk.SeparatorMenuItem())
        oge("🎬  Arka plan videosu seç…", self._video_sec)
        oge("🌌  Animasyona dön", lambda: self.arkaplani_degistir(None), video_var)
        menu.append(Gtk.SeparatorMenuItem())
        oge("📁  Masaüstü klasörünü aç", lambda: Gio.AppInfo.launch_default_for_uri(
            Gio.File.new_for_path(self.dizin).get_uri(), None))
        oge("🖼️  Sistem arka plan ayarları", lambda: subprocess.Popen(
            ["gnome-control-center", "background"], start_new_session=True))
        menu.append(Gtk.SeparatorMenuItem())
        oge("🔄  Güncellemeleri denetle", lambda: self.guncelle(sessiz=False), not self._guncelleniyor)
        oto = Gtk.CheckMenuItem(label="Otomatik güncelle")
        oto.set_active(ayarlari_oku().get("otomatik_guncelleme", True))
        oto.connect("toggled", lambda m: ayarlari_yaz(otomatik_guncelleme=m.get_active()))
        menu.append(oto)
        menu.append(Gtk.SeparatorMenuItem())
        oge("⏻  Canlı duvar kağıdını kapat", self.destroy)
        surum = Gtk.MenuItem(label=f"Sürüm {SURUM}")
        surum.set_sensitive(False)
        menu.append(surum)
        menu.show_all()
        return menu

    # -- güncelleme --
    def _oto_guncelle(self):
        if ayarlari_oku().get("otomatik_guncelleme", True):
            self.guncelle(sessiz=True)
        return True  # 6 saatte bir tekrar

    def guncelle(self, sessiz=True):
        if self._guncelleniyor:
            return
        self._guncelleniyor = True
        self._gosterge_guncelle()

        def is_parcacigi():
            try:
                yeni, kaynak = guncellemeyi_denetle()
                ozet = degisiklik_ozeti(yeni) if yeni else ""
                GLib.idle_add(self._guncelleme_sonucu, yeni, kaynak, ozet, None, sessiz,
                              priority=GLib.PRIORITY_DEFAULT)
            except Exception as hata:  # ağ yok vb.
                GLib.idle_add(self._guncelleme_sonucu, None, None, "", hata, sessiz,
                              priority=GLib.PRIORITY_DEFAULT)

        threading.Thread(target=is_parcacigi, daemon=True).start()

    def _guncelleme_sonucu(self, yeni, kaynak, ozet, hata, sessiz):
        self._guncelleniyor = False
        self._gosterge_guncelle()
        if hata is not None:
            if not sessiz:
                bildir("Güncelleme denetlenemedi", str(hata))
            return False
        if not yeni:
            if not sessiz:
                bildir("Canlı Duvar Kağıdı güncel", f"Sürüm {SURUM} kullanıyorsunuz.")
            return False
        if not kurulu_kopya_mi():
            bildir(f"Yeni sürüm var: {yeni}", "Bu kopya kurulu değil; güncellemek için "
                   "depo klasöründe 'git pull' çalıştırın.\n" + SURUMLER_SAYFASI)
            return False
        try:
            hedef = guncellemeyi_kur(kaynak)
        except OSError as hata:
            bildir("Güncelleme kurulamadı", str(hata))
            return False
        bildir(f"Canlı Duvar Kağıdı {yeni} sürümüne güncellendi",
               (ozet + "\n\n" if ozet else "") + SURUMLER_SAYFASI)
        # Yeni sürümle, aynı ayarlarla yeniden başla
        if isinstance(self.arkaplan, VideoArkaPlan):
            self.arkaplan.durdur()
        os.execv(sys.executable, [sys.executable, hedef] + yeniden_baslatma_argumanlari())
        return False

    # -- üst çubuk simgesi --
    def _gosterge_kur(self):
        if AppIndicator is None:
            self._tepsi_uyarisi()
            return
        simge = os.path.join(ONBELLEK_DIZINI, "panel-simgesi.svg")
        _yaz(simge, PANEL_SIMGE_SVG)
        g = AppIndicator.Indicator.new(UYGULAMA_ADI, simge,
                                       AppIndicator.IndicatorCategory.APPLICATION_STATUS)
        g.set_title("Canlı Duvar Kağıdı")
        g.set_status(AppIndicator.IndicatorStatus.ACTIVE)
        self.gosterge = g
        self._gosterge_guncelle()

        # Simgeyi üst çubuğa koyacak GNOME eklentisi açık mı? (Fedora'da varsayılan kapalı)
        GLib.timeout_add_seconds(10, self._tepsi_denetle)

    def _tepsi_denetle(self):
        try:
            bag = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            var = bag.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                                "org.freedesktop.DBus", "NameHasOwner",
                                GLib.Variant("(s)", ("org.kde.StatusNotifierWatcher",)),
                                None, 0, -1, None).unpack()[0]
        except GLib.Error:
            var = True
        if not var:
            self._tepsi_uyarisi()
        return False

    def _tepsi_uyarisi(self):
        komut = eksik_paket_komutu("tepsi")
        print("Üst çubuk simgesi görünmüyor. Gerekenler:\n" + komut, file=sys.stderr)
        if not ayarlari_oku().get("tepsi_uyarisi_gosterildi"):
            ayarlari_yaz(tepsi_uyarisi_gosterildi=True)  # bir kez söyle, her açılışta değil
            bildir("Üst çubuk simgesi için eklenti gerekli",
                   komut + "\nMenüye masaüstüne sağ tıklayarak da ulaşabilirsiniz.")

    def _gosterge_guncelle(self):
        if self.gosterge is not None:
            # Menü, o anki duruma (video / animasyon) göre yeniden kurulur
            self._gosterge_menu = self._menu_olustur()
            self.gosterge.set_menu(self._gosterge_menu)

    def _video_sec(self):
        dlg = Gtk.FileChooserDialog(title="Arka plan videosu seç", action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons("İptal", Gtk.ResponseType.CANCEL, "Seç", Gtk.ResponseType.ACCEPT)
        dlg.set_default_response(Gtk.ResponseType.ACCEPT)
        dlg.set_keep_above(True)
        dlg.set_position(Gtk.WindowPosition.CENTER)
        filtre = Gtk.FileFilter()
        filtre.set_name("Videolar")
        filtre.add_mime_type("video/*")
        for u in VIDEO_UZANTILARI:
            filtre.add_pattern(u)
            filtre.add_pattern(u.upper())
        dlg.add_filter(filtre)
        tumu = Gtk.FileFilter()
        tumu.set_name("Tüm dosyalar")
        tumu.add_pattern("*")
        dlg.add_filter(tumu)
        baslangic = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS)
        if self.video_kaynak:
            baslangic = os.path.dirname(self.video_kaynak)
        if baslangic and os.path.isdir(baslangic):
            dlg.set_current_folder(baslangic)

        def cevap(d, yanit):
            yol = d.get_filename() if yanit == Gtk.ResponseType.ACCEPT else None
            d.destroy()
            if yol:
                self.arkaplani_degistir(yol)

        dlg.connect("response", cevap)
        dlg.show()
        dlg.present()

    def _calisma_alani_guncelle(self):
        """Dock ve üst çubuğun kapladığı yeri hesaba kat (simgeler altında kalmasın)."""
        geo, ca = self.monitor.get_geometry(), self.monitor.get_workarea()
        self.alan_x, self.alan_y = ca.x - geo.x, ca.y - geo.y
        self.alan_g, self.alan_y_boy = ca.width, ca.height

    # -- simgeler --
    def _yenile_planla(self):
        if self._yenile_id:
            GLib.source_remove(self._yenile_id)
        self._yenile_id = GLib.timeout_add(300, self._yenile)

    def _yenile(self):
        self._yenile_id = None
        self.simgeleri_yukle()
        return False

    def simgeleri_yukle(self):
        for c in self.izgara.get_children():
            self.izgara.remove(c)
        try:
            ogeler = sorted(os.listdir(self.dizin), key=str.casefold)
        except OSError:
            ogeler = []
        satir_sayisi = max(1, (self.alan_y_boy - 2 * KENAR) // HUCRE_Y)
        i = 0
        for ad in ogeler:
            if ad.startswith("."):
                continue
            yol = os.path.join(self.dizin, ad)
            sutun, satir = divmod(i, satir_sayisi)
            self.izgara.put(Simge(yol), self.alan_x + KENAR + sutun * HUCRE_G,
                            self.alan_y + KENAR + satir * HUCRE_Y)
            i += 1
        self.izgara.show_all()

    # -- çizim --
    def _tik(self):
        simdi = GLib.get_monotonic_time()
        dt = (simdi - self._son) / 1e6
        self._son = simdi
        self.arkaplan.ilerle(dt)
        self.alan.queue_draw()
        return True

    def _ciz(self, _w, cr):
        self.arkaplan.ciz(cr, self.alan.get_allocated_width(), self.alan.get_allocated_height())
        return False

    def _kapat(self, *_):
        if isinstance(self.arkaplan, VideoArkaPlan):
            self.arkaplan.durdur()
        Gtk.main_quit()


# --------------------------------------------------------------------------- #
#  Tek kopya / aç-kapat
# --------------------------------------------------------------------------- #
PID_DOSYASI = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), f"{UYGULAMA_ADI}.pid")


def calisan_pid():
    try:
        pid = int(open(PID_DOSYASI).read().strip())
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            if b"canli_duvar_kagidi" in f.read():
                return pid
    except (OSError, ValueError):
        pass
    return None


def durdur_calisani():
    pid = calisan_pid()
    if pid:
        os.kill(pid, signal.SIGTERM)
        return True
    return False


# --------------------------------------------------------------------------- #
#  Kurulum: simge, uygulama menüsü, masaüstü kısayolu, otomatik başlatma
# --------------------------------------------------------------------------- #
SIMGE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#1b1040"/><stop offset="1" stop-color="#070514"/>
    </linearGradient>
    <radialGradient id="a" cx="0.3" cy="0.35" r="0.55">
      <stop offset="0" stop-color="#f25a8c" stop-opacity="0.95"/><stop offset="1" stop-color="#f25a8c" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="b" cx="0.72" cy="0.6" r="0.55">
      <stop offset="0" stop-color="#5a73f2" stop-opacity="0.95"/><stop offset="1" stop-color="#5a73f2" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="c" cx="0.5" cy="0.85" r="0.45">
      <stop offset="0" stop-color="#40d9bf" stop-opacity="0.85"/><stop offset="1" stop-color="#40d9bf" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="ekran"><rect x="28" y="40" width="200" height="132" rx="10"/></clipPath>
  </defs>
  <rect x="16" y="28" width="224" height="156" rx="20" fill="#2b2b3a"/>
  <g clip-path="url(#ekran)">
    <rect x="28" y="40" width="200" height="132" fill="url(#bg)"/>
    <rect x="28" y="40" width="200" height="132" fill="url(#a)"/>
    <rect x="28" y="40" width="200" height="132" fill="url(#b)"/>
    <rect x="28" y="40" width="200" height="132" fill="url(#c)"/>
    <g fill="#fff">
      <circle cx="70" cy="70" r="2.5" opacity="0.9"/><circle cx="150" cy="58" r="2" opacity="0.7"/>
      <circle cx="196" cy="96" r="3" opacity="0.8"/><circle cx="110" cy="140" r="2" opacity="0.6"/>
      <circle cx="176" cy="150" r="2.5" opacity="0.9"/><circle cx="56" cy="128" r="1.8" opacity="0.7"/>
    </g>
    <g fill="#fff" opacity="0.85">
      <rect x="40" y="52" width="20" height="16" rx="4"/><rect x="40" y="76" width="20" height="16" rx="4"/>
      <rect x="40" y="100" width="20" height="16" rx="4"/>
    </g>
    <path d="M118 88 L118 124 L148 106 Z" fill="#fff" opacity="0.95"/>
  </g>
  <rect x="108" y="184" width="40" height="26" fill="#2b2b3a"/>
  <rect x="76" y="206" width="104" height="14" rx="7" fill="#3a3a4d"/>
</svg>
"""


# Üst çubukta diğer simgelerle uyumlu, tek renk (beyaz) küçük simge
PANEL_SIMGE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">
  <g fill="#ffffff">
    <path d="M2 2.5h12a1 1 0 0 1 1 1v7.5a1 1 0 0 1-1 1H2a1 1 0 0 1-1-1V3.5a1 1 0 0 1 1-1zm.5 1.5v6.5h11V4z"/>
    <path d="M6.5 5.2v4.1l3.6-2.05z"/>
    <rect x="5" y="13" width="6" height="1.5" rx=".75"/>
  </g>
</svg>
"""


def _yaz(yol, icerik, calistirilabilir=False):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w") as f:
        f.write(icerik)
    if calistirilabilir:
        os.chmod(yol, 0o755)


def kur(video, fps):
    os.makedirs(KURULUM_DIZINI, exist_ok=True)
    hedef = os.path.join(KURULUM_DIZINI, "canli_duvar_kagidi.py")
    if os.path.abspath(__file__) != hedef:
        shutil.copy2(os.path.abspath(__file__), hedef)
    arg = f"--fps {fps}"
    if video:
        vhedef = os.path.join(KURULUM_DIZINI, "arkaplan" + os.path.splitext(video)[1])
        if os.path.abspath(video) != vhedef:
            shutil.copy2(video, vhedef)
        # Komut satırına yazmıyoruz; menüden yapılan seçim her açılışta geçerli kalsın
        ayarlari_yaz(video=vhedef)

    # Simge (svg + 256px png), diğer özel kısayollarla aynı yerde
    simgeler = os.path.expanduser("~/.local/share/icons/hicolor")
    svg = os.path.join(simgeler, "scalable/apps", f"{UYGULAMA_ADI}.svg")
    _yaz(svg, SIMGE_SVG)
    png = os.path.join(simgeler, "256x256/apps", f"{UYGULAMA_ADI}.png")
    os.makedirs(os.path.dirname(png), exist_ok=True)
    GdkPixbuf.Pixbuf.new_from_file_at_size(svg, 256, 256).savev(png, "png", [], [])
    subprocess.run(["gtk-update-icon-cache", "-f", "-t", simgeler],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)

    ortak = ("[Desktop Entry]\nType=Application\nName=Canlı Duvar Kağıdı\n"
             "GenericName=Hareketli masaüstü arka planı\n"
             "Comment=Canlı duvar kağıdını açar / kapatır\n"
             f"Icon={png}\nTerminal=false\nCategories=Utility;\n"
             "Keywords=wallpaper;live;duvar;kağıdı;arka plan;\n"
             "StartupWMClass=Canli_duvar_kagidi.py\n")
    # Uygulama menüsü ve masaüstü kısayolu: tıklayınca aç / kapat
    menu = ortak + f'Exec=python3 "{hedef}" --ac-kapa {arg}\n'
    menu_yol = os.path.expanduser(f"~/.local/share/applications/{UYGULAMA_ADI}.desktop")
    _yaz(menu_yol, menu, True)
    masaustu_yol = os.path.join(masaustu_dizini(), f"{UYGULAMA_ADI}.desktop")
    _yaz(masaustu_yol, menu, True)
    subprocess.run(["gio", "set", masaustu_yol, "metadata::trusted", "true"], check=False)
    subprocess.run(["update-desktop-database", os.path.dirname(menu_yol)],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)

    # Oturum açılışında başlat
    _yaz(AUTOSTART, ortak + "NoDisplay=true\nX-GNOME-Autostart-enabled=true\n"
         "X-GNOME-Autostart-Delay=3\n" + f'Exec=python3 "{hedef}" {arg}\n')

    print("Program:", hedef)
    print("Simge:", png)
    print("Uygulama menüsü:", menu_yol)
    print("Masaüstü kısayolu:", masaustu_yol)
    print("Otomatik başlatma:", AUTOSTART)


def kaldir():
    if os.path.exists(AUTOSTART):
        os.remove(AUTOSTART)
        print("Otomatik başlatma kaldırıldı.")
    else:
        print("Otomatik başlatma zaten yok.")


def main():
    p = argparse.ArgumentParser(description="Canlı duvar kağıdı + masaüstü simgeleri")
    p.add_argument("video", nargs="?", help="Arka planda oynatılacak video (isteğe bağlı)")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--kur", action="store_true", help="Simge, kısayol ve otomatik başlatma kur")
    p.add_argument("--kaldir", action="store_true", help="Otomatik başlatmayı kaldır")
    p.add_argument("--ac-kapa", action="store_true", help="Çalışıyorsa kapat, değilse aç")
    p.add_argument("--kapat", action="store_true", help="Çalışan duvar kağıdını kapat")
    p.add_argument("--animasyon", action="store_true",
                   help="Kayıtlı videoyu unut, animasyonla başla")
    p.add_argument("--guncelle", action="store_true", help="Yeni sürüm varsa indirip kur")
    p.add_argument("--surum", action="version", version=f"Canlı Duvar Kağıdı {SURUM}")
    a = p.parse_args()

    if a.guncelle:
        yeni, kaynak = guncellemeyi_denetle()
        if not yeni:
            print(f"Güncel: {SURUM}")
            return
        if not kurulu_kopya_mi():
            print(f"Yeni sürüm var: {yeni}. Bu kopya kurulu değil, 'git pull' ile güncelleyin.")
            return
        print(f"{SURUM} → {yeni}:", guncellemeyi_kur(kaynak))
        print(degisiklik_ozeti(yeni))
        eski = calisan_pid()
        if eski and eski != os.getpid():
            os.kill(eski, signal.SIGTERM)
            for _ in range(50):  # eskisi kapanana kadar bekle
                if not os.path.exists(f"/proc/{eski}"):
                    break
                GLib.usleep(100000)
            subprocess.Popen([sys.executable, os.path.realpath(__file__)], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return

    if a.video and not os.path.isfile(a.video):
        p.error(f"video bulunamadı: {a.video}")
    if a.animasyon:
        ayarlari_yaz(video=None)
    if a.kur:
        return kur(a.video, a.fps)
    if a.kaldir:
        return kaldir()
    if a.kapat or a.ac_kapa:
        if durdur_calisani():
            return
        if a.kapat:
            return
    elif calisan_pid() not in (None, os.getpid()):  # güncellemeden sonra kendimiz olabiliriz
        print("Zaten çalışıyor.")
        return

    with open(PID_DOSYASI, "w") as f:
        f.write(str(os.getpid()))
    video = a.video or ayarlari_oku().get("video")
    pencere = Masaustu(video, a.fps)
    try:
        gi.require_version("GLibUnix", "2.0")
        from gi.repository import GLibUnix
        sinyal_ekle = GLibUnix.signal_add
    except (ValueError, ImportError, AttributeError):
        sinyal_ekle = GLib.unix_signal_add
    for sinyal in (signal.SIGTERM, signal.SIGINT):
        sinyal_ekle(GLib.PRIORITY_DEFAULT, sinyal, lambda: pencere.destroy() or False)
    pencere.show_all()
    try:
        Gtk.main()
    finally:
        if calisan_pid() == os.getpid():
            os.remove(PID_DOSYASI)


if __name__ == "__main__":
    main()
