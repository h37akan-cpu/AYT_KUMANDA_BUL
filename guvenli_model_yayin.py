import json
import re
import time
import requests
import unicodedata
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
ANA = ROOT / "ana_model_veritabani.json"
HAM = ROOT / "tedarikci_yeni_sonuclar.json"
SONUC = ROOT / "guvenli_yayin_adaylari.json"

KURALLAR = {
    "LG": r"\b\d{2}[A-Z]{2}\d{3,4}[A-Z]{0,3}\b",
    "SAMSUNG": r"\b(?:UE|UN|UA|QE|QA)\d{2}[A-Z]{1,3}\d{3,4}[A-Z0-9]{0,8}\b",
    "PHILIPS": r"\b\d{2}(?:PUS|PFS|PFT|PUT|OLED|PFL)\d{4}(?:/\d{2})?\b",
    "SONY": r"\b(?:KD|KDL|XR)-\d{2}[A-Z]{1,3}\d{3,4}[A-Z]{0,2}\b"
}


def oku(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def norm(s):
    s = unicodedata.normalize("NFKD", str(s).upper())
    return re.sub(r"[^A-Z0-9]", "", s)


def model_var(metin, model):
    return bool(re.search(
        r"(?<![A-Z0-9/-])" + re.escape(model) +
        r"(?![A-Z0-9/-])",
        metin.upper()
    ))


def main():
    mevcut = oku(ANA)
    ham = oku(HAM)

    bilinen = {
        (x["id"], x["marka"], x["model"])
        for x in mevcut
    }

    yeni = {}
    session = requests.Session()

    for x in ham:
        marka = norm(x.get("uyumlu_markalar", ""))
        metin = x.get("uyumlu_modeller", "").upper()

        if marka not in KURALLAR:
            continue

        modeller = set(re.findall(KURALLAR[marka], metin))

        if not modeller:
            continue

        if x["url"] != (
            "https://www.aytticaret.com.tr/urun/" + x["slug"]
        ):
            continue

        try:
            r = session.get(x["url"], timeout=45)

            if r.status_code == 404:
                continue

            r.raise_for_status()

            if r.url.rstrip("/") != x["url"].rstrip("/"):
                continue

            s = BeautifulSoup(r.text, "html.parser")

            baslik = s.select_one("h1")
            urun = s.select_one(
                '[data-context="detail"][data-product-id]'
            )
            stok = s.select_one(
                '[data-context="detail"][data-stockamount]'
            )
            durum = s.select_one('link[itemprop="availability"]')

            if not all((baslik, urun, stok, durum)):
                continue

            if not durum.get("href", "").endswith("/InStock"):
                continue

            if float(stok["data-stockamount"]) <= 0:
                continue

            uid = int(urun["data-product-id"])
            isim = baslik.get_text(" ", strip=True)

            kaynak_baslik = x.get("kaynak_baslik", "")
            kaynak_baslik = re.split(
                r"\s+Fiyat[ıi]\s*[-|]",
                kaynak_baslik,
                maxsplit=1,
                flags=re.I
            )[0]

            if norm(isim) != norm(kaynak_baslik):
                continue

            if marka not in norm(isim):
                continue

            for model in sorted(modeller):

                if not model_var(metin, model):
                    continue

                anahtar = (uid, marka, model)

                if anahtar in bilinen:
                    continue

                yeni[anahtar] = {
                    "id": uid,
                    "marka": marka,
                    "model": model,
                    "urun_adi": isim,
                    "slug": x["slug"],
                    "kaynak": x["kaynak"],
                    "durum": "INCELEME_ADAYI"
                }

        finally:
            time.sleep(30)

    sonuc = list(yeni.values())

    SONUC.write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("KORUNAN ESLESME:", len(mevcut))
    print("YENI GUVENLI ADAY:", len(sonuc))
    print("YENI KUMANDA:", len({x["id"] for x in sonuc}))

    for x in sonuc:
        print(x["marka"], x["model"], x["id"])

    print("DOGRULAMA TESTI TAMAMLANDI")


if __name__ == "__main__":
    main()
