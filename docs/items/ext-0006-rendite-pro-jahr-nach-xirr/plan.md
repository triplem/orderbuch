---
schema: synapse/v1
type: plan
id: 'ext-0006'
title: 'Rendite pro Jahr nach XIRR'
description: 'Zwei Increments nach Verhalten: Rendite p. a. der Position mit der Funktion xirr, dann Rendite p. a. im Depot aus allen Zahlungen.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-12T11:20:00+01:00'
sources:
- id: spec
  resource: docs/items/ext-0006-rendite-pro-jahr-nach-xirr/spec.md
  title: Spec ext-0006
- id: wireframe
  resource: docs/items/ext-0006-rendite-pro-jahr-nach-xirr/wireframe.html
  title: Wireframe ext-0006
increments:
- id: INC-1
  title: Rendite p. a. der Position
  covers: [AC-1, AC-2, AC-4, AC-5]
  lines: 300
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
- id: INC-2
  title: Rendite p. a. im Depot
  covers: [AC-3, AC-4]
  lines: 200
  paths:
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
---

## Increments

Beide Increments setzen voraus, dass ext-0002 bis ext-0005 vollständig
auf `main` liegen; die Regel `plan` von synapse erzwingt das. Der Build
ist `uv run poe check`.

### INC-1

**Rendite p. a. der Position** (AC-1, AC-2, AC-4, AC-5).

**Tests zuerst.** `tests/unit/test_xirr.py` mit den Fällen oben;
`tests/unit/test_valuation.py` für `cash_flows` und `value_position`;
`tests/web/test_position.py`: „Rendite p. a.“ 59,11 % beim Welt-ETF, „–“
mit Hinweis bei der Beispiel-Aktie, 60,72 % und „–“ nach dem Verkauf der
restlichen Stück, neue Rendite nach dem Löschen einer Dividende. Sie
scheitern, weil `xirr`, `cash_flows` und die Kennzahl fehlen.

**Code.** `domain/xirr.py`; `cash_flows`; `PositionValue.xirr`;
`Orderbook.position` mit dem heutigen Datum; Positions-Template.

**Verifikation.** Build grün; von Hand die Zahlen des Welt-ETF gegen eine
Tabellenkalkulation (XINTZINSFUSS) prüfen.

### INC-2

**Rendite p. a. im Depot** (AC-3, AC-4).

**Tests zuerst.** `tests/unit/test_valuation.py`: `value_depot` ergibt
22,57 % aus allen Zahlungen, mit und ohne ausgeblendete geschlossene
Positionen gleich; `tests/web/test_depot.py`: Spalte „Rendite p. a. (%)“
und Summenzeile nach Wireframe. Sie scheitern, weil `DepotValue.xirr` und
die Spalte fehlen.

**Code.** `value_depot` mit den Zahlungen aller Positionen;
`Orderbook.depot` mit dem heutigen Datum; Depot-Template.

**Verifikation.** Build grün; im Browser die Breite der Tabelle prüfen.

## Risks

1. **INC-1, Laufzeit:** Bisektion in `Decimal` mit etwa 30 Schritten je
   Position und jedem Aufruf der Seite; bei einem privaten Depot
   unkritisch. Wird die Depotseite spürbar langsam, folgt eine Änderung.
2. **INC-2, Breite der Tabelle:** zwölf Spalten; das Sortieren und
   Ausblenden folgt in Item E (US-10).
