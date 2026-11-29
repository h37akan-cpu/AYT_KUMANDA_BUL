import json
import re
import time
import requests
import unicodedata
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
ANA = ROOT / "ana_model_veritabani.json"
HAM = ROOT / "tedarikci_yeni_sonuclar.json"
SONUC = ROOT / "guvenli_yayin_adaylari.json"

KURALLAR = {
    "LG": r"\b\d{2}[A-Z]{2}\d{3,4}[A-Z]{0,3}\b",
    "SAMSUNG": r"\b(?:UE|UN|UA|QE|QA|QN)\d{2}[A-Z]{1,3}\d{2,4}[A-Z0-9]{0,8}\b",
    "PHILIPS": r"\b\d{2}(?:PUS|PFS|PFT|PUT|OLED|PFL)\d{4}(?:/\d{2})?\b",
    "SONY": r"\b(?:KD|KDL|XR)-\d{2}[A-Z]{1,3}\d{3,4}[A-Z]{0,2}\b"
}


def oku(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def norm(s):
    s = unicodedata.normalize("NFKD", str(s).upper())
    return re.sub(r"[^A-Z0-9]", "", s)


def marka_bul(baslik):
    bulunan = [
        m for m in KURALLAR
        if re.search(r"\b" + m + r"\b", baslik.upper())
    ]
    return bulunan[0] if len(bulunan) == 1 else ""


def main():
    mevcut = oku(ANA)
    ham = oku(HAM)

    bilinen = {
        (str(x["id"]), x["marka"].upper(), x["model"].upper())
        for x in mevcut
    }

    yeni = {}
    session = requests.Session()
    kontrol = 0

    from datetime import datetime, timezone
    if ham:
        baslangic = (datetime.now(timezone.utc).date().toordinal() * 5) % len(ham)
        ham = ham[baslangic:] + ham[:baslangic]

    for x in ham:

        kaynak = urlparse(x.get("kaynak", ""))

        if kaynak.scheme != "https":
            continue

        if kaynak.hostname != "www.merterelektronik.com":
            continue

        kaynak_baslik = x.get("kaynak_baslik", "")
        kaynak_baslik = re.split(
            r"\s+Fiyat[ıi]\s*[-|]",
            kaynak_baslik,
            maxsplit=1,
            flags=re.I
        )[0]

        marka = marka_bul(kaynak_baslik)
        kaynak_marka = norm(x.get("uyumlu_markalar", ""))

        if marka not in KURALLAR:
            continue

        if kaynak_marka and kaynak_marka != marka:
            continue

        metin = x.get("uyumlu_modeller", "").upper()

        bolum = re.split(
            r"UYUMLU\s+OLDU[ĞG]U\s+TV\s+MODELLER[İI]\s*:",
            metin,
            maxsplit=1
        )

        acik_tv_listesi = len(bolum) == 2

        if acik_tv_listesi:
            metin = bolum[1]
        elif not kaynak_marka:
            continue

        modeller = set(re.findall(KURALLAR[marka], metin))

        if not modeller:
            continue

        eski_modeller = {z[2] for z in bilinen if z[1] == marka and any(str(k["id"]) == z[0] and k["slug"] == x["slug"] for k in mevcut)}
        modeller -= eski_modeller
        if not modeller:
            continue

        if x["url"] != (
            "https://www.aytticaret.com.tr/urun/" + x["slug"]
        ):
            continue

        if kontrol >= 5:
            break

        kontrol += 1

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

            if norm(isim) != norm(kaynak_baslik):
                print("BASLIK FARKLI:", isim)
                continue

            if marka_bul(isim) != marka:
                continue

            for model in sorted(modeller):

                anahtar = (str(uid), marka, model)

                if anahtar in bilinen:
                    continue

                yeni[anahtar] = {
                    "id": uid,
                    "marka": marka,
                    "model": model,
                    "urun_adi": isim,
                    "slug": x["slug"],
                    "kaynak": x["kaynak"],
                    "acik_tv_listesi": acik_tv_listesi,
                    "durum": "DOGRULANDI" if acik_tv_listesi else "INCELEME_ADAYI"
                }

        finally:
            time.sleep(30)

    sonuc = list(yeni.values())

    SONUC.write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("KORUNAN ESLESME:", len(mevcut))
    print("YENI MODEL ADAYI:", len(sonuc))
    print("YENI KUMANDA:", len({x["id"] for x in sonuc}))

    for x in sonuc:
        print(x["marka"], x["model"], x["id"])

    print("DOGRULAMA TESTI TAMAMLANDI")


if __name__ == "__main__":
    main()
