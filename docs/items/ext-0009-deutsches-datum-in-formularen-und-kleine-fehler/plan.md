---
schema: synapse/v1
type: plan
id: 'ext-0009'
title: 'Deutsches Datum in Formularen und kleine Fehler'
description: 'Ein Inkrement mit Tests zuerst und je einem Commit für Datum, Attribute und leeres Depot.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-13T15:20:00+01:00'
sources:
- id: spec
  resource: docs/items/ext-0009-deutsches-datum-in-formularen-und-kleine-fehler/spec.md
  title: Spec ext-0009
increments:
- id: INC-1
  title: Deutsches Datum und zwei kleine Fehler
  covers: [AC-1, AC-2, AC-3, AC-4, AC-5]
  lines: 300
  paths:
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/**
  - src/orderbuch/application/orderbook.py
  - tests/web/**
---

## Increments

### INC-1

**Deutsches Datum und zwei kleine Fehler** (AC-1 bis AC-5).

**Tests zuerst.** In `tests/web/`: ein neues `test_form_dates.py` für
AC-1 bis AC-3; in `test_purchase.py` die Attribute (AC-4); in
`test_depot.py` das Depot nur aus geschlossenen Positionen (AC-5).
Bestehende Tests, die `type="date"` oder ISO-Werte im Feld erwarten
(`test_order_edit.py`, `test_dividends.py`), stellt derselbe Commit auf
das deutsche Format um. Sie scheitern, weil die Felder noch
`type="date"` und ISO-Werte haben.

**Code.** Je ein Commit mit `Fixes:` für das Inkrement, das den Fehler
brachte: Datumsfelder, Vorbelegung und `Orderbook.today` (AC-1 bis
AC-3); `attrs|safe` (AC-4); `has_positions` (AC-5).

**Verifikation.** Build grün; im Browser mit englischer Spracheinstellung
ein Datum eingeben und eine Order bearbeiten.

## Risks

- Ein Lauf auf Grundlage des kleinen Profils liegt schon als
  `synapse/ext-0009-inc-1` vor; er wird nach dem Merge dieses Plans
  geprüft und braucht keinen neuen Lauf, wenn er zu Spec und Plan passt.
