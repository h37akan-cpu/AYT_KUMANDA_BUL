import json
import time
import requests
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
ADAY = ROOT / "yeni_kaynak_adaylari.json"
SONUC = ROOT / "tedarikci_yeni_sonuclar.json"

GUNLUK_LIMIT = 20
BEKLEME = 30


def oku(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def kaydet(veri):
    gecici = SONUC.with_suffix(".tmp")
    gecici.write_text(
        json.dumps(veri, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    gecici.replace(SONUC)


def main():
    adaylar = oku(ADAY)
    sonuc = oku(SONUC) if SONUC.exists() else []

    tamamlanan = {
        (x["slug"], x["kaynak"]) for x in sonuc
    }

    session = requests.Session()
    session.headers["User-Agent"] = "AYT-Kumanda-Arastirma/1.0"

    sayac = 0

    for x in adaylar:
        if sayac >= GUNLUK_LIMIT:
            break

        anahtar = (x["slug"], x["kaynak"])

        if anahtar in tamamlanan:
            continue

        if urlparse(x["kaynak"]).hostname != "www.merterelektronik.com":
            continue

        try:
            r = session.get(x["kaynak"], timeout=45)

            if r.status_code in (403, 429, 503):
                print("TEDARIKCI SINIRI - TARAMA DURDURULDU")
                break

            r.raise_for_status()

            if urlparse(r.url).hostname != "www.merterelektronik.com":
                raise RuntimeError("Beklenmeyen yonlendirme")

            soup = BeautifulSoup(r.text, "html.parser")

            h = soup.find(
                string=lambda t: t and t.strip() == "Uyumlu Modeller"
            )

            ul = h.parent.find_next_sibling("ul") if h else None

            marka = soup.select_one(".uyumlu-markalar .t2")

            modeller = ul.get_text(" ", strip=True) if ul else ""

            kayit = dict(
                x,
                kaynak_baslik=soup.title.get_text(strip=True)
                if soup.title else "",
                uyumlu_modeller=modeller,
                uyumlu_markalar=marka.get_text(" ", strip=True)
                if marka else "",
                durum="INCELEME_ADAYI"
                if modeller else "MODEL_BILGISI_YOK"
            )

            sonuc.append(kayit)
            kaydet(sonuc)
            tamamlanan.add(anahtar)
            sayac += 1

            print(
                "ARASTIRILAN:", len(sonuc), "/", len(adaylar),
                "MODEL:", "VAR" if modeller else "YOK",
                flush=True
            )

            time.sleep(BEKLEME)

        except Exception as e:
            print("HATA:", str(e))
            break

    print("BU CALISMADA ARASTIRILAN:", sayac)
    print("TOPLAM ARASTIRILAN:", len(sonuc))
    print("MODEL BILGISI BULUNAN:",
          sum(bool(x.get("uyumlu_modeller")) for x in sonuc))
    print("TEDARIKCI ARASTIRMA TAMAMLANDI")


if __name__ == "__main__":
    main()
