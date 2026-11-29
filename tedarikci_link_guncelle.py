import json
import time
import requests
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parent
SITE = "https://www.merterelektronik.com"
HEDEF = ROOT / "merter_kumanda_linkleri.json"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}

AGENT = "AYT-Kumanda-Arastirma"
session = requests.Session()
session.headers["User-Agent"] = AGENT

robots = RobotFileParser()


def guvenli(url):
    a = urlparse(url)
    return (
        a.scheme == "https"
        and a.hostname == "www.merterelektronik.com"
    )


def xml_oku(url):
    if not guvenli(url):
        raise RuntimeError("Gecersiz kaynak")

    if not robots.can_fetch(AGENT, url):
        raise RuntimeError("Tarama izni yok")

    r = session.get(url, timeout=60)
    r.raise_for_status()

    if not guvenli(r.url):
        raise RuntimeError("Gecersiz yonlendirme")

    time.sleep(3)
    return ET.fromstring(r.content)


def main():
    r = session.get(SITE + "/robots.txt", timeout=45)
    r.raise_for_status()
    robots.parse(r.text.splitlines())

    if (robots.crawl_delay(AGENT) or 0) > 3:
        raise RuntimeError("Tarama bekleme suresi kontrol edilmeli")

    haritalar = robots.site_maps() or []

    if not haritalar:
        haritalar = [SITE + "/sitemap.xml"]

    bekleyen = list(haritalar)
    taranan = set()
    linkler = set()

    while bekleyen:
        url = bekleyen.pop(0)

        if url in taranan:
            continue

        xml = xml_oku(url)
        taranan.add(url)

        for x in xml.findall("s:sitemap/s:loc", NS):
            if x.text and guvenli(x.text):
                bekleyen.append(x.text)

        for x in xml.findall("s:url/s:loc", NS):
            if x.text and guvenli(x.text):
                if "kumanda" in urlparse(x.text).path.lower():
                    linkler.add(x.text)

        print(
            "TARANAN:", len(taranan),
            "KUMANDA LINKI:", len(linkler),
            flush=True
        )

    eski = json.loads(HEDEF.read_text(encoding="utf-8"))

    if len(linkler) < len(eski) * 0.8:
        raise RuntimeError("Eksik tarama - eski liste korundu")

    sonuc = sorted(linkler)
    gecici = HEDEF.with_suffix(".tmp")

    gecici.write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    gecici.replace(HEDEF)

    print("ESKI LINK SAYISI:", len(eski))
    print("GUNCEL LINK SAYISI:", len(sonuc))
    print("YENI LINK:", len(linkler - set(eski)))
    print("KAYNAK GUNCELLEME TAMAMLANDI")


if __name__ == "__main__":
    main()
