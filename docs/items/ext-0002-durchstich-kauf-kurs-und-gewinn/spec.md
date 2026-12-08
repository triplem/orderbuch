---
schema: synapse/v1
type: spec
id: 'ext-0002'
title: 'Durchstich: Kauf, Kurs und Gewinn'
description: 'Käufe und manuelle Kurse liegen in SQLite; die Domäne bewertet Order, Position und Depot mit Decimal; eine FastAPI-Oberfläche mit Jinja und HTMX zeigt sie auf 127.0.0.1.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-08T19:45:14+01:00'
sources:
- id: intent
  resource: docs/items/ext-0002-durchstich-kauf-kurs-und-gewinn/intent.md
  title: Intent ext-0002
- id: wireframe
  resource: docs/items/ext-0002-durchstich-kauf-kurs-und-gewinn/wireframe.html
  title: Wireframe ext-0002
adrs: ['0001', '0002', '0004', '0005']
triggers: [dependency, interface, schema]
---

<!-- A spec describes its item as it was approved and is not kept current;
behaviour changed later lives in later items and in the ADRs
(docs/adr/README.md). -->

## Overview

Der Befehl `orderbuch` öffnet die SQLite-Datei und startet auf 127.0.0.1
eine Oberfläche nach dem Wireframe. Das Kaufformular legt Wertpapier und
Order an (AC-1) und weist ungültige Eingaben feldgenau ab (AC-2, AC-3).
Die Positionsseite nimmt manuelle Kurse an (AC-4). Der aktuelle Kurs wird
aus Kursen und Orders abgeleitet (AC-4, AC-5). Die Domäne bewertet Order
(AC-6), Position (AC-7) und Depot (AC-8) nach ADR-0005. Alles liegt in
der Datei und übersteht einen Neustart (AC-9).

## Design

**Schichten nach ADR-0002.** `domain` hält Modell, Validierung, Bewertung
und die Ports; `application` die Anwendungsfälle; `adapters.sqlite` und
`adapters.web` die Technik; `main` verdrahtet.

**Aktueller Kurs.** `price` hält nur eingetragene Kurse; der Kaufkurs einer
Order wird nicht doppelt gespeichert (ADR-0002, abgeleitete Werte). Der
aktuelle Kurs ist der Kandidat mit dem jüngsten Datum aus den manuellen
Kursen und den Kaufkursen der Orders; am selben Tag schlägt der manuelle
Kurs (Herkunft „manuell“) den Orderkurs (Herkunft „Order“). Ein zweiter
manueller Kurs am selben Tag ersetzt den ersten (Upsert).

**Bewertung.** Je Order: E = n·k + c, W = n·K, G = W − E, G% = G / E. Je
Position: Summen der Orders, Ø-Einstandskurs = E / n. Depot: Summen der
Positionen, G% = ΣG / ΣE. Alles `Decimal`, gerundet erst in der Anzeige
(ADR-0005).

**Oberfläche** nach `wireframe.html`: Depot (`/`), Kauf erfassen
(`/kauf`), Position (`/positionen/{id}`). Jinja-Templates, serverseitig
gerendert; HTMX für alle Interaktionen (Produktinhaber, 2026-12-08):

- „Neues Wertpapier“ lädt die Felder Name, Typ, ISIN als Fragment nach.
- Das Kaufformular sendet per `hx-post`; bei Fehlern tauscht der Server
  das Formular mit Meldungen aus (Status 200), bei Erfolg leitet
  `HX-Redirect` zur Position.
- „Kurs speichern“ tauscht Kennzahlen und Orderliste der Position aus.
- Jedes Formular trägt auch `method` und `action`; ohne Header
  `HX-Request` antwortet der Server mit der ganzen Seite oder 303.
  (architect, 2026-12-08)

`htmx.min.js` (Version 2) liegt unter `adapters/web/static/` und wird
lokal ausgeliefert (ADR-0001, offline).

**Datendatei.** Standard `$XDG_DATA_HOME/orderbuch/orderbuch.db`, sonst
`~/.local/share/orderbuch/orderbuch.db`; `--data` überschreibt,
`--port` (Standard 8000) wählt den Port (Produktinhaber, 2026-12-08). Das
Verzeichnis wird angelegt. Lässt sich die Datei nicht öffnen, meldet der
Befehl das auf stderr und endet mit Code 2; Bildschirm 4 des Wireframes
entfällt damit.
(architect, 2026-12-08)

**Schema** wird beim Öffnen mit `CREATE TABLE IF NOT EXISTS` angelegt und
`PRAGMA user_version = 1` gesetzt, damit ein späteres Item Migrationen
daran anknüpfen kann; Migrationen selbst sind nicht Teil des Items.
(architect, 2026-12-08)

**Heute** ist das lokale Datum des Rechners (`Clock`-Port), für die Regel
„Datum nicht in der Zukunft“.

## Interfaces

- **Befehl** `orderbuch [--data PFAD] [--port N]`; Exit 2 bei nicht
  öffnbarer Datendatei.
- **HTTP-Routen** (nur 127.0.0.1): `GET /`, `GET /kauf`,
  `GET /kauf/neues-wertpapier` (Fragment), `POST /kauf`,
  `GET /positionen/{id}`, `POST /positionen/{id}/kurs`, `GET /static/…`.
- **Schema** (SQLite, `user_version` 1; Spaltennamen englisch):
  (architect, 2026-12-08)

  ```sql
  CREATE TABLE security (id INTEGER PRIMARY KEY, isin TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL, type TEXT NOT NULL CHECK (type IN ('ETF','AKTIE')));
  CREATE TABLE trade (id INTEGER PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES security(id),
    kind TEXT NOT NULL CHECK (kind IN ('KAUF')), date TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0), price TEXT NOT NULL,
    costs TEXT NOT NULL, venue TEXT, note TEXT);
  CREATE TABLE price (id INTEGER PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES security(id), date TEXT NOT NULL,
    price TEXT NOT NULL, source TEXT NOT NULL CHECK (source IN ('MANUELL')),
    UNIQUE (security_id, date, source));
  ```

  `date` als ISO-Text `JJJJ-MM-TT`, Beträge nach ADR-0005. `kind` und
  `source` sind für Verkauf und Kursabruf späterer Items vorbereitet.

## Program design

```python
# domain/model.py
class SecurityType(StrEnum): ETF; AKTIE
class PriceOrigin(StrEnum): MANUELL; ORDER
@dataclass(frozen=True) class Security: id: int | None; isin: str; name: str; type: SecurityType
@dataclass(frozen=True) class Purchase: id: int | None; security_id: int; date: date;
    quantity: int; price: Decimal; costs: Decimal; venue: str | None; note: str | None
@dataclass(frozen=True) class ManualPrice: security_id: int; date: date; price: Decimal
@dataclass(frozen=True) class PricePoint: date: date; price: Decimal; origin: PriceOrigin
@dataclass(frozen=True) class PurchaseForm: security_id: str; name: str; type: str; isin: str;
    date: str; quantity: str; price: str; costs: str; venue: str; note: str   # Rohtext

# domain/validation.py
@dataclass(frozen=True) class FieldError: field: str; message: str
def is_valid_isin(text: str) -> bool                       # Format + Prüfziffer
def parse_decimal(text: str) -> Decimal | None             # ADR-0005, Komma/Punkt
def parse_quantity(text: str) -> int | None                # nur ganze Zahl > 0
def validate_purchase(form: PurchaseForm, today: date) -> tuple[Purchase | None, Security | None, list[FieldError]]
def validate_price(date_text: str, price_text: str, today: date) -> tuple[date, Decimal] | list[FieldError]

# domain/valuation.py
def current_price(manual: Sequence[ManualPrice], purchases: Sequence[Purchase]) -> PricePoint | None
@dataclass(frozen=True) class OrderValue: purchase: Purchase; cost: Decimal; market: Decimal; gain: Decimal; gain_pct: Decimal
@dataclass(frozen=True) class PositionValue: security: Security; quantity: int; avg_cost: Decimal;
    cost: Decimal; market: Decimal; gain: Decimal; gain_pct: Decimal; price: PricePoint; orders: list[OrderValue]
@dataclass(frozen=True) class DepotValue: positions: list[PositionValue]; cost: Decimal; market: Decimal; gain: Decimal; gain_pct: Decimal
def value_order(p: Purchase, price: Decimal) -> OrderValue
def value_position(s: Security, purchases: Sequence[Purchase], manual: Sequence[ManualPrice]) -> PositionValue
def value_depot(positions: Sequence[PositionValue]) -> DepotValue   # nach Name sortiert

# domain/ports.py  (Protocols)
class SecurityRepository: add(s) -> Security; get(id) -> Security | None; by_isin(isin) -> Security | None; all() -> list[Security]
class PurchaseRepository: add(p) -> Purchase; for_security(id) -> list[Purchase]
class PriceRepository: upsert_manual(mp) -> None; for_security(id) -> list[ManualPrice]
class UnitOfWork: securities; purchases; prices; __enter__/__exit__ (Commit oder Rollback)
class Clock: today() -> date

# application/orderbook.py
class Orderbook(uow_factory: Callable[[], UnitOfWork], clock: Clock):
    record_purchase(form: PurchaseForm) -> int | list[FieldError]     # Security-Id
    record_price(security_id: int, date_text: str, price_text: str) -> list[FieldError]
    position(security_id: int) -> PositionValue | None
    depot() -> DepotValue
    securities() -> list[Security]

# adapters/sqlite/: open_database(path: Path) -> sqlite3.Connection; SqliteUnitOfWork
# adapters/web/:    create_app(orderbook: Orderbook) -> FastAPI; format.py: eur(d), pct(d)
# main.py:          main(argv: Sequence[str] | None = None) -> None; default_data_path(env) -> Path
```

**Aufrufketten.**

- AC-1, AC-2, AC-3: `POST /kauf` → `Orderbook.record_purchase` →
  `validate_purchase` → (Fehler: Formular-Fragment mit `FieldError`) oder
  `UnitOfWork`: `securities.by_isin`/`add`, `purchases.add` → `HX-Redirect`
  zu `/positionen/{id}`.
- AC-4: `POST /positionen/{id}/kurs` → `Orderbook.record_price` →
  `validate_price` → `prices.upsert_manual` → Fragment aus
  `Orderbook.position`.
- AC-4, AC-5, AC-6, AC-7: `GET /positionen/{id}` → `Orderbook.position` →
  `value_position` → `current_price`, `value_order`.
- AC-8: `GET /` → `Orderbook.depot` → `value_position` je Wertpapier →
  `value_depot`.
- AC-9: `main` → `open_database(path)` → `create_app` → `uvicorn.run(host="127.0.0.1")`.

**Tests nach ADR-0004.** Unit: Bewertung mit dem Beispiel des Intents
(AC-6, AC-7, AC-8), `current_price` (AC-4, AC-5), Validierung (AC-2, AC-3)
mit einer festen `Clock`. Integration: Repositories gegen eine temporäre
Datei, Schließen und Wiederöffnen (AC-9). Web: TestClient für jede Route,
mit und ohne Header `HX-Request` (AC-1 bis AC-8).

## Risks and triggers

- **dependency:** fastapi (Web-Schicht), uvicorn (Server), jinja2
  (Templates), python-multipart (Formulare für FastAPI); Dev: httpx (für
  den TestClient). `htmx.min.js` wird als Datei übernommen (Lizenz 0BSD).
- **interface:** neue Routen und Optionen des Befehls.
- **schema:** erstes Schema; ohne Migrationen muss ein späteres Item, das
  eine Spalte ändert, die Migration an `user_version` anknüpfen.
- **HTMX ohne Browser-Tests:** die Tests prüfen Fragmente und Header, nicht
  das Verhalten im Browser; der Vertrag „ohne `HX-Request` ganze Seite“
  hält die Formulare auch ohne JavaScript benutzbar.
- **Datum im Formular:** `<input type="date">` liefert ISO; die Anzeige
  folgt dem deutschen Format.

## Decisions

- Datendatei unter dem XDG-Pfad, Optionen `--data` und `--port`.
  (Produktinhaber, 2026-12-08)
- Aktueller Kurs abgeleitet aus manuellen Kursen und Orderkursen, kein
  Orderkurs in `price`. (Produktinhaber, 2026-12-08)
- HTMX für alle Interaktionen. (Produktinhaber, 2026-12-08)
- Zahlenregeln als ADR-0005, kaufmännische Rundung.
  (Produktinhaber, 2026-12-08)
