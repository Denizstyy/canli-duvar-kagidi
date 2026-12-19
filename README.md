<p align="center"><img src="site/simge.png" width="128" alt="Canlı Duvar Kağıdı simgesi"></p>

<h1 align="center">Canlı Duvar Kağıdı</h1>

<p align="center">GNOME masaüstü için hareketli duvar kağıdı. Masaüstündeki uygulamaların da üstünde görünür.</p>

<p align="center">
  <a href="https://github.com/Denizstyy/canli-duvar-kagidi/releases/latest"><img alt="Son sürüm" src="https://img.shields.io/github/v/release/Denizstyy/canli-duvar-kagidi?label=s%C3%BCr%C3%BCm&color=f25a8c"></a>
  <a href="CHANGELOG.md"><img alt="Yenilikler" src="https://img.shields.io/badge/yenilikler-CHANGELOG-5a73f2"></a>
  <a href="https://canli-duvar-kagidi.vercel.app"><img alt="Website" src="https://img.shields.io/badge/website-vercel-40d9bf"></a>
</p>

![Ekran görüntüsü](site/ekran-goruntusu.jpg)

🎬 **Demo video:** [canli-duvar-kagidi.vercel.app/#demo](https://canli-duvar-kagidi.vercel.app/#demo) · [demo.mp4](site/demo.mp4)

## Özellikler

- **Hareketli arka plan:** Kendi animasyonunu çizer (akan renkli bulutlar ve parçacıklar) ya da seçtiğin videoyu sessiz ve döngüde oynatır. Video, oranı bozulmadan ekranı dolduracak şekilde ölçeklenir. 4K gibi ekrandan büyük videoların ekran boyutunda bir kopyası ilk seçimde bir kez hazırlanır (`~/.cache/canli-duvar-kagidi`), böylece işlemci daha az yorulur.
- **Sağ tık menüsü:** Boş masaüstüne sağ tıkla, *Arka plan videosu seç…* ile istediğin videoyu seç. Seçim hatırlanır, bir sonraki açılışta da o video oynar. *Animasyona dön* ile geri dönersin.
- **Masaüstü simgeleri:** `~/Masaüstü` klasöründeki uygulamaları ve dosyaları gerçek simgeleriyle gösterir. Çift tıklayınca açar, klasör değişince kendini yeniler.
- **Pencerelerin altında durur:** Masaüstü katmanına yerleşir, görev çubuğunda görünmez.
- **Üst çubuk simgesi:** Sağ üstteki simgelerin yanında (Discord, ağ, ses…) kendi simgesi görünür. Tıklayınca aynı menü açılır: video seç, animasyona dön, kapat. (Ubuntu'da hazır gelir; Fedora'da kurulum komutu gereken eklentiyi kurup açar.)
- **Simgeli kısayol:** Uygulama menüsüne ve masaüstüne bir aç/kapat kısayolu ekler.
- **Otomatik başlatma:** Oturum açılınca kendiliğinden başlar.
- **Otomatik güncelleme:** Açılışta ve 6 saatte bir yeni sürüm olup olmadığına bakar. Varsa indirir, kendini yeniden başlatır ve yenilikleri bildirimle gösterir. Menüdeki *Otomatik güncelle* kutusuyla kapatılabilir.

## Yenilikler

Her sürüm [CHANGELOG.md](CHANGELOG.md) dosyasında, [GitHub Sürümler](https://github.com/Denizstyy/canli-duvar-kagidi/releases) sayfasında ve [websitede](https://canli-duvar-kagidi.vercel.app/#yenilikler) duyurulur.

## Kurulum

```bash
curl -fsSL https://raw.githubusercontent.com/Denizstyy/canli-duvar-kagidi/main/kur.sh | bash
```

Video ile kurmak için:

```bash
curl -fsSL https://raw.githubusercontent.com/Denizstyy/canli-duvar-kagidi/main/kur.sh | bash -s -- ~/Videolar/video.mp4
```

Elle kurmak için:

```bash
git clone https://github.com/Denizstyy/canli-duvar-kagidi.git
cd canli-duvar-kagidi
python3 canli_duvar_kagidi.py --kur
```

## Kullanım

| Komut | Ne yapar |
|---|---|
| `python3 canli_duvar_kagidi.py` | Animasyonlu arka planı başlatır |
| `python3 canli_duvar_kagidi.py video.mp4` | Videoyu arka plan yapar |
| `--fps 24` | Kare hızını ayarlar (varsayılan 30) |
| `--ac-kapa` | Çalışıyorsa kapatır, değilse açar |
| `--kapat` | Çalışan duvar kağıdını kapatır |
| `--kur [video]` | Simge, kısayol ve otomatik başlatmayı kurar |
| `--kaldir` | Otomatik başlatmayı kaldırır |
| `--animasyon` | Kayıtlı videoyu unutur, animasyonla başlar |
| `--guncelle` | Yeni sürüm varsa indirir, kurar ve yeniden başlatır |
| `--surum` | Kurulu sürümü gösterir |

## Gereksinimler

Ubuntu/Debian veya Fedora, GNOME (Wayland veya X11), Python 3, PyGObject, GTK 3, GStreamer.
Kurulum komutu dağıtımı kendisi tanır; elle kurmak isterseniz:

**Ubuntu / Debian**

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-gstreamer-1.0 \
  gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-ugly gstreamer1.0-libav \
  gir1.2-ayatanaappindicator3-0.1 libnotify-bin
```

**Fedora**

```bash
sudo dnf install python3-gobject gtk3 gstreamer1-plugins-base gstreamer1-plugins-good \
  gstreamer1-plugin-openh264 libayatana-appindicator-gtk3 gnome-shell-extension-appindicator libnotify
gnome-extensions enable appindicatorsupport@rgcjonas.gmail.com   # oturumu kapatıp açınca simge görünür
```

Fedora'da WebM videolar hemen oynar. Her tür MP4 (H.264) için [RPM Fusion](https://rpmfusion.org/Configuration)'ı açıp
`sudo dnf install gstreamer1-plugin-libav libavcodec-freeworld` kurun. Çözücü eksikse program animasyona döner ve ne kurulacağını bildirir.

## Bilinen durum

Ubuntu'nun kendi masaüstü simgeleri eklentisi (Desktop Icons NG) de açıksa simgeler iki kat görünebilir. Simgeleri artık bu program gösterdiği için o eklentiyi kapatabilirsin:

```bash
gnome-extensions disable ding@rastersoft.com
```

## Ekran görüntüsü ve demoyu yeniden üretmek

```bash
python3 araclar/demo_kaydet.py
```

Programı görünmez bir pencerede örnek simgelerle çizdirir ve `site/` içine `ekran-goruntusu.jpg` ile `demo.mp4` dosyalarını yazar. Kendi masaüstün kayda girmez.

## Lisans

MIT
