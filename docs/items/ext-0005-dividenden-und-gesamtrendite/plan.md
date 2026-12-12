---
schema: synapse/v1
type: plan
id: 'ext-0005'
title: 'Dividenden und Gesamtrendite'
description: 'Drei Increments nach Verhalten: Dividende erfassen mit Gesamtrendite der Position und Sperre der letzten Order, Dividende korrigieren und löschen, Depot mit Dividenden und Gesamt.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-11T23:20:00+01:00'
sources:
- id: spec
  resource: docs/items/ext-0005-dividenden-und-gesamtrendite/spec.md
  title: Spec ext-0005
- id: wireframe
  resource: docs/items/ext-0005-dividenden-und-gesamtrendite/wireframe.html
  title: Wireframe ext-0005
increments:
- id: INC-1
  title: Dividende erfassen und Gesamtrendite
  covers: [AC-1, AC-2, AC-3, AC-7, AC-8, AC-9]
  lines: 700
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/sqlite/*.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/integration/**
  - tests/web/**
- id: INC-2
  title: Dividende korrigieren und löschen
  covers: [AC-4, AC-5, AC-8]
  lines: 400
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/sqlite/repositories.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/integration/**
  - tests/web/**
- id: INC-3
  title: Depot mit Dividenden und Gesamt
  covers: [AC-6]
  lines: 300
  paths:
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
---

## Increments

Alle Increments setzen voraus, dass ext-0002 bis ext-0004 vollständig auf
`main` liegen; die Regel `plan` von synapse erzwingt das. Die Zahlen der
Beispiele stehen in den Akzeptanzkriterien des Intents. Der Build ist
`uv run poe check`.

### INC-1

**Dividende erfassen und Gesamtrendite** (AC-1, AC-2, AC-3, AC-7, AC-8,
AC-9).

**Tests zuerst.**

- `tests/unit/test_validation.py`: `validate_dividend` nimmt 8,50 und
  2,10 an und weist Zukunftsdatum, 0, −1,00 und „abc“ ab (AC-2); ein
  Datum ohne Bestand ist kein Fehler (AC-7).
- `tests/unit/test_valuation.py`: die Position am Ende von ext-0004 mit
  beiden Dividenden ergibt Dividenden 10,60, Einstand aller Käufe
  1.602,00, Gesamtgewinn 476,60 und 29,75 % (AC-3); eine geschlossene
  Position rechnet mit `gain` 0.
- `tests/unit/test_orderbook.py`: `record_dividend` speichert und gibt
  `None` für ein unbekanntes Wertpapier; `delete_purchase` und das
  Umhängen der letzten Order eines Wertpapiers mit Dividenden ergeben
  `DIVIDENDS_FIRST`, und nichts ist geschrieben (AC-9).
- `tests/integration/test_sqlite.py`: Tabelle `dividend`, Wiederöffnen
  (AC-8); eine Datei mit `user_version` 2 ergibt `OutdatedDataFile`.
- `tests/web/test_dividends.py`: Formular nach Wireframe 2 und 2b, mit
  und ohne `HX-Request`; die Position zeigt Liste und Kennzahlen nach
  Wireframe 1; leerer Zustand „Noch keine Dividenden erfasst.“

Sie scheitern, weil Tabelle, Repository, Validierung, Anwendungsfall und
die Kennzahlen fehlen.

**Code.** Schema mit `dividend`, `SCHEMA_VERSION = 3`; `Dividend`,
`DividendForm`, `validate_dividend`, `DIVIDENDS_FIRST`;
`DividendRepository` (Port und SQLite, hier `add` und `for_security`);
`value_position` mit Dividenden; `Orderbook.record_dividend`; Sperre in
`delete_purchase` und `correct_purchase`; Routen
`/positions/{id}/dividends/new` und `/positions/{id}/dividends`;
Templates `dividend_new.html`, `_dividend_form.html`; Position mit Liste
und Kennzahlen.

**Verifikation.** Build grün; von Hand beide Dividenden erfassen und die
Gesamtrendite gegen das Intent prüfen.

### INC-2

**Dividende korrigieren und löschen** (AC-4, AC-5, AC-8).

**Tests zuerst.**

- `tests/unit/test_orderbook.py`: `correct_dividend` auf 3,10 und
  `delete_dividend` der Dividende vom 15.06.2025; unbekannte Id gibt
  `None`; ein Fehler ändert nichts.
- `tests/integration/test_sqlite.py`: `dividends.get`, `update`,
  `delete`, Wiederöffnen (AC-8).
- `tests/web/test_dividends.py`: Bearbeiten-Formular gefüllt; nach dem
  Speichern zeigt die Position 11,60 / 477,60 / 29,81 % (AC-4); der Knopf
  „Löschen“ trägt `hx-confirm` mit dem Text aus Wireframe 1, danach
  2,10 / 468,10 / 29,22 % (AC-5); 404 für eine unbekannte Dividende.

Sie scheitern, weil die Anwendungsfälle, die Repository-Methoden und die
Routen fehlen.

**Code.** `DividendRepository.get`/`update`/`delete`;
`Orderbook.dividend`, `correct_dividend`, `delete_dividend`; Routen
`/dividends/{id}/edit` und `/dividends/{id}/delete`; Template
`dividend_edit.html`; Aktionen in der Liste.

**Verifikation.** Build grün; im Browser eine Dividende löschen, die
Rückfrage einmal abbrechen und einmal bestätigen.

### INC-3

**Depot mit Dividenden und Gesamt** (AC-6).

**Tests zuerst.**

- `tests/unit/test_valuation.py`: `value_depot` mit Welt-ETF und
  Beispiel-Aktie ergibt Dividenden 10,60, Gesamt 376,60 und 14,47 %,
  nicht den Mittelwert; geschlossene Positionen zählen in den Summen mit.
- `tests/web/test_depot.py`: die Spalten „Dividenden (€)“, „Gesamt (€)“
  und „Gesamt (%)“ nach Wireframe 3 mit Summenzeile.

Sie scheitern, weil `DepotValue` die neuen Summen nicht hat und die
Spalten fehlen.

**Code.** `value_depot` mit Dividenden und Gesamt; `Orderbook.depot`
gibt die Dividenden je Wertpapier weiter; Depot-Template.

**Verifikation.** Build grün; im Browser die Breite der Tabelle prüfen.

## Risks

1. **INC-1, eigene Datendatei:** nach dem Merge ist eine Datei der
   Version 2 neu anzulegen (ADR-0006).
2. **INC-1, Sperre:** sie greift in `delete_purchase` und
   `correct_purchase` aus ext-0003 ein, die ext-0004 schon um die
   Bestandsprüfung erweitert hat; die Tests beider Items bleiben grün.
3. **INC-3, Breite der Tabelle:** elf Spalten mit „Aktueller Kurs“; ist sie im Browser nicht
   lesbar, folgt eine Änderung mit dem Sortieren (US-10).
