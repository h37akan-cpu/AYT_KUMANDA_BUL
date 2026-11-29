import json
import time
import re
import requests
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
SITE = "https://www.aytticaret.com.tr"
ANA = ROOT / "ana_model_veritabani.json"
ADAY = ROOT / "arastirma_adaylari.json"

NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}

session = requests.Session()
session.headers["User-Agent"] = "AYT-Kumanda-Arastirma/1.0"


def xml_oku(url):
    if urlparse(url).hostname != "www.aytticaret.com.tr":
        raise RuntimeError("Beklenmeyen kaynak")

    r = session.get(url, timeout=60)
    r.raise_for_status()
    sonuc = ET.fromstring(r.content)
    time.sleep(30)
    return sonuc


def main():
    mevcut = json.loads(ANA.read_text(encoding="utf-8"))
    bilinen = {x["slug"] for x in mevcut}

    index = xml_oku(SITE + "/sitemap.xml")

    haritalar = sorted({
        x.text for x in index.findall(".//s:loc", NS)
        if x.text and "sitemap_product_" in x.text
    })

    if not haritalar:
        raise RuntimeError("Urun haritasi bulunamadi")

    adaylar = {}

    for no, harita in enumerate(haritalar, 1):
        xml = xml_oku(harita)

        for urun in xml.findall("s:url", NS):
            url = urun.findtext("s:loc", "", NS)
            tarih = urun.findtext("s:lastmod", "", NS)

            adres = urlparse(url)

            if adres.hostname != "www.aytticaret.com.tr":
                continue

            if not adres.path.startswith("/urun/"):
                continue

            slug = adres.path.split("/urun/", 1)[1]

            if slug in bilinen:
                continue

            if not re.search(r"kumanda", slug, re.I):
                continue

            if not re.search(
                r"(?:^|-)(tv|lcd|led|oled|qled|televizyon)(?:-|$)",
                slug, re.I
            ):
                continue

            if re.search(
                r"(?:^|-)(uydu|klima|dvd|soundbar|box)(?:-|$)",
                slug, re.I
            ):
                continue

            adaylar[slug] = {
                "slug": slug,
                "url": url,
                "guncelleme": tarih,
                "durum": "ARASTIRILACAK"
            }

        print(
            "HARITA:", no, "/", len(haritalar),
            "ADAY:", len(adaylar),
            flush=True
        )

    sonuc = sorted(
        adaylar.values(),
        key=lambda x: x["guncelleme"],
        reverse=True
    )

    gecici = ADAY.with_suffix(".tmp")
    gecici.write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    gecici.replace(ADAY)

    print("ARASTIRMA ADAYI:", len(sonuc))
    print("MEVCUT ESLESMELER KORUNDU")
    print("URUN KESIF TESTI TAMAMLANDI")


if __name__ == "__main__":
    main()
