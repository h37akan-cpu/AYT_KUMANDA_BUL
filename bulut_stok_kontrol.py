import json
import time
import requests
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
ANA = ROOT / "ana_model_veritabani.json"
YAYIN = ROOT / "yayin" / "modeller.json"

SITE = "https://www.aytticaret.com.tr/urun/"
CANLI = "https://frabjous-lolly-7ba267.netlify.app/modeller.json"


def main():
    kayitlar = json.loads(ANA.read_text(encoding="utf-8"))
    urunler = {x["id"]: x for x in kayitlar}

    if not urunler:
        raise RuntimeError("Ana veritabani bos")

    session = requests.Session()
    uygun = set()

    for uid, x in urunler.items():
        url = SITE + x["slug"]
        r = session.get(url, timeout=45)

        if r.status_code == 404:
            print(uid, "ERISILEMIYOR")
            time.sleep(30)
            continue

        r.raise_for_status()

        if r.url.rstrip("/") != url.rstrip("/"):
            raise RuntimeError(f"Beklenmeyen yonlendirme: {uid}")

        soup = BeautifulSoup(r.text, "html.parser")

        q = soup.select_one(
            "[data-stockamount][data-context=detail]"
        )

        v = soup.select_one(
            "link[itemprop=availability]"
        )

        durum = v.get("href", "") if v else ""

        if durum.endswith("/OutOfStock"):
            print(uid, "STOK YOK")

        elif durum.endswith("/InStock") and q:
            stok = float(q["data-stockamount"])

            if stok > 0:
                uygun.add(uid)

            print(uid, "STOK:", stok)

        else:
            raise RuntimeError(
                f"Stok bilgisi dogrulanamadi: {uid}"
            )

        time.sleep(30)

    yeni = [x for x in kayitlar if x["id"] in uygun]

    if not yeni:
        raise RuntimeError("Tum urunler elendi, manuel kontrol gerekli")

    r = session.get(CANLI, timeout=30)
    r.raise_for_status()

    degisti = yeni != r.json()

    YAYIN.write_text(
        json.dumps(yeni, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("TOPLAM KUMANDA:", len(urunler))
    print("STOKTA:", len(uygun))
    print("GIZLENEN:", len(urunler) - len(uygun))
    print("ESLESME:", len(yeni))

    if degisti:
        print("YAYIN GUNCELLEMESI GEREKIYOR")
    else:
        print("DEGISIKLIK YOK")

    import os

    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"changed={str(degisti).lower()}\n")


if __name__ == "__main__":
    main()
