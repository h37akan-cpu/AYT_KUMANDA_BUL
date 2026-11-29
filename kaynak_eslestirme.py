import json
import re
from pathlib import Path
from collections import defaultdict
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent


def oku(dosya):
    return json.loads(
        (ROOT / dosya).read_text(encoding="utf-8-sig")
    )


def norm(metin):
    return re.sub(r"[^a-z0-9]", "", metin.lower())


def main():
    adaylar = oku("arastirma_adaylari.json")
    linkler = oku("merter_kumanda_linkleri.json")

    indeks = defaultdict(set)

    for url in linkler:
        adres = urlparse(url)

        if adres.scheme != "https":
            continue

        if adres.hostname != "www.merterelektronik.com":
            continue

        indeks[norm(adres.path)].add(url)

    sonuc = []
    belirsiz = 0

    for x in adaylar:
        slug = x["slug"]

        anahtarlar = {
            norm(slug),
            norm(re.sub(r"-\d+$", "", slug))
        }

        kaynaklar = set()

        for anahtar in anahtarlar:
            kaynaklar.update(indeks.get(anahtar, set()))

        if len(kaynaklar) == 1:
            sonuc.append(dict(
                x,
                kaynak=next(iter(kaynaklar)),
                yontem="ADRES_ADAYI"
            ))

        elif len(kaynaklar) > 1:
            belirsiz += 1

    hedef = ROOT / "yeni_kaynak_adaylari.json"
    gecici = hedef.with_suffix(".tmp")

    gecici.write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    gecici.replace(hedef)

    print("TOPLAM KUMANDA ADAYI:", len(adaylar))
    print("TEDARIKCI LINKI:", len(linkler))
    print("KAYNAK ADAYI:", len(sonuc))
    print("BELIRSIZ KAYNAK:", belirsiz)
    print("KAYNAK ESLESTIRME TAMAMLANDI")


if __name__ == "__main__":
    main()
