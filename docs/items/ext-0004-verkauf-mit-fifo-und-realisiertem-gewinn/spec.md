---
schema: synapse/v1
type: spec
id: 'ext-0004'
title: 'Verkauf mit FIFO und realisiertem Gewinn'
description: 'Verkäufe liegen als SELL in trade; eine reine Funktion der Domäne ordnet sie nach FIFO den Käufen zu, prüft den Bestand und liefert offene Stück und realisierten Gewinn; das Schema bekommt englische Werte und user_version 2 ohne Migration.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-10T21:40:00+01:00'
sources:
- id: intent
  resource: docs/items/ext-0004-verkauf-mit-fifo-und-realisiertem-gewinn/intent.md
  title: Intent ext-0004
- id: wireframe
  resource: docs/items/ext-0004-verkauf-mit-fifo-und-realisiertem-gewinn/wireframe.html
  title: Wireframe ext-0004
- id: spec-ext-0003
  resource: docs/items/ext-0003-order-und-wertpapier-korrigieren-und-loeschen/spec.md
  title: Spec ext-0003
adrs: ['0002', '0003', '0004', '0005', '0006']
triggers: [interface, schema]
---

<!-- A spec describes its item as it was approved and is not kept current;
behaviour changed later lives in later items and in the ADRs
(docs/adr/README.md). -->

## Overview

Die Positionsseite bekommt „Verkauf erfassen“ (Wireframe, Ansicht 2). Ein
Verkauf liegt als Zeile mit `kind = 'SELL'` in `trade` (AC-1, AC-9). Die
reine Funktion `allocate_fifo` der Domäne spielt alle Orders eines
Wertpapiers in der Reihenfolge Datum, dann Erfassung, ab, ordnet jeden
Verkauf den ältesten offenen Stück zu und meldet den ersten ungedeckten
Verkauf (AC-4, AC-5). Ihr Ergebnis speist die Bewertung: offene Stück je
Kauforder, realisierter Gewinn je Verkauf und Position (AC-1, AC-2), der
aktuelle Kurs aus der jüngsten Order beliebiger Art (AC-6), geschlossene
Positionen und die Spalte „Realisiert“ im Depot (AC-7, AC-8). Das
Formular prüft wie das Kaufformular (AC-3). Das Schema bekommt englische
Werte und `user_version` 2; eine ältere Datei lehnt die Anwendung ab
(ADR-0006, AC-10).

**Voraussetzung:** ext-0002 und ext-0003 liegen vollständig auf `main`;
das Item nutzt die englischen Pfade und `correct_purchase`/
`delete_purchase` aus ext-0003.

## Design

- **Eine Klasse für Kauf und Verkauf.** `Purchase` aus ext-0002 wird zu
  `Trade` mit dem Feld `kind: TradeKind` (`BUY`, `SELL`), wie die Tabelle
  `trade`; `PurchaseRepository` wird `TradeRepository` mit allen Zeilen
  eines Wertpapiers, `UnitOfWork.purchases` wird `trades`. Wo nur Käufe
  gemeint sind, filtert der Code nach `kind` (architect, 2026-12-10).
  Die Methoden aus ext-0003 (`get`, `update`, `delete`) ziehen mit um;
  `correct_purchase` und `delete_purchase` lehnen einen `SELL` ab, weil
  Verkäufe nicht korrigiert werden (Out of scope).
- **Reihenfolge der Orders:** nach Datum, am selben Datum nach `id`, also
  nach der Erfassung, Käufe und Verkäufe gemischt (architect,
  2026-12-10). Eine Korrektur des Datums aus ext-0003 behält die `id`.
- **FIFO als reine Funktion.** `allocate_fifo(trades)` in
  `domain/fifo.py` hält eine Schlange offener Stück je Kauf. Jeder Verkauf
  nimmt von vorn; ist die Schlange vor ihm zu kurz, ist das Ergebnis
  `Uncovered(sale, available)`. Sonst liefert sie je Kauf die verkauften
  und offenen Stück mit dem offenen Einstand und je Verkauf die
  Zuordnungen, Erlös, Einstand und Gewinn.
- **Anteilige Kaufkosten.** Ein Teil von k Stück aus einem Kauf trägt
  `costs × k / quantity`; der letzte Teil, der einen Kauf leert, trägt den
  Rest `costs − bereits zugeordnet`, damit die Teile exakt die Kosten
  ergeben. Die Division folgt dem Decimal-Kontext (28 Stellen); gerundet
  wird nur in der Anzeige (ADR-0005).
- **Bestand prüfen, bevor geschrieben wird.** `record_sale` spielt die
  vorhandenen Orders mit dem neuen Verkauf ab. `correct_purchase` und
  `delete_purchase` aus ext-0003 spielen die Orders mit der Änderung ab,
  beim Umhängen für das alte und das neue Wertpapier. Bei `Uncovered`
  wird nichts geschrieben.
- **Meldungen.** Ist der neue Verkauf selbst ungedeckt: „Am 01.03.2025
  sind nur 10 Stück im Bestand.“ (Feld `quantity`). Ist ein anderer
  Verkauf ungedeckt: „Danach wäre der Verkauf vom 01.10.2025 über
  12 Stück nicht mehr gedeckt.“ (Wireframe, Ansichten 2b und 3;
  Produktinhaber, 2026-12-10).
- **Bewertung.** `value_position` nimmt Käufe und Verkäufe, ruft
  `allocate_fifo` und rechnet Einstand, Marktwert und unrealisierten
  Gewinn nur mit offenen Stück. Eine geschlossene Position hat 0 Stück,
  keinen Marktwert und keinen Prozentwert; ihr realisierter Gewinn bleibt.
  `current_price` nimmt den jüngsten Preis aus Käufen und Verkäufen, wenn
  kein manueller Kurs da ist (AC-6). Eine Kauforder ohne offene Stück
  zeigt 0,00 und „–“ (Produktinhaber, 2026-12-10).
- **Depot.** `value_depot` rechnet die Summen von Einstand, Marktwert und
  Gewinn über offene Positionen und „Realisiert“ über alle, auch
  ausgeblendete geschlossene (Produktinhaber, 2026-12-10). Ein Wertpapier
  ohne jede Order lässt das Depot weiter aus (ext-0003). Der Schalter
  „Geschlossene Positionen einblenden“ ist ein Link auf `/?closed=1`, mit
  htmx tauscht er die Tabelle.
- **Schema ohne Migration (ADR-0006).** Die CHECK-Bedingungen lauten
  `kind IN ('BUY','SELL')`, `type IN ('ETF','STOCK')`,
  `source IN ('MANUAL')`; `user_version` ist 2. `open_database` legt in
  einer leeren Datei das Schema an und lehnt eine Datei mit
  `user_version` ungleich 0 und 2 mit `OutdatedDataFile` ab; `main`
  beendet sich dann mit Exit 2 und der Meldung „Datendatei … hat ein
  älteres Format; bitte neu anlegen.“
- **Englische Werte.** `SecurityType.AKTIE` wird `STOCK`,
  `PriceOrigin.MANUELL` wird `MANUAL`; die Anzeige bleibt „Aktie“ und
  „manuell“. Die Regel in ADR-0003 nennt jetzt auch gespeicherte Werte
  und Namen von Enums (architect, 2026-12-10).

## Interfaces

- **HTTP-Routen** (nur 127.0.0.1), neu:
  - `GET /positions/{id}/sales/new` (Formular), `POST /positions/{id}/sales`
  - `GET /?closed=1` (Depot mit geschlossenen Positionen)

  Formularfelder: `date`, `quantity`, `price`, `costs`, `venue`, `note`
  (architect, 2026-12-10).
- **Schema** (`user_version` 2):

  ```sql
  CREATE TABLE security (id INTEGER PRIMARY KEY, isin TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL, type TEXT NOT NULL CHECK (type IN ('ETF','STOCK')));
  CREATE TABLE trade (id INTEGER PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES security(id),
    kind TEXT NOT NULL CHECK (kind IN ('BUY','SELL')), date TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0), price TEXT NOT NULL,
    costs TEXT NOT NULL, venue TEXT, note TEXT);
  CREATE TABLE price (id INTEGER PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES security(id), date TEXT NOT NULL,
    price TEXT NOT NULL, source TEXT NOT NULL CHECK (source IN ('MANUAL')),
    UNIQUE (security_id, date, source));
  ```
- **Befehl:** Exit 2 auch bei einer Datendatei älteren Formats.

## Program design

```python
# domain/model.py
class SecurityType(StrEnum): ETF; STOCK
class PriceOrigin(StrEnum): MANUAL; ORDER
class TradeKind(StrEnum): BUY; SELL
@dataclass(frozen=True) class Trade: id: int | None; security_id: int; kind: TradeKind;
    date: date; quantity: int; price: Decimal; costs: Decimal; venue: str | None;
    note: str | None                                          # ersetzt Purchase
@dataclass(frozen=True) class SaleForm: date: str; quantity: str; price: str;
    costs: str; venue: str; note: str                         # Rohtext

# domain/fifo.py
@dataclass(frozen=True) class Match: purchase_id: int; quantity: int; cost: Decimal
@dataclass(frozen=True) class RealizedSale: sale: Trade; matches: list[Match];
    proceeds: Decimal; cost: Decimal; gain: Decimal; gain_pct: Decimal
@dataclass(frozen=True) class OpenLot: purchase: Trade; sold: int; open: int; open_cost: Decimal
@dataclass(frozen=True) class Allocation: lots: list[OpenLot]; sales: list[RealizedSale]
@dataclass(frozen=True) class Uncovered: sale: Trade; available: int
def allocate_fifo(trades: Sequence[Trade]) -> Allocation | Uncovered
    # Reihenfolge: date, dann id; eine Order ohne id (die neue) zählt zuletzt an ihrem Datum

# domain/validation.py
validate_purchase, validate_purchase_edit  # liefern Trade mit kind BUY
def validate_sale(form: SaleForm, security_id: int, today: date) -> Trade | list[FieldError]
def uncovered_error(u: Uncovered, new_sale: Trade | None) -> FieldError
    # neuer Verkauf ungedeckt: Bestand am Datum; sonst der betroffene Verkauf

# domain/valuation.py  (Änderungen)
OrderValue: + sold: int; cost/market/gain der offenen Stück; gain_pct: Decimal | None
PositionValue: + realized: Decimal; sales: list[RealizedSale]; closed: bool;
    avg_cost, market, gain_pct: Decimal | None bei 0 Stück
DepotValue: + realized: Decimal
def current_price(manual, trades) -> PricePoint | None
def value_position(s, trades, manual) -> PositionValue  # ruft allocate_fifo
def value_depot(positions) -> DepotValue

# domain/ports.py
class TradeRepository: add(t: Trade) -> Trade; get(id: int) -> Trade | None;
    update(t: Trade) -> None; delete(id: int) -> None; for_security(id: int) -> list[Trade]
    # ersetzt PurchaseRepository
class UnitOfWork: securities; trades; prices

# application/orderbook.py
record_sale(security_id: int, form: SaleForm) -> list[FieldError] | None  # None: unbekannt
correct_purchase(...)  # wie ext-0003, plus Bestandsprüfung
delete_purchase(purchase_id) -> DeleteResult | list[FieldError] | None
depot(include_closed: bool = False) -> DepotValue

# adapters/sqlite/database.py
SCHEMA_VERSION = 2
class OutdatedDataFile(Exception)
# adapters/sqlite/repositories.py: SqliteTradeRepository ersetzt SqlitePurchaseRepository
# adapters/web/: Routen oben; sale_new.html, _sale_form.html; Position und Depot erweitert
```

**Aufrufketten.**

- AC-1, AC-3, AC-4: `POST /positions/{id}/sales` →
  `Orderbook.record_sale` → `validate_sale` → (Fehler) oder
  `UnitOfWork`: `trades.for_security` → `allocate_fifo` mit dem neuen
  Verkauf → (`Uncovered`: `uncovered_error`) oder `trades.add` → `HX-Redirect` zu `/positions/{id}`.
- AC-2, AC-6, AC-7: `GET /positions/{id}` → `Orderbook.position` →
  `value_position` → `allocate_fifo`, `current_price`, `value_order`.
- AC-5: `POST /orders/{id}/edit` und `POST /orders/{id}/delete` →
  `correct_purchase`/`delete_purchase` → `allocate_fifo` mit der Änderung
  → bei `Uncovered` Formular bzw. Positionsseite mit Meldung, nichts
  geschrieben.
- AC-7, AC-8: `GET /` und `GET /?closed=1` → `Orderbook.depot` →
  `value_position` je Wertpapier → `value_depot`.
- AC-9, AC-10: `main` → `open_database` (Version 2 oder leer, sonst
  `OutdatedDataFile` → Exit 2).

**Tests nach ADR-0004.** Unit: `allocate_fifo` mit dem Beispiel des
Intents (Einstand 1.241,40, Rest 360,60), Teilungen mit Rest-Kosten, die
sich exakt summieren, Reihenfolge am selben Datum, `Uncovered` für
beide Fälle von AC-4; Bewertung (AC-2, AC-6, AC-7, AC-8); Validierung
(AC-3). Integration: Verkäufe speichern und nach Wiederöffnen lesen
(AC-9), `OutdatedDataFile` für eine Datei mit `user_version` 1. Web:
Verkaufsformular mit und ohne `HX-Request`, die Zahlen aus AC-1 und
AC-2, Ablehnungen aus AC-4 und AC-5, Depot mit und ohne `?closed=1`.

## Risks and triggers

- **schema:** neue Werte in drei Tabellen und `user_version` 2 ohne
  Migration; jede bestehende Datendatei, auch die eigene, muss neu
  angelegt werden (Produktinhaber, 2026-12-10). `main` sagt das, statt
  still zu scheitern.
- **interface:** neue Routen und der Parameter `closed`.
- **Umbenennen von `Purchase`:** berührt Domäne, Anwendung, Adapter und
  Tests aus ext-0002 und ext-0003; ein eigenes Increment ohne neues
  Verhalten zieht das vor dem Verkauf durch.
- **Rechnung über die Zeit:** FIFO hängt an der Reihenfolge; eine
  Korrektur des Datums eines Kaufs kann die Zuordnung früherer Verkäufe
  ändern. Das ist gewollt: der realisierte Gewinn folgt den korrigierten
  Daten, nichts ist gespeichert (ADR-0002).
- **Dezimalteilung:** anteilige Kosten können unendliche Brüche sein; die
  Regel „letzter Teil trägt den Rest“ hält die Summen exakt.
- **Leistung:** `allocate_fifo` läuft bei jeder Ansicht über alle Orders
  eines Wertpapiers; bei Hunderten Orders unkritisch.
- Keine neue Abhängigkeit.

## Decisions

- Kosten anteilig nach Stück, ohne Steuern (Produktinhaber, 2026-12-10).
- Am selben Datum gilt die Reihenfolge der Erfassung (architect,
  2026-12-10).
- Eine Klasse `Trade` für Kauf und Verkauf, ein `TradeRepository`
  (architect, 2026-12-10).
- `BUY`/`SELL` und alle gespeicherten Werte englisch (architect,
  2026-12-10).
- Keine Migration vor dem ersten Release; ältere Dateien werden
  abgelehnt; als Regel in ADR-0006 (architect, 2026-12-10).
- Ohne manuellen Kurs gilt der Kurs der jüngsten Order beliebiger Art
  (Produktinhaber, 2026-12-10).
