---
schema: synapse/v1
type: spec
id: 'ext-0011'
title: 'Kurse bei EODHD abrufen'
description: 'Ein Port PriceSource mit einem Adapter für EODHD über urllib; abgerufene Kurse liegen in der Tabelle price mit source FETCHED, ranken zwischen manuellem und Orderkurs und fließen in Bewertung, Kursverlauf und Auswertung.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-15T21:15:02+01:00'
sources:
- id: intent
  resource: docs/items/ext-0011-kurse-bei-eodhd-abrufen/intent.md
  title: Intent ext-0011
- id: probe-2026-12-15
  resource: Abrufe bei EODHD am 2026-12-15 (search, eod, ungültiger Schlüssel)
  title: Antworten der echten API
adrs: ['0002', '0004', '0005', '0006', '0008']
triggers: [interface, schema]
---

## Overview

Ein neuer Port `PriceSource` liefert zu einer ISIN die Einträge der
Suche von EODHD und die Tageskurse eines Tickers. `Orderbook.fetch_prices`
geht die offenen Positionen durch (AC-7), wählt je ISIN die Börse
(AC-4), speichert den letzten Schlusskurs und beim ersten Mal die
Tageskurse eines Jahres als abgerufene Kurse (AC-2, AC-3) und gibt je
Wertpapier ein Ergebnis zurück; ein Fehler des Dienstes bricht den Rest
ab (AC-6). `current_price` und `price_series` ranken am selben Tag
manuell vor abgerufen vor Order (AC-5). Der Adapter `EodhdPriceSource`
liest den Schlüssel aus einer Datei, deren Pfad `--eodhd-key` ändert
(AC-8, ADR-0008). Die Depotübersicht bekommt die Schaltfläche und die
Ergebnisliste (AC-1, AC-2) nach `wireframe.html`.

## Design

**Datenfluss.** Schaltfläche → `POST /prices/fetch` (htmx, Ziel
`#depot-body`) → `Orderbook.fetch_prices()` → je offener Position
`PriceSource.search(isin)` → Wahl der Börse → bei erstem Abruf
`PriceSource.history(code, exchange, since)` → `uow.prices.upsert_fetched`
→ Liste von `FetchResult` → Template rendert Ergebnis und Tabelle neu.

**Wahl der Börse (AC-4)** ist reine Domäne: `choose_listing(listings)`
nimmt den Eintrag mit `exchange == "XETRA"` und `currency == "EUR"`,
sonst den ersten mit `currency == "EUR"`, sonst keinen. „Nicht gefunden“
heißt: die Suche liefert keinen Eintrag mit genau dieser ISIN.

**Erster Abruf (AC-3)** heißt: zum Wertpapier gibt es noch keinen
gespeicherten Kurs mit `source = 'FETCHED'`. Dann holt `history` die
Schlusskurse vom Tag `today − 365` bis heute. Danach reicht der
`previousClose` der Suche, ein Abruf je Wertpapier.

**Speicher.** Die Tabelle `price` erlaubt in `source` zusätzlich
`'FETCHED'`; `UNIQUE (security_id, date, source)` erlaubt einen
manuellen und einen abgerufenen Kurs am selben Tag. Ein zweiter
abgerufener Kurs desselben Tages ersetzt den ersten. `SCHEMA_VERSION`
wird 4 (ADR-0006).

**Fehler (AC-6).** Der Adapter übersetzt HTTP 401 und 403 in
`PriceSourceError("EODHD lehnt den Schlüssel ab.")`, 402 und 429 in
„EODHD meldet, dass das Tageslimit erreicht ist.“, Timeout und
Netzfehler in „EODHD ist nicht erreichbar.“, eine Antwort, die kein
JSON der erwarteten Form ist, in „EODHD hat unerwartet geantwortet.“.
`fetch_prices` speichert jedes Wertpapier in einer eigenen Transaktion,
fängt `PriceSourceError`, hört auf und meldet die übrigen als „ohne
Kurs“. Keine Meldung enthält eine URL oder den Schlüssel (ADR-0008).

**Ablauf.** Synchron in der Anfrage, Timeout 10 s je Anfrage; htmx
zeigt währenddessen „Kurse werden abgerufen …“ und sperrt die
Schaltfläche (`hx-disabled-elt`, `hx-indicator`) (Produktinhaber,
2026-12-15).

**Optionen verglichen.** HTTP mit `urllib.request` statt httpx, ohne
neue Abhängigkeit (Produktinhaber, 2026-12-15). Abgerufene Kurse als
eigener Typ `FetchedPrice` neben `ManualPrice` statt eines
gemeinsamen Typs mit Herkunft: `ManualPrice` bleibt unverändert, und
die bestehenden Aufrufer und Tests ändern sich nicht; die neuen
Parameter haben einen leeren Standard.
(Produktinhaber, 2026-12-15: Q1)

## Interfaces

- **EODHD, ausgehend:** `GET https://eodhd.com/api/search/{isin}?api_token=…&fmt=json`
  → Liste von Objekten mit `Code`, `Exchange`, `Currency`, `ISIN`,
  `previousClose`, `previousCloseDate`; `GET
  https://eodhd.com/api/eod/{Code}.{Exchange}?api_token=…&fmt=json&from=JJJJ-MM-TT`
  → Liste von Objekten mit `date` und `close`. Zahlen kommen als JSON-
  Zahl und werden über `str` zu `Decimal` (ADR-0005).
- **Route:** `POST /prices/fetch`, ohne Felder; Antwort mit
  `HX-Request` das neue Fragment `_depot_body.html` (Ergebnisliste und
  `_depot_table.html`, im Element `#depot-body`), sonst Weiterleitung auf
  `/`.
- **Kommandozeile:** `--eodhd-key <pfad>`, Standard
  `~/.config/orderbuch/eodhd.key` (unter `XDG_CONFIG_HOME`, wenn
  gesetzt). Die Datei enthält nur den Schlüssel; Leerraum am Rand wird
  entfernt.
- **Datendatei:** `price.source` erlaubt `MANUAL` und `FETCHED`;
  `PRAGMA user_version` 4.

## Program design

```python
# domain/model.py
class PriceOrigin(StrEnum): MANUAL, FETCHED (neu), ORDER
@dataclass(frozen=True) class FetchedPrice: security_id: int; date: date; price: Decimal
@dataclass(frozen=True) class Listing: code: str; exchange: str; currency: str; isin: str;
                                       close: Decimal; close_date: date
@dataclass(frozen=True) class FetchResult: security: Security; price: PricePoint | None;
                                           problem: str | None
@dataclass(frozen=True) class FetchReport: results: list[FetchResult]; aborted: str | None;
                                           missing: list[Security]

# domain/ports.py
class PriceSourceError(Exception): ...        # Meldung ohne Schlüssel, auf Deutsch
class PriceSource(Protocol):
    def search(self, isin: str) -> list[Listing]: ...
    def history(self, code: str, exchange: str, since: date) -> list[tuple[date, Decimal]]: ...
class PriceRepository(Protocol):              # neu dazu:
    def upsert_fetched(self, prices: Sequence[FetchedPrice]) -> None: ...
    def fetched_for_security(self, id: int) -> list[FetchedPrice]: ...

# domain/valuation.py
def choose_listing(isin: str, listings: Sequence[Listing]) -> Listing | None
def current_price(manual, trades, as_of, fetched: Sequence[FetchedPrice] = ()) -> PricePoint | None
    # Schlüssel (date, Rang) mit Rang MANUAL 2, FETCHED 1, ORDER 0
def price_series(trades, manual, fetched: Sequence[FetchedPrice] = ()) -> list[...]
    # Reihenfolge des Überschreibens: Order, dann abgerufen, dann manuell
def value_position(..., fetched: Sequence[FetchedPrice] = ())  # reicht an current_price
# domain/history.py: SecurityData bekommt fetched: list[FetchedPrice] = []

# application/orderbook.py
class Orderbook:
    def __init__(self, uow_factory, clock, price_source: PriceSource | None = None)
    def can_fetch(self) -> bool                     # price_source is not None
    def fetch_prices(self) -> FetchReport
```

Aufrufkette je Kriterium:

- **AC-1:** `main` baut `EodhdPriceSource` nur, wenn die Schlüsseldatei
  lesbar ist, sonst `None`; `create_app(orderbook, key_path)` → `depot`
  rendert die Schaltfläche, gesperrt mit Pfad, wenn `not can_fetch()`.
- **AC-2, AC-3, AC-4, AC-7:** `fetch_prices` → je Wertpapier mit
  offenen Stück: `search` → `choose_listing` → ohne Treffer
  `FetchResult(problem=…)`; mit Treffer `FetchedPrice(close_date,
  close)`, und wenn `fetched_for_security` leer ist, zuerst `history`
  → `upsert_fetched`.
- **AC-5:** `Orderbook.position`, `depot` und `analysis` lesen
  `fetched_for_security` und reichen es an `value_position`,
  `price_series` und `SecurityData`; `_position_body.html` zeigt die
  Marke „abgerufen“.
- **AC-6:** `PriceSourceError` in `fetch_prices` → `FetchReport(aborted=
  str(e), missing=[…])`.
- **AC-8:** `main._parse_args` → `--eodhd-key`; `default_key_path(env)`
  wie `default_data_path`; `EodhdPriceSource(key, base_url)` hält den
  Schlüssel privat, ihr `repr` zeigt ihn nicht.

Der Adapter `adapters/prices/eodhd.py` nimmt `base_url` als Parameter,
damit der Test ihn gegen einen `http.server` auf 127.0.0.1 laufen lässt
(ADR-0008).

## Risks and triggers

- **Schema (Trigger `schema`):** neue Version 4; ältere Datendateien
  lehnt das Orderbuch nach ADR-0006 ab. Bevor echte Daten mit G und I
  importiert werden, ist das harmlos.
- **Schnittstellen (Trigger `interface`):** ausgehend EODHD, die Route
  und die Option.
- **Der Schlüssel könnte auslaufen:** in Ausnahmen, Logs von uvicorn
  oder einem `repr`. Der Adapter baut die URL erst im Aufruf, gibt sie
  nie aus, und `PriceSourceError` trägt nur die deutsche Meldung; ein
  Test prüft, dass weder Seite noch Meldung den Schlüssel enthalten.
- **Die echte API weicht vom Fake ab:** Formen am 2026-12-15 geprüft;
  den Rest zeigt der Abruf von Hand.
- **Tageslimit:** ein erster Abruf mit vielen neuen Papieren braucht 2
  Abrufe je Papier; bei mehr als 10 neuen Papieren reicht ein Tag nicht.
  AC-6 meldet dann, welche fehlen.
- **Keine neue Abhängigkeit**, kein Eintrag in `[sandbox] hosts`, weil
  weder Build noch Lauf EODHD erreichen (ADR-0008).

## Decisions

- Port `PriceSource` mit Adapter `EodhdPriceSource` über `urllib`
  (ADR-0008; Produktinhaber, 2026-12-15).
- Abgerufene Kurse in `price` mit `source = 'FETCHED'`; Rang am selben
  Tag manuell > abgerufen > Order (Intent AC-5).
- Abruf synchron in der Anfrage mit htmx-Hinweis (Produktinhaber,
  2026-12-15).
- Erster Abruf = noch kein abgerufener Kurs zum Wertpapier; dann ein
  Jahr Historie (Intent AC-3).
- `FetchedPrice` als eigener Typ neben `ManualPrice` (Q1 oben).
