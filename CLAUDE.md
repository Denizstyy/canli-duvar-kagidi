# Canlı Duvar Kağıdı — çalışma kuralları

## Her güncelleme her yerde duyurulur

Kullanıcıya görünen her değişiklik bir sürümdür ve şu adımların hepsi yapılır:

1. `canli_duvar_kagidi.py` içindeki `SURUM` değerini artır (yeni özellik: orta hane, düzeltme: son hane).
2. `CHANGELOG.md` en üstüne `## [x.y.z] - YYYY-AA-GG` başlığıyla Türkçe maddeler ekle.
3. `python3 araclar/yenilikleri_yay.py` çalıştır: websitedeki **Yenilikler** bölümünü ve sürüm rozetini günceller.
   Websitenin geri kalanını da (özellik kartları, komut tablosu) yeni özelliğe göre elle güncelle; README'yi de.
4. Commit'i çalışma dalına ve **`main`**'e gönder (kullanıcı her güncellemenin `main`'e gitmesini istedi).
   - `main`'e gelince Vercel websiteyi yeniden yayınlar.
   - `.github/workflows/surum-duyur.yml` GitHub Sürümler sayfasında `vX.Y.Z` sürümünü CHANGELOG notlarıyla açar.
   - Kurulu programlar 6 saat içinde (ya da menüden *Güncellemeleri denetle* ile) yeni sürümü `main`'deki
     `canli_duvar_kagidi.py`'den indirir ve CHANGELOG özetini bildirimle gösterir.

`main`'e gönderilen `canli_duvar_kagidi.py` tüm kullanıcılara otomatik dağıtılır: göndermeden önce
`python3 -m py_compile canli_duvar_kagidi.py` ve `python3 araclar/yenilikleri_yay.py --denetle` geçmeli.
