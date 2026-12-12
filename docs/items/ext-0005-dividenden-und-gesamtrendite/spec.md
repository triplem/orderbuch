---
schema: synapse/v1
type: spec
id: 'ext-0005'
title: 'Dividenden und Gesamtrendite'
description: 'Dividenden liegen in einer eigenen Tabelle dividend; die Bewertung rechnet je Position und im Depot Dividenden, Gesamtgewinn und Gesamtrendite auf den Einstand aller Käufe; das Schema steigt auf user_version 3 ohne Migration.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-11T23:15:00+01:00'
sources:
- id: intent
  resource: docs/items/ext-0005-dividenden-und-gesamtrendite/intent.md
  title: Intent ext-0005
- id: wireframe
  resource: docs/items/ext-0005-dividenden-und-gesamtrendite/wireframe.html
  title: Wireframe ext-0005
- id: spec-ext-0004
  resource: docs/items/ext-0004-verkauf-mit-fifo-und-realisiertem-gewinn/spec.md
  title: Spec ext-0004
adrs: ['0002', '0004', '0005', '0006']
triggers: [interface, schema]
---

## Overview

Die Positionsseite bekommt „Dividende erfassen“ und eine Liste der
Dividenden mit „Bearbeiten“ und „Löschen“ (Wireframe, Ansichten 1 und 2).
Eine Dividende liegt in der neuen Tabelle `dividend` (AC-1, AC-8); das
Formular prüft Datum und Betrag, nicht den Bestand (AC-2, AC-7).
Korrigieren und Löschen folgen den Mustern aus ext-0003 (AC-4, AC-5). Die
Bewertung rechnet Dividenden, Gesamtgewinn und Gesamtrendite je Position
(AC-3) und im Depot (AC-6). Das Löschen oder Umhängen der letzten Order
eines Wertpapiers mit Dividenden wird abgelehnt (AC-9). Das Schema steigt
auf `user_version` 3 ohne Migration (ADR-0006).

**Voraussetzung:** ext-0002 bis ext-0004 liegen vollständig auf `main`.

## Design

- **Eigene Tabelle.** Eine Dividende hat weder Stückzahl noch Kurs; sie
  liegt nicht in `trade`, sondern in `dividend` mit `security_id`,
  `date`, `amount` (TEXT nach ADR-0005) und `note`. `Dividend` und
  `DividendRepository` stehen neben `Trade` und `TradeRepository`.
- **Prüfung.** `validate_dividend` nutzt `_date` und `parse_decimal` aus
  `validation.py`: Datum nicht in der Zukunft, Betrag eine Zahl größer 0
  (Wireframe, Ansicht 2b). Der Bestand am Datum zählt nicht, weil Ex-Tag
  und Zahltag auseinanderliegen (Produktinhaber, 2026-12-10).
- **Gesamtrendite.** `value_position` bekommt die Dividenden des
  Wertpapiers. Neu in `PositionValue`: `dividends` (Summe),
  `total_cost` (Einstand aller Käufe, offener und verkaufter Stück, aus
  den Käufen; nicht aus FIFO, das nur offene Stück zählt), `total_gain =
  gain + realized + dividends` und `total_pct = total_gain / total_cost`.
  Bei einer geschlossenen Position ist `gain` 0. `DepotValue` summiert
  `dividends`, `total_cost` und `total_gain` über alle Positionen, auch
  ausgeblendete geschlossene, wie „Realisiert“ in ext-0004, und teilt
  kapitalgewichtet (ADR-0005).
- **Korrigieren und Löschen.** Eigene Seite zum Bearbeiten, Löschen mit
  `POST` und `hx-confirm` mit dem Text aus dem Wireframe; nach Erfolg
  `HX-Redirect` bzw. 303 zur Position. Unbekannte Id: 404.
- **Letzte Order mit Dividenden (AC-9).** `delete_purchase` und
  `correct_purchase` (beim Umhängen) aus ext-0003 prüfen vor der
  Bestandsprüfung aus ext-0004: verlöre das Wertpapier seine letzte Order
  und hat es Dividenden, ist das Ergebnis ein `FieldError` mit „Zuerst
  die Dividenden dieses Wertpapiers löschen.“ So gibt es keine
  Dividenden ohne Position im Depot (Produktinhaber, 2026-12-10).
- **Schema ohne Migration (ADR-0006).** Neue Tabelle, `SCHEMA_VERSION = 3`;
  eine Datei mit Version 2 lehnt `open_database` ab.

## Interfaces

- **HTTP-Routen** (nur 127.0.0.1), neu (architect, 2026-12-10):
  - `GET /positions/{id}/dividends/new`, `POST /positions/{id}/dividends`
  - `GET /dividends/{id}/edit`, `POST /dividends/{id}/edit`
  - `POST /dividends/{id}/delete`

  Formularfelder: `date`, `amount`, `note`.
- **Schema** (`user_version` 3), zusätzlich zu ext-0004:

  ```sql
  CREATE TABLE dividend (id INTEGER PRIMARY KEY,
    security_id INTEGER NOT NULL REFERENCES security(id),
    date TEXT NOT NULL, amount TEXT NOT NULL, note TEXT);
  ```
- **Befehl:** keine Änderung außer der Version der Datendatei.

## Program design

```python
# domain/model.py
@dataclass(frozen=True) class Dividend: id: int | None; security_id: int; date: date;
    amount: Decimal; note: str | None
@dataclass(frozen=True) class DividendForm: date: str; amount: str; note: str   # Rohtext

# domain/validation.py
DIVIDENDS_FIRST = "Zuerst die Dividenden dieses Wertpapiers löschen."
def validate_dividend(form: DividendForm, security_id: int, dividend_id: int | None,
                      today: date) -> Dividend | list[FieldError]

# domain/valuation.py  (Änderungen)
PositionValue: + dividends: Decimal; total_cost: Decimal; total_gain: Decimal;
    total_pct: Decimal; dividend_list: list[Dividend]          # neueste zuerst
DepotValue: + dividends: Decimal; total_cost: Decimal; total_gain: Decimal; total_pct: Decimal
def value_position(s, trades, manual, dividends) -> PositionValue

# domain/ports.py
class DividendRepository: add(d) -> Dividend; get(id) -> Dividend | None;
    update(d) -> None; delete(id) -> None; for_security(id) -> list[Dividend]
class UnitOfWork: securities; trades; prices; dividends

# application/orderbook.py
record_dividend(security_id: int, form: DividendForm) -> list[FieldError] | None
dividend(dividend_id: int) -> Dividend | None
correct_dividend(dividend_id: int, form: DividendForm) -> int | list[FieldError] | None
    # Security-Id nach dem Speichern; None: unbekannt
delete_dividend(dividend_id: int) -> int | None          # Security-Id; None: unbekannt
delete_purchase, correct_purchase: + Prüfung DIVIDENDS_FIRST

# adapters/sqlite/: SCHEMA_VERSION = 3; SqliteDividendRepository
# adapters/web/: Routen oben; dividend_new.html, dividend_edit.html, _dividend_form.html;
#   Position und Depot erweitert
```

**Aufrufketten.**

- AC-1, AC-2, AC-7: `POST /positions/{id}/dividends` →
  `Orderbook.record_dividend` → `validate_dividend` → (Fehler) oder
  `dividends.add` → `HX-Redirect` zu `/positions/{id}`.
- AC-3: `GET /positions/{id}` → `Orderbook.position` →
  `dividends.for_security` → `value_position`.
- AC-4: `POST /dividends/{id}/edit` → `Orderbook.correct_dividend` →
  `validate_dividend` → `dividends.update`.
- AC-5: `POST /dividends/{id}/delete` → `Orderbook.delete_dividend` →
  `dividends.delete`.
- AC-6: `GET /` → `Orderbook.depot` → `value_position` je Wertpapier mit
  seinen Dividenden → `value_depot`.
- AC-8: `open_database` mit Version 3; Wiederöffnen.
- AC-9: `POST /orders/{id}/delete` und `POST /orders/{id}/edit` →
  `delete_purchase`/`correct_purchase` → `dividends.for_security` und
  Zahl der verbleibenden Orders → `DIVIDENDS_FIRST`.

**Tests nach ADR-0004.** Unit: `validate_dividend` (AC-2, AC-7);
Bewertung mit dem Beispiel (AC-3, AC-4, AC-5) und Depot (AC-6);
`Orderbook` für Erfassen, Korrigieren, Löschen und die Sperre (AC-9).
Integration: Tabelle `dividend`, Wiederöffnen, Ablehnung einer Datei mit
Version 2 (AC-8). Web: Formulare mit und ohne `HX-Request`, Liste,
`hx-confirm` am Knopf „Löschen“, Depot mit den neuen Spalten.

## Risks and triggers

- **schema:** neue Tabelle und `user_version` 3; Dateien der Version 2
  sind neu anzulegen (ADR-0006).
- **interface:** neue Routen.
- **Einstand aller Käufe:** Basis der Gesamtrendite; er bleibt nach
  einem Verkauf gleich, damit Gewinn und Basis zusammenpassen. Ein Test
  rechnet das Beispiel nach dem Verkauf.
- **Breite Depottabelle:** elf Spalten mit „Aktueller Kurs“; ob sie lesbar bleibt, prüft die
  Person im Browser. Sortieren und Ausblenden kommen später (US-10).
- Keine neue Abhängigkeit.

## Decisions

- Nettobetrag, keine Steuern (Produktinhaber, 2026-12-10).
- Gesamtrendite = Gesamtgewinn / Einstand aller Käufe, im Depot
  kapitalgewichtet (Produktinhaber, 2026-12-10).
- Dividenden lassen sich korrigieren und löschen (Produktinhaber,
  2026-12-10).
- Keine Prüfung des Bestands am Datum (Produktinhaber, 2026-12-10).
- Eigene Tabelle `dividend` statt einer Art in `trade`, weil Stückzahl
  und Kurs fehlen (architect, 2026-12-10).
