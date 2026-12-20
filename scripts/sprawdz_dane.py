#!/usr/bin/env python3
"""Sprawdza pliki z danymi i strony przed publikacją.

Błędy (zatrzymują aktualizację i publikację):
  - zła składnia JSON lub CSV,
  - brakujące lub błędne pola (data, typ transakcji, kwota, ticker),
  - ticker w transakcjach bez wpisu w spolki.json,
  - sprzedaż większej liczby akcji niż kupiono,
  - link na stronie do pliku, którego nie ma.

Ostrzeżenia (nie zatrzymują, chyba że użyjesz --publikacja):
  - pola do uzupełnienia w nawiasach kwadratowych, np. [rok],
  - tekst z danych bez tłumaczenia w i18n/en.json (na stronie angielskiej zostanie po polsku),
  - ogłoszenie włączone bez tytułu lub linku.

Użycie:
  python3 scripts/sprawdz_dane.py               # sprawdzenie codzienne
  python3 scripts/sprawdz_dane.py --publikacja  # przed startem strony: ostrzeżenia też są błędami
"""

import argparse
import csv
import datetime as dt
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DZIALY = {"Przegląd tygodnia", "Analiza rynkowa", "Edukacja", "Z życia funduszu"}
NAWIAS = re.compile(r"\[[^\]\n]{1,60}\]")


class Raport:
    def __init__(self):
        self.bledy, self.ostrzezenia = [], []

    def blad(self, gdzie, tekst):
        self.bledy.append(f"{gdzie}: {tekst}")

    def uwaga(self, gdzie, tekst):
        self.ostrzezenia.append(f"{gdzie}: {tekst}")


def wczytaj_json(r, nazwa):
    sciezka = DATA / nazwa
    if not sciezka.exists():
        r.blad(f"data/{nazwa}", "brak pliku")
        return None
    try:
        return json.loads(sciezka.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        r.blad(f"data/{nazwa}, wiersz {e.lineno}, znak {e.colno}",
               f"zła składnia JSON ({e.msg}). Sprawdź przecinki, cudzysłowy i nawiasy.")
        return None


def data_ok(tekst, format_="%Y-%m-%d"):
    try:
        return dt.datetime.strptime(tekst, format_).date()
    except (TypeError, ValueError):
        return None


def liczba(tekst):
    tekst = (tekst or "").strip().replace(" ", "").replace(" ", "").replace(",", ".")
    if not tekst:
        return None
    try:
        return float(tekst)
    except ValueError:
        return "zla"


def sprawdz_ustawienia(r):
    u = wczytaj_json(r, "ustawienia.json")
    if u is None:
        return
    g = "data/ustawienia.json"
    if not isinstance(u.get("kapital_startowy_pln"), (int, float)) or u["kapital_startowy_pln"] <= 0:
        r.blad(g, "kapital_startowy_pln musi być liczbą większą od zera")
    if not data_ok(u.get("data_startu")):
        r.blad(g, "data_startu musi mieć format RRRR-MM-DD")
    if not (u.get("benchmark") or {}).get("stooq"):
        r.blad(g, "brak symbolu benchmarku w polu benchmark.stooq")


def sprawdz_spolki(r):
    s = wczytaj_json(r, "spolki.json")
    if s is None:
        return {}
    g = "data/spolki.json"
    if not isinstance(s, list):
        r.blad(g, "plik musi być listą spółek w nawiasach [ ]")
        return {}
    wynik = {}
    for i, x in enumerate(s, start=1):
        gdzie = f"{g}, spółka nr {i}"
        if not isinstance(x, dict):
            r.blad(gdzie, "wpis musi być obiektem w nawiasach { }")
            continue
        for pole in ("ticker", "nazwa", "stooq", "sektor"):
            if not str(x.get(pole) or "").strip():
                r.blad(gdzie, f"brak pola '{pole}'")
        t = str(x.get("ticker") or "").upper()
        if t in wynik:
            r.blad(gdzie, f"ticker {t} występuje dwa razy")
        if x.get("stooq") and not re.fullmatch(r"[a-z0-9.\-^]+", x["stooq"]):
            r.blad(gdzie, f"symbol Stooq '{x['stooq']}' wygląda na błędny (np. googl.us, małymi literami)")
        if x.get("analiza") and not (ROOT / x["analiza"]).exists():
            r.blad(gdzie, f"link do analizy '{x['analiza']}' prowadzi do pliku, którego nie ma")
        if x.get("raport") and not (ROOT / x["raport"]).exists():
            r.blad(gdzie, f"raport '{x['raport']}' prowadzi do pliku, którego nie ma (pliki wrzucaj do pliki/analizy/)")
        if t:
            wynik[t] = x
    return wynik


def sprawdz_transakcje(r, spolki):
    sciezka = DATA / "transakcje.csv"
    g = "data/transakcje.csv"
    if not sciezka.exists():
        r.blad(g, "brak pliku")
        return
    try:
        wiersze = list(csv.DictReader(sciezka.read_text(encoding="utf-8").splitlines()))
    except csv.Error as e:
        r.blad(g, f"zła składnia CSV: {e}")
        return
    wymagane = {"data", "typ", "ticker", "kwota_pln", "liczba_akcji", "uzasadnienie"}
    naglowek = set(wiersze[0].keys()) if wiersze else set()
    if wiersze and not wymagane <= naglowek:
        r.blad(g, "pierwszy wiersz musi zawierać kolumny: " + ",".join(sorted(wymagane)))
        return
    dzis = dt.date.today()
    akcje = {}
    for nr, w in enumerate(wiersze, start=2):
        gdzie = f"{g}, wiersz {nr}"
        if None in w:
            r.blad(gdzie, "za dużo kolumn. Tekst z przecinkiem weź w cudzysłów: \"tak, jak tu\"")
            continue
        if not any((v or "").strip() for v in w.values()):
            continue
        d = data_ok((w["data"] or "").strip())
        if not d:
            r.blad(gdzie, f"data '{w['data']}' musi mieć format RRRR-MM-DD")
        elif d > dzis:
            r.blad(gdzie, f"data {d} jest w przyszłości")
        typ = (w["typ"] or "").strip().lower()
        if typ not in ("kupno", "sprzedaz", "sprzedaż"):
            r.blad(gdzie, f"typ '{w['typ']}' musi być 'kupno' albo 'sprzedaz'")
        t = (w["ticker"] or "").strip().upper()
        if t not in spolki:
            r.blad(gdzie, f"ticker '{t}' nie ma wpisu w data/spolki.json")
        kw, ak = liczba(w["kwota_pln"]), liczba(w["liczba_akcji"])
        if kw == "zla" or ak == "zla":
            r.blad(gdzie, "kwota_pln i liczba_akcji muszą być liczbami (np. 20000 albo 12,5)")
            continue
        if kw is None and ak is None:
            r.blad(gdzie, "podaj kwota_pln albo liczba_akcji")
        if (kw is not None and kw <= 0) or (ak is not None and ak <= 0):
            r.blad(gdzie, "kwota i liczba akcji muszą być większe od zera")
        if typ.startswith("sprzeda"):
            if t not in akcje:
                r.blad(gdzie, f"sprzedaż {t}, którego wcześniej nie kupiono")
            elif ak is not None and ak > akcje[t] + 1e-9:
                r.blad(gdzie, f"sprzedaż {ak:g} akcji {t}, a w portfelu jest {akcje[t]:g}")
        if typ == "kupno":
            # przy kupnie za kwotę liczbę akcji liczy dopiero skrypt, więc jej nie znamy
            akcje[t] = akcje.get(t, 0) + (ak if ak is not None else float("inf"))
        elif t in akcje and ak is not None:
            akcje[t] -= ak
        if not (w["uzasadnienie"] or "").strip():
            r.uwaga(gdzie, "brak uzasadnienia. Na stronie zobaczysz pustą tezę przy spółce.")


def sprawdz_analizy(r):
    a = wczytaj_json(r, "analizy.json")
    if a is None:
        return
    g = "data/analizy.json"
    if not isinstance(a, list):
        r.blad(g, "plik musi być listą w nawiasach [ ]")
        return
    for i, x in enumerate(a, start=1):
        gdzie = f"{g}, analiza nr {i}"
        for pole in ("ticker", "nazwa", "sektor", "data", "autorzy", "link"):
            if not str(x.get(pole) or "").strip():
                r.blad(gdzie, f"brak pola '{pole}' (autorzy są obowiązkowi)")
        if x.get("data") and not data_ok(x["data"], "%Y-%m"):
            r.blad(gdzie, f"data '{x['data']}' musi mieć format RRRR-MM")
        if x.get("link") and not (ROOT / x["link"]).exists():
            r.blad(gdzie, f"strona analizy '{x['link']}' nie istnieje")
        if x.get("raport") and not (ROOT / x["raport"]).exists():
            r.blad(gdzie, f"raport '{x['raport']}' nie istnieje (pliki wrzucaj do pliki/analizy/)")


def sprawdz_artykuly(r):
    a = wczytaj_json(r, "artykuly.json")
    if a is None:
        return
    g = "data/artykuly.json"
    if not isinstance(a, list):
        r.blad(g, "plik musi być listą w nawiasach [ ]")
        return
    for i, x in enumerate(a, start=1):
        gdzie = f"{g}, artykuł nr {i}"
        for pole in ("dzial", "data", "tytul", "autor"):
            if not str(x.get(pole) or "").strip():
                r.blad(gdzie, f"brak pola '{pole}'")
        if x.get("dzial") and x["dzial"] not in DZIALY:
            r.blad(gdzie, f"dział '{x['dzial']}' musi być jednym z: {', '.join(sorted(DZIALY))}")
        if x.get("data") and not data_ok(x["data"]):
            r.blad(gdzie, f"data '{x['data']}' musi mieć format RRRR-MM-DD")
        en = x.get("link_en")
        if en and not re.match(r"^https?:", en) and not (ROOT / en).is_file():
            r.blad(gdzie, f"pole 'link_en' wskazuje plik, którego nie ma: {en}")


def sprawdz_ogloszenie(r):
    o = wczytaj_json(r, "ogloszenie.json")
    if o is None:
        return
    g = "data/ogloszenie.json"
    if not isinstance(o.get("pokaz"), bool):
        r.blad(g, "pole 'pokaz' musi mieć wartość true albo false (bez cudzysłowu)")
    elif o["pokaz"]:
        if not str(o.get("tytul") or "").strip():
            r.blad(g, "ogłoszenie jest włączone, ale nie ma tytułu")
        if NAWIAS.search(json.dumps(o, ensure_ascii=False)):
            r.uwaga(g, "ogłoszenie jest włączone, a ma pola do uzupełnienia w nawiasach [ ]")
        if not o.get("link"):
            r.uwaga(g, "ogłoszenie nie ma linku do szczegółów")
        if o.get("do") is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(o["do"])):
            r.blad(g, "pole 'do' musi być datą RRRR-MM-DD (dzień, po którym ogłoszenie znika)")


def sprawdz_linkedin(r):
    d = wczytaj_json(r, "linkedin.json")
    if d is None:
        return
    g = "data/linkedin.json"
    osoby = d.get("osoby")
    if not isinstance(osoby, dict):
        r.blad(g, "pole 'osoby' musi być obiektem {\"Imię Nazwisko\": \"adres\"}")
        return
    strona = (ROOT / "o-funduszu.html").read_text(encoding="utf-8")
    for imie, url in osoby.items():
        if not re.match(r"^https://(www\.)?linkedin\.com/in/[^/?#\s]+/?$", str(url)):
            r.blad(g, f"{imie}: adres musi mieć postać https://www.linkedin.com/in/nazwa-profilu/")
        if f">{imie}</b>" not in strona:
            r.blad(g, f"{imie}: nie ma takiej osoby w o-funduszu.html (imię i nazwisko muszą być identyczne)")


class Linki(HTMLParser):
    def __init__(self):
        super().__init__()
        self.linki = []

    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            if k in ("href", "src") and v:
                self.linki.append((self.getpos()[0], v))


def sprawdz_strony(r):
    for plik in sorted(ROOT.glob("*.html")) + sorted((ROOT / "analizy").glob("*.html")) + sorted((ROOT / "artykuly").glob("*.html")) + sorted((ROOT / "en").glob("*.html")) + sorted((ROOT / "en" / "artykuly").glob("*.html")):
        tekst = plik.read_text(encoding="utf-8")
        wzgl = plik.relative_to(ROOT).as_posix()
        p = Linki()
        p.feed(tekst)
        for wiersz, link in p.linki:
            if re.match(r"^(https?:|mailto:|tel:|#|data:)", link) or link == "#":
                continue
            cel = link.split("#")[0].split("?")[0]
            if cel and not (plik.parent / cel).resolve().exists():
                r.blad(f"{wzgl}, wiersz {wiersz}", f"link '{link}' prowadzi do pliku, którego nie ma")
        for nr, linia in enumerate(tekst.splitlines(), start=1):
            for m in NAWIAS.finditer(re.sub(r"<[^>]+>", " ", linia)):
                r.uwaga(f"{wzgl}, wiersz {nr}", f"do uzupełnienia: {m.group(0)}")
    for nazwa in ("spolki.json", "analizy.json", "artykuly.json"):
        sciezka = DATA / nazwa
        if sciezka.exists():
            for nr, linia in enumerate(sciezka.read_text(encoding="utf-8").splitlines(), start=1):
                for m in NAWIAS.finditer(linia):
                    r.uwaga(f"data/{nazwa}, wiersz {nr}", f"do uzupełnienia: {m.group(0)}")


TYPY_WYDARZEN = {"Wyniki kwartalne", "Walne zgromadzenie", "Wydarzenie", "Koło INDEX", "Fundusz"}


def sprawdz_kalendarz(r):
    k = wczytaj_json(r, "kalendarz.json")
    if k is None:
        return
    g = "data/kalendarz.json"
    lista = k.get("wydarzenia") if isinstance(k, dict) else None
    if not isinstance(lista, list):
        r.blad(g, "brak listy 'wydarzenia'")
        return
    for i, e in enumerate(lista, 1):
        gdzie = f"{g}, wydarzenie {i}"
        if not isinstance(e, dict):
            r.blad(gdzie, "wpis musi być obiektem w nawiasach { }")
            continue
        start = data_ok(e.get("data"))
        if not start:
            r.blad(gdzie, f"zła data '{e.get('data')}', wpisz RRRR-MM-DD")
        if e.get("do"):
            koniec = data_ok(e["do"])
            if not koniec:
                r.blad(gdzie, f"zła data końca '{e['do']}', wpisz RRRR-MM-DD")
            elif start and koniec < start:
                r.blad(gdzie, "data końca jest wcześniejsza niż data początku")
        if not str(e.get("tytul") or "").strip():
            r.blad(gdzie, "brak tytułu")
        if e.get("typ") not in TYPY_WYDARZEN:
            r.blad(gdzie, f"nieznany typ '{e.get('typ')}', dozwolone: {', '.join(sorted(TYPY_WYDARZEN))}")
        if "szacunek" in e and not isinstance(e["szacunek"], bool):
            r.blad(gdzie, "pole 'szacunek' musi mieć wartość true albo false (bez cudzysłowu)")
        if e.get("link") and not str(e["link"]).startswith("https://"):
            r.blad(gdzie, "link musi zaczynać się od https://")
        if NAWIAS.search(json.dumps(e, ensure_ascii=False)):
            r.uwaga(gdzie, "pola do uzupełnienia w nawiasach [ ]")


def sprawdz_tlumaczenia(r):
    """Teksty z danych, które strona angielska pokazuje przez słownik i18n/en.json."""
    sciezka = ROOT / "i18n" / "en.json"
    if not sciezka.exists():
        return
    try:
        slownik = json.loads(sciezka.read_text(encoding="utf-8"))
        znane = set(slownik["teksty"]) | set(slownik.get("bez_zmian", []))
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        r.blad("i18n/en.json", f"zła składnia słownika ({e}). Potrzebne pola: 'teksty' i 'bez_zmian'.")
        return
    do_sprawdzenia = []

    def dodaj(gdzie, wpis, pola):
        for pole in pola:
            tekst = str((wpis or {}).get(pole) or "").strip()
            if tekst:
                do_sprawdzenia.append((gdzie, tekst))

    def lista(nazwa):
        try:
            return json.loads((DATA / nazwa).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None  # błąd składni zgłasza już osobne sprawdzenie

    for s in lista("spolki.json") or []:
        dodaj("data/spolki.json", s, ("sektor", "opis"))
    for a in lista("analizy.json") or []:
        dodaj("data/analizy.json", a, ("sektor", "data_tekst", "metoda", "pliki", "teza"))
    for a in lista("artykuly.json") or []:
        dodaj("data/artykuly.json", a, ("dzial", "tytul", "wstep"))
    kalendarz = lista("kalendarz.json")
    for e in (kalendarz or {}).get("wydarzenia", []) if isinstance(kalendarz, dict) else []:
        dodaj("data/kalendarz.json", e, ("typ", "tytul", "opis"))
    o = lista("ogloszenie.json")
    if isinstance(o, dict) and o.get("pokaz"):
        dodaj("data/ogloszenie.json", o, ("etykieta", "tytul", "tekst", "link_tekst"))
    csv_plik = DATA / "transakcje.csv"
    if csv_plik.exists():
        with csv_plik.open(encoding="utf-8", newline="") as f:
            for w in csv.DictReader(f):
                dodaj("data/transakcje.csv", w, ("uzasadnienie",))
    widziane = set()
    for gdzie, tekst in do_sprawdzenia:
        if tekst in znane or tekst in widziane:
            continue
        widziane.add(tekst)
        skrot = tekst if len(tekst) <= 70 else tekst[:67] + "..."
        r.uwaga(gdzie, f"brak tłumaczenia w i18n/en.json, na stronie angielskiej zostanie po polsku: '{skrot}'")


def sprawdz(publikacja=False):
    r = Raport()
    sprawdz_ustawienia(r)
    spolki = sprawdz_spolki(r)
    sprawdz_transakcje(r, spolki)
    sprawdz_analizy(r)
    sprawdz_artykuly(r)
    sprawdz_ogloszenie(r)
    sprawdz_linkedin(r)
    sprawdz_kalendarz(r)
    sprawdz_strony(r)
    sprawdz_tlumaczenia(r)
    if publikacja:
        r.bledy += r.ostrzezenia
        r.ostrzezenia = []
    return r


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--publikacja", action="store_true", help="traktuj ostrzeżenia jak błędy (przed startem strony)")
    a = p.parse_args(argv)
    r = sprawdz(a.publikacja)
    for o in r.ostrzezenia:
        print(f"UWAGA  {o}")
    for b in r.bledy:
        print(f"BŁĄD   {b}")
    if r.bledy:
        print(f"\nZnaleziono błędy: {len(r.bledy)}. Popraw je przed publikacją.")
        return 1
    print(f"\nPliki są w porządku. Ostrzeżenia: {len(r.ostrzezenia)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
