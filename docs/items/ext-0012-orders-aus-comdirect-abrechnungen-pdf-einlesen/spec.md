---
schema: synapse/v1
type: spec
id: 'ext-0012'
title: 'Orders aus comdirect-Abrechnungen (PDF) einlesen'
description: 'Ein Port SettlementReader mit einem Adapter für comdirect über pypdf; die Seite /import zeigt eine Vorschau mit Dubletten, Deckung und abgewiesenen Dateien und trägt die Orders in versteckten Feldern zu „Übernehmen“, das sie erneut prüft und zusammen speichert.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-16T21:41:36+01:00'
sources:
- id: intent
  resource: docs/items/ext-0012-orders-aus-comdirect-abrechnungen-pdf-einlesen/intent.md
  title: Intent ext-0012
- id: probe-2026-12-16
  resource: Textauszug der zwei Abrechnungen des Produktinhabers mit pypdf und pdfplumber, lokal am 2026-12-16, nichts kopiert
  title: Beide Bibliotheken liefern alle nötigen Zeilen
adrs: ['0001', '0002', '0004', '0005']
triggers: [dependency, interface, personal-data, security-path]
---

## Overview

Ein neuer Port `SettlementReader` liest eine Datei und liefert eine
`Settlement` (Art, ISIN, Bezeichnung, Geschäftstag, Stück, Kurs, Kosten,
Börse, Ordernummer) oder einen Grund, warum er sie nicht liest (AC-7).
Der Adapter `adapters/pdf/comdirect.py` holt mit pypdf den Text der
ersten Seite und sucht darin die Felder. `Orderbook.preview_import`
ordnet jede gelesene Abrechnung ein: „wird übernommen“, „schon
vorhanden“, „doppelt in der Auswahl“ (AC-6) oder „nicht gedeckt“ (AC-5);
unbekannte ISINs markiert sie als „neues Wertpapier“ (AC-4). Die Seite
`/import` (AC-1) zeigt die Vorschau (AC-2) und trägt die Zeilen mit
„wird übernommen“ in versteckten Feldern zu „Übernehmen“;
`Orderbook.import_orders` prüft sie erneut und speichert sie in einer
Transaktion (AC-3, AC-5). Die PDF bleibt nur im Speicher der Anfrage;
gelesen werden nur die Felder der Order (AC-8).

## Design

**Zwei Schritte ohne Zustand im Server.** Optionen waren versteckte
Felder, die Dateien erneut senden oder ein Zwischenspeicher im Server.
Versteckte Felder speichern genau, was die Vorschau zeigte, brauchen
keinen Zustand und enthalten keine persönlichen Angaben; die Felder sind
Eingaben der Person und werden wie ein Formular geprüft
(architect, 2026-12-16).

**Lesen in zwei Teilen.** `extract_text(data) -> str` holt mit pypdf
den Text der ersten Seite im Layout-Modus; `parse_settlement(text)` ist
eine reine Funktion, die die Abrechnung aus dem Text liest. Die meisten
Tests prüfen `parse_settlement` mit Text; wenige laufen mit PDFs, die
ein kleiner PDF-Schreiber unter `tests/` erzeugt (ADR-0004, geändert).
pypdf liefert die Zeilen im Layout-Modus von unten nach oben; der
Parser sucht daher nach Mustern, nicht nach Reihenfolge.

Die Muster, am Aufbau beider Beispielabrechnungen geprüft:

| Feld | Zeile | Muster |
| --- | --- | --- |
| Art | `Wertpapierkauf` / `Wertpapierverkauf` | ganze Zeile |
| Ordernummer | `Ordernummer : 000504188129-001 …` | `Ordernummer\s*:\s*(\S+)` |
| Geschäftstag, Börse | `Geschäftstag : 13.02.2026  Ausführungsplatz : TRADEGATE` | `TT.MM.JJJJ`, Wort nach `Ausführungsplatz :` |
| Bezeichnung | Zeile nach `Wertpapier-Bezeichnung`, vor der WKN | Text vor der WKN |
| ISIN | Zeile mit der ISIN am Ende | `[A-Z]{2}[A-Z0-9]{9}[0-9]` |
| Stück, Kurs | `St. 100   EUR 14,20` | `St\.\s+([\d.,]+)\s+([A-Z]{3})\s+([\d.,]+)` |
| Kosten | `Summe Entgelte : EUR 15,30` oder `6,40-` | Betrag ohne `-`; fehlt die Zeile, 0,00 € |

Ohne die Zeile `Wertpapierkauf` oder `Wertpapierverkauf` ist die Datei
„keine Wertpapierabrechnung“; eine Währung außer `EUR` gibt „Kurs nicht
in EUR“; eine Stückzahl mit Komma „Bruchstücke werden nicht
unterstützt“; jede Ausnahme von pypdf und ein Text ohne Seiten „keine
lesbare PDF“. Fehlt ein anderes Feld, ist es ebenfalls „keine
Wertpapierabrechnung“. Beträge laufen über `Decimal` (ADR-0005).

**Einordnen.** Für jede Settlement prüft `preview_import` in dieser
Reihenfolge: Dublette gegen gespeicherte Orders (ISIN, Art, Tag, Stück,
Kurs) → „schon vorhanden“; Dublette gegen eine frühere Zeile der
Auswahl → „doppelt in der Auswahl“; danach je Wertpapier die Deckung:
Käufe der Auswahl werden zu den gespeicherten Orders gelegt, dann die
Verkäufe nach Geschäftstag einzeln dazu; wird `allocate_fifo` dabei
`Uncovered`, bekommt dieser Verkauf „nicht gedeckt“ und bleibt draußen.
Der Text ist „nicht gedeckt: 20 St. vorhanden, 30 St. verkauft“; lässt
der Verkauf einen gespeicherten späteren ungedeckt, „nicht gedeckt:
danach wäre der Verkauf vom TT.MM.JJJJ über N St. nicht mehr gedeckt“.

(architect, 2026-12-16: Q1)

**Seite.** Das Layout zeigt `wireframe.html`. Die Dateiauswahl
(`multiple`, `accept=".pdf,application/pdf"`) sendet mit
`hx-post="/import/preview"` und `hx-encoding="multipart/form-data"`; die
Antwort ersetzt `#import-result`. „Übernehmen“ ist ein eigenes Formular
in der Vorschau mit `hx-post="/import"`. Ohne htmx gibt jede Route die
ganze Seite zurück. Die Depotübersicht bekommt den Link „Import“ neben
„Kauf erfassen“.

**Grenzen.** Höchstens 50 Dateien je Vorschau und 5 MB je Datei;
darüber nennt die Vorschau die Datei mit „Datei zu groß“ oder meldet
„Höchstens 50 Dateien auf einmal.“

(architect, 2026-12-16: Q2)

**Persönliche Daten (AC-8).** Die Bytes einer Datei leben nur in der
Anfrage. Der Parser gibt nur die Felder der Tabelle oben weiter; Name,
Anschrift, IBAN, Depotnummer und Steuerteil verlassen den Adapter nie.
Ausnahmen von pypdf werden zu „keine lesbare PDF“, ohne ihren Text in
eine Meldung oder ein Log zu geben; die Anwendung loggt keine
Dateiinhalte. Der Dateiname erscheint nur in der Vorschau der Person.

## Interfaces

- `GET /import`: die Seite „Import“ mit leerer Auswahl.
- `POST /import/preview` (multipart, Feld `files`, mehrfach): die
  Vorschau; mit `HX-Request` nur `_import_preview.html`.
- `POST /import` (Formular, je Zeile die Felder `kind`, `isin`, `name`,
  `date`, `quantity`, `price`, `costs`, `venue`, `order_number` als
  gleich lange Listen): speichert und zeigt das Ergebnis.
- Neue Laufzeit-Abhängigkeit `pypdf` (BSD-3-Clause, reines Python, ohne
  weitere Abhängigkeiten) in `pyproject.toml` und `uv.lock`.
- `pyproject.toml`: der Vertrag „Domain and application use no
  technology“ verbietet zusätzlich `pypdf`; `pdfplumber` bleibt in der
  Liste.

## Program design

```python
# domain/model.py
@dataclass(frozen=True)
class Settlement:
    kind: TradeKind; isin: str; name: str; date: date
    quantity: int; price: Decimal; costs: Decimal; venue: str; order_number: str

class ImportStatus(StrEnum):
    TAKEN = "wird übernommen"; STORED = "schon vorhanden"
    TWICE = "doppelt in der Auswahl"; UNCOVERED = "nicht gedeckt"

@dataclass(frozen=True)
class ImportRow:
    settlement: Settlement; status: ImportStatus
    new_security: bool; detail: str | None   # Text von „nicht gedeckt“

@dataclass(frozen=True)
class Unread:
    filename: str; reason: str

@dataclass(frozen=True)
class ImportPreview:
    rows: list[ImportRow]; unread: list[Unread]

@dataclass(frozen=True)
class ImportResult:
    taken: int; rejected: int

# domain/ports.py
class SettlementReader(Protocol):
    def read(self, data: bytes) -> Settlement | str: ...   # str: Grund aus AC-7

# domain/imports.py (neu, rein)
def classify(settlements: Sequence[Settlement], known: Mapping[str, Security],
             trades: Mapping[int, list[Trade]]) -> list[ImportRow]: ...
def settlement_from_fields(fields: Mapping[str, str], today: date) -> Settlement | list[FieldError]: ...

# application/orderbook.py
Orderbook(uow_factory, clock, price_source=None, settlement_reader=None)
def can_import(self) -> bool
def preview_import(self, files: Sequence[tuple[str, bytes]]) -> ImportPreview
def import_orders(self, rows: Sequence[Mapping[str, str]]) -> ImportResult | list[FieldError]

# adapters/pdf/comdirect.py
class ComdirectReader:  # implementiert SettlementReader
    def read(self, data: bytes) -> Settlement | str
def extract_text(data: bytes) -> str          # pypdf, erste Seite, Layout
def parse_settlement(text: str) -> Settlement | str
```

Aufrufkette je AC:

- **AC-1:** `GET /import` → `import.html`; `depot.html` verlinkt
  `/import`.
- **AC-2, AC-4, AC-6, AC-7:** `POST /import/preview` →
  `preview_import(files)` → je Datei `reader.read(data)`
  (`Unread(filename, grund)` bei `str`) → in einer lesenden Transaktion
  `securities.by_isin` und `trades.for_security` → `classify` →
  `_import_preview.html`. Nichts wird geschrieben.
- **AC-3, AC-5:** `POST /import` → `import_orders(rows)` → je Zeile
  `settlement_from_fields` (prüft wie die Formulare: Datum nicht in der
  Zukunft, Stück > 0, Kurs > 0, Kosten ≥ 0, ISIN) → in einer Transaktion
  `classify` erneut gegen den aktuellen Stand → für jede Zeile mit
  `TAKEN` nach Geschäftstag: Wertpapier anlegen, falls unbekannt
  (`SecurityType.ETF`), dann `trades.add(Trade(..., venue,
  note=f"Ordernummer {order_number}"))` → `ImportResult`. Zeilen, die
  inzwischen nicht mehr `TAKEN` sind, zählen als abgewiesen. Fehlerhafte
  Felder geben `list[FieldError]` und 422, nichts wird gespeichert.
- **AC-8:** Die Bytes gehen nur an `reader.read`; `Settlement` hat keine
  Felder für persönliche Angaben.

`main.py` baut `ComdirectReader()` immer; `settlement_reader=None` gibt
es nur in Tests, die den Import nicht brauchen. Ohne Leser antworten die
Routen 409 wie `POST /prices/fetch`.

## Risks and triggers

- **Layout der comdirect ändert sich:** Der Parser sucht Muster statt
  Positionen; jede nicht gefundene Angabe gibt „keine
  Wertpapierabrechnung“ statt falscher Zahlen. Nur zwei echte Abrechnungen
  (2020 und 2026) sind gesichtet; ältere Layouts können abweichen. Die
  Handprobe nach dem Merge liest alle vorhandenen Abrechnungen.
- **Versteckte Felder sind Eingaben:** Wer sie ändert, ändert nur die
  eigenen Daten; `import_orders` prüft sie wie ein Formular und ordnet
  erneut ein.
- **Personal data:** siehe Design; die Tests nutzen nur erfundene
  Abrechnungen, die der PDF-Schreiber erzeugt (ADR-0004, geändert).
- **Dependency:** `pypdf` statt des in ADR-0001 genannten pdfplumber,
  weil pypdf ohne weitere und ohne native Abhängigkeiten auskommt;
  pdfplumber brächte pdfminer.six, cryptography, Pillow und pypdfium2
  (architect, 2026-12-16).
- **Security path:** `pyproject.toml` und `uv.lock` sind
  Paketmanager-Konfiguration; das Increment, das sie ändert, nennt das.
- **Interface:** drei neue Routen, siehe oben.
- **Große Uploads:** Grenzen aus Q2; python-multipart ist schon da.

## Decisions

- Vorschau und Übernahme über versteckte Felder, ohne Zustand im Server
  (architect, 2026-12-16).
- pypdf statt pdfplumber; ADR-0001 bekommt dazu einen Eintrag unter
  History (architect, 2026-12-16).
- Tests erzeugen erfundene PDFs mit einem kleinen PDF-Schreiber unter
  `tests/`, ohne neue Dev-Abhängigkeit; ADR-0004 schließt echte Belege
  auch anonymisiert aus (architect, 2026-12-16).
- Der Parser trennt Textauszug (pypdf) und Muster (reine Funktion), damit
  die Muster ohne PDF testbar sind (architect, 2026-12-16).
