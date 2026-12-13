#!/usr/bin/env python3
"""
Site için ekran görüntüsü ve demo video üretir.

Programı ekrana açmadan, görünmez bir pencerede çizdirir; böylece kendi
masaüstündeki dosyalar ya da açık pencereler kayda girmez. Simgeler geçici
bir klasördeki örnek kısayollardan gelir.

Kullanım:
    python3 araclar/demo_kaydet.py [çıktı_klasörü]   (varsayılan: site/)
"""
import os
import sys
import random
import tempfile

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
random.seed(7)

import canli_duvar_kagidi as cdk  # noqa: E402  (GDK_BACKEND'i de ayarlar)
from canli_duvar_kagidi import Gtk, Gdk, Gst, GdkPixbuf, cairo  # noqa: E402

GEN, YUK, FPS, SANIYE = 1920, 1080, 30, 12
CIKTI = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(KOK, "site"))

ORNEKLER = [
    ("web.desktop", "Web Tarayıcı", "firefox"),
    ("terminal.desktop", "Terminal", "utilities-terminal"),
    ("dosyalar.desktop", "Dosyalar", "org.gnome.Nautilus"),
    ("muzik.desktop", "Müzik", "multimedia-audio-player"),
    ("canli.desktop", "Canlı Duvar Kağıdı", os.path.join(KOK, "site", "simge.svg")),
]


def ornek_masaustu():
    d = tempfile.mkdtemp(prefix="cdk-demo-")
    for dosya, ad, simge in ORNEKLER:
        with open(os.path.join(d, dosya), "w") as f:
            f.write(f"[Desktop Entry]\nType=Application\nName={ad}\nExec=true\nIcon={simge}\n")
    os.mkdir(os.path.join(d, "Projeler"))
    with open(os.path.join(d, "notlar.txt"), "w") as f:
        f.write("demo\n")
    return d


def main():
    os.makedirs(CIKTI, exist_ok=True)
    Gst.init(None)
    pencere = cdk.Masaustu(None, FPS, dizin=ornek_masaustu(), zamanlayici=False)
    pencere.w, pencere.h = GEN, YUK
    # Görünmez kayıtta dock yok: simgeler sol üstten, üst çubuk kadar aşağıdan başlasın
    pencere.alan_x, pencere.alan_y, pencere.alan_y_boy = 0, 32, YUK - 32
    pencere.simgeleri_yukle()

    icerik = pencere.get_child()
    pencere.remove(icerik)
    gorunmez = Gtk.OffscreenWindow()
    gorunmez.set_size_request(GEN, YUK)
    gorunmez.add(icerik)
    gorunmez.show_all()
    simgeler = pencere.izgara.get_children()

    def olaylari_isle():
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)

    def kare_ciz(t):
        # Fare simgelerin üzerinde sırayla geziniyormuş gibi vurgula
        sira = int(t / 1.6) % (len(simgeler) + 2)
        for i, s in enumerate(simgeler):
            if i == sira:
                s.set_state_flags(Gtk.StateFlags.PRELIGHT, False)
            else:
                s.unset_state_flags(Gtk.StateFlags.PRELIGHT)
        olaylari_isle()
        yuzey = cairo.ImageSurface(cairo.FORMAT_RGB24, GEN, YUK)
        icerik.draw(cairo.Context(yuzey))
        yuzey.flush()
        return yuzey

    olaylari_isle()
    # İlk saniyeleri atla ki bulutlar yerine otursun
    pencere.arkaplan.ilerle(20.0)

    # --- Ekran görüntüsü ---
    ss = kare_ciz(0.0)
    png = os.path.join(CIKTI, "ekran-goruntusu.png")
    ss.write_to_png(png)
    pix = GdkPixbuf.Pixbuf.new_from_file(png)
    pix.savev(os.path.join(CIKTI, "ekran-goruntusu.jpg"), "jpeg", ["quality"], ["88"])
    os.remove(png)

    # --- Demo video ---
    mp4 = os.path.join(CIKTI, "demo.mp4")
    pipe = Gst.parse_launch(
        f"appsrc name=k is-live=false format=time caps=video/x-raw,format=BGRx,"
        f"width={GEN},height={YUK},framerate={FPS}/1 ! videoconvert ! videoscale ! "
        "video/x-raw,format=I420,width=1280,height=720 ! "
        "x264enc pass=quant quantizer=24 speed-preset=slow key-int-max=60 ! "
        "video/x-h264,profile=high ! mp4mux faststart=true ! "
        f'filesink location="{mp4}"')
    kaynak = pipe.get_by_name("k")
    pipe.set_state(Gst.State.PLAYING)
    sure = Gst.SECOND // FPS
    for n in range(FPS * SANIYE):
        t = n / FPS
        pencere.arkaplan.ilerle(1 / FPS)
        yuzey = kare_ciz(t)
        buf = Gst.Buffer.new_wrapped(bytes(yuzey.get_data()))
        buf.pts, buf.duration = n * sure, sure
        kaynak.emit("push-buffer", buf)
    kaynak.emit("end-of-stream")
    pipe.get_bus().timed_pop_filtered(Gst.CLOCK_TIME_NONE,
                                      Gst.MessageType.EOS | Gst.MessageType.ERROR)
    pipe.set_state(Gst.State.NULL)

    # Videonun kapak resmi (yüklenirken gösterilir)
    print("Hazır:", os.path.join(CIKTI, "ekran-goruntusu.jpg"), mp4)


if __name__ == "__main__":
    main()
