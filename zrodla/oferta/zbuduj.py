"""Buduje ofertę dla partnerów: polską (oferta.html) i angielską (oferta_en.html).

Każda strona musi się mieścić: skrypt wypisuje `overflow` w pikselach dla każdej strony, ma być 0.
Po zmianie polskiej treści popraw też oferta_en.html.
"""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

TU = Path(__file__).resolve().parent
PLIKI = TU.parents[1] / "pliki"
WERSJE = [("oferta.html", "fundusz-index-oferta-wspolpracy.pdf"),
          ("oferta_en.html", "index-fund-partnership-offer.pdf")]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for zrodlo, wynik in WERSJE:
            pg = await b.new_page()
            await pg.goto("file://" + str(TU / zrodlo))
            await pg.wait_for_timeout(500)
            over = await pg.evaluate("[...document.querySelectorAll('.page')].map(e=>e.scrollHeight-e.clientHeight)")
            print(zrodlo, "overflow px per page:", over)
            await pg.pdf(path=str(PLIKI / wynik), format="A4", print_background=True, prefer_css_page_size=True)
            await pg.close()
        await b.close()

asyncio.run(main())
