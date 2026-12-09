"""Buduje obrazki podglądu linków (og:image, 1200×630) do assets/img/og/.

Uruchom: python3 zrodla/og/zbuduj.py (wymaga Playwright). Uruchom ponownie po dodaniu analizy.
"""
import asyncio
import json
from pathlib import Path
from urllib.parse import urlencode

from playwright.async_api import async_playwright

TU = Path(__file__).resolve().parent
REPO = TU.parents[1]
MIESIACE = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień",
            "wrzesień", "październik", "listopad", "grudzień"]


def obrazki():
    yield "fundusz-index", {
        "gora": "KNRK INDEX · UEK w Krakowie",
        "etykieta": "Studencki fundusz",
        "tytul": "Analizujemy spółki, wyceniamy je i prowadzimy portfel wirtualny.",
        "dol": "Portfel na tle S&amp;P 500, analizy z nazwiskami autorów,<br>dziennik każdej decyzji.",
    }
    for a in json.loads((REPO / "data" / "analizy.json").read_text(encoding="utf-8")):
        rok, mies = a["data"].split("-")[:2]
        yield "analiza-" + a["ticker"].lower(), {
            "gora": "KNRK INDEX · UEK w Krakowie",
            "etykieta": "Analiza · %s %s" % (MIESIACE[int(mies) - 1], rok),
            "tytul": a["nazwa"],
            "ticker": a["ticker"] + " · " + a["sektor"],
            "dol": "Autorzy: <b>%s</b>" % a["autorzy"],
        }
    for a in json.loads((REPO / "data" / "artykuly.json").read_text(encoding="utf-8")):
        link = a.get("link") or ""
        if not link.startswith("artykuly/"):
            continue  # artykuły z linkiem na zewnątrz nie mają u nas strony
        rok, mies, dzien = a["data"].split("-")
        yield "artykul-" + Path(link).stem, {
            "gora": "KNRK INDEX · UEK w Krakowie",
            "etykieta": "%s · %s.%s.%s" % (a["dzial"], dzien, mies, rok),
            "tytul": a["tytul"],
            "dol": "Autor: <b>%s</b>" % a["autor"],
        }
        if a.get("link_en"):  # artykuł ma tłumaczenie: osobny obrazek z angielskim tytułem
            en = json.loads((REPO / "i18n" / "en.json").read_text(encoding="utf-8"))["teksty"]
            mies_en = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
            yield "artykul-" + Path(link).stem + "-en", {
                "gora": "KNRK INDEX · Krakow University of Economics",
                "etykieta": "%s · %d %s %s" % (en.get(a["dzial"], a["dzial"]), int(dzien), mies_en[int(mies) - 1], rok),
                "tytul": en.get(a["tytul"], a["tytul"]),
                "dol": "Author: <b>%s</b>" % a["autor"],
            }


async def main():
    wyj = REPO / "assets" / "img" / "og"
    wyj.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1200, "height": 630})
        for nazwa, pola in obrazki():
            await pg.goto("file://" + str(TU / "szablon.html") + "?" + urlencode(pola))
            await pg.wait_for_timeout(200)
            await pg.screenshot(path=str(wyj / (nazwa + ".png")))
            print(nazwa)
        await b.close()


asyncio.run(main())
