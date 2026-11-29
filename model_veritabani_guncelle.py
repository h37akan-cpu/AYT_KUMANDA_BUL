import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
ANA = ROOT / "ana_model_veritabani.json"
ADAY = ROOT / "guvenli_yayin_adaylari.json"


def oku(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def main():
    mevcut = oku(ANA)
    adaylar = oku(ADAY)

    if not mevcut:
        raise RuntimeError("Ana veritabani bos")

    bilinen = {
        (str(x["id"]), x["marka"].upper(), x["model"].upper())
        for x in mevcut
    }

    yeni = []
    bekleyen = 0

    for x in adaylar:
        if x.get("durum") != "DOGRULANDI":
            bekleyen += 1
            continue

        if not all(x.get(k) for k in (
            "id", "marka", "model",
            "urun_adi", "slug", "kaynak"
        )):
            continue

        adres = urlparse(x["kaynak"])

        if adres.scheme != "https":
            continue

        if adres.hostname != "www.merterelektronik.com":
            continue

        anahtar = (
            str(x["id"]),
            x["marka"].upper(),
            x["model"].upper()
        )

        if anahtar in bilinen:
            continue

        yeni.append(x)
        bilinen.add(anahtar)

    sonuc = mevcut + yeni

    if yeni:
        gecici = ANA.with_suffix(".tmp")

        gecici.write_text(
            json.dumps(sonuc, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

        gecici.replace(ANA)

    print("KORUNAN ESKI ESLESME:", len(mevcut))
    print("EKLENEN YENI ESLESME:", len(yeni))
    print("DOGRULAMA BEKLEYEN:", bekleyen)
    print("TOPLAM ESLESME:", len(sonuc))
    print("VERITABANI GUNCELLEME TAMAMLANDI")


if __name__ == "__main__":
    main()
