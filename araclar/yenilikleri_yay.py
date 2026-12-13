#!/usr/bin/env python3
"""CHANGELOG.md'den websitenin "Yenilikler" bölümünü ve sürüm rozetini üretir.

Her sürümde çalıştırılır:  python3 araclar/yenilikleri_yay.py
--denetle ile yalnızca sitenin güncel olup olmadığına bakar (CI için).
"""
import html
import re
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
GUNLUK = KOK / "CHANGELOG.md"
SITE = KOK / "site" / "index.html"
PROGRAM = KOK / "canli_duvar_kagidi.py"
DEPO = "https://github.com/Denizstyy/canli-duvar-kagidi"
AYLAR = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()


def surumler():
    metin = GUNLUK.read_text()
    for m in re.finditer(r"^## \[(\d+\.\d+\.\d+)\] - (\d{4})-(\d\d)-(\d\d)\n(.*?)(?=^## |\Z)",
                         metin, re.M | re.S):
        maddeler = [s.strip()[2:] for s in m.group(5).splitlines() if s.strip().startswith("- ")]
        tarih = f"{int(m.group(4))} {AYLAR[int(m.group(3)) - 1]} {m.group(2)}"
        yield m.group(1), tarih, maddeler


def satir_ici(metin):
    metin = html.escape(metin, quote=False)
    metin = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", metin)
    metin = re.sub(r"\*(.+?)\*", r"<em>\1</em>", metin)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", metin)


def bolum_uret():
    parcalar = []
    for i, (surum, tarih, maddeler) in enumerate(surumler()):
        etiket = '<span class="yeni-etiket">En yeni</span>' if i == 0 else ""
        lis = "\n".join(f"        <li>{satir_ici(m)}</li>" for m in maddeler)
        parcalar.append(
            f'    <article class="surum{" son" if i == 0 else ""}">\n'
            f'      <header><a href="{DEPO}/releases/tag/v{surum}"><b>v{surum}</b></a>'
            f'<time>{tarih}</time>{etiket}</header>\n      <ul>\n{lis}\n      </ul>\n    </article>')
    return "\n".join(parcalar)


def program_surumu():
    return re.search(r'^SURUM = "([\d.]+)"', PROGRAM.read_text(), re.M).group(1)


def main():
    son = next(surumler())[0]
    if son != program_surumu():
        sys.exit(f"CHANGELOG'daki son sürüm ({son}) programdaki SURUM ({program_surumu()}) ile aynı değil")
    eski = SITE.read_text()
    yeni, adet = re.subn(r"(<!-- YENILIKLER:BASLA -->).*?(\n[ \t]*<!-- YENILIKLER:BITIR -->)",
                         lambda m: m.group(1) + "\n" + bolum_uret() + m.group(2), eski, flags=re.S)
    if adet != 1:
        sys.exit("site/index.html içinde YENILIKLER işaretleri bulunamadı")
    yeni = re.sub(r'(<span class="rozet-surum">)v[\d.]+(</span>)', rf"\g<1>v{son}\g<2>", yeni)
    if "--denetle" in sys.argv:
        if yeni != eski:
            sys.exit("Site güncel değil: python3 araclar/yenilikleri_yay.py çalıştırın")
        print("Site güncel:", son)
        return
    SITE.write_text(yeni)
    print("Site güncellendi:", son)


if __name__ == "__main__":
    main()
