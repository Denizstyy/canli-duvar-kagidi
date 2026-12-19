# Değişiklik Günlüğü

Her yeni sürüm buraya, GitHub Sürümler sayfasına ve websitedeki **Yenilikler** bölümüne eklenir.
Kurulu program yeni sürümü kendiliğinden indirir ve bu listeden bir özetle haber verir.

## [1.3.0] - 2026-12-19

- **Fedora desteği:** Kurulum komutu artık Fedora'yı tanır ve paketleri `dnf` ile kurar. Üst çubuk simgesi için gereken GNOME eklentisini de kurup açar (oturumu bir kez kapatıp açmak yeterli).
- **Eksik çözücü uyarısı:** Bir video sistemde çözülemiyorsa (örneğin Fedora'da MP4/H.264) ekran boş kalmaz: animasyona dönülür ve hangi paketin kurulacağı bildirimle söylenir. Seçilen video unutulmaz.
- **Üst çubuk uyarısı:** Simgeyi gösterecek eklenti kapalıysa nasıl açılacağı bir kez söylenir.
- 4K videoyu küçültürken sistemde hangi kodlayıcı varsa o kullanılır (x264, OpenH264 ya da VP8); Fedora'da da çalışır.

## [1.2.0] - 2026-12-13

- **Otomatik güncelleme:** Program açılışta ve 6 saatte bir yeni sürüm olup olmadığına bakar. Varsa indirir, kendini yeniden başlatır ve yenilikleri bildirimle gösterir.
- **Güncellemeleri denetle:** Menüden elle denetleme. *Otomatik güncelle* kutusuyla kapatılabilir.
- **Sürüm bilgisi:** Menünün altında kullanılan sürüm yazar; `--surum` ve `--guncelle` komutları eklendi.

## [1.1.0] - 2026-12-13

- **Üst çubuk simgesi:** Sağ üstteki simgelerin yanında programın kendi simgesi görünür. Tıklayınca menü açılır: video seç, animasyona dön, kapat.
- Eski GLib sürümlerinde açılışta çıkan bir hata düzeltildi.

## [1.0.0] - 2026-12-12

- Animasyonlu arka plan (renkli bulutlar ve parçacıklar) ya da döngüde video.
- Masaüstü klasöründeki dosyalar gerçek simgeleriyle görünür; çift tıklayınca açılır.
- Boş masaüstüne sağ tıklayınca menü: video seç, animasyona dön, ayarlar, kapat.
- Büyük (4K) videolar bir kez ekran boyutuna küçültülür; işlemci yükü düşer.
- Simgeli aç/kapat kısayolu, uygulama menüsü kaydı ve oturum açılışında otomatik başlatma.
