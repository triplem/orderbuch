---
schema: synapse/v1
type: plan
id: 'ext-0027'
title: 'Kostenquote je Position und im Depot'
description: 'Ein Increment: Kosten, Ordervolumen und Quote in der Bewertung, die Spalten order_costs und cost_ratio, ohne gewählte Ansicht ausgeblendet, und die Kennzahl „Ordergebühren“ auf der Positionsseite.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-22T14:23:17+01:00'
sources:
- id: spec
  resource: docs/items/ext-0027-kostenquote-je-position-und-im-depot/spec.md
  title: Spec ext-0027
- id: wireframe
  resource: docs/items/ext-0027-kostenquote-je-position-und-im-depot/wireframe.html
  title: Wireframe ext-0027
increments:
- id: INC-1
  title: Kosten und Kostenquote in Depot und Position
  covers: [AC-1, AC-2, AC-3, AC-4]
  lines: 300
  paths:
  - src/orderbuch/domain/model.py
  - src/orderbuch/domain/valuation.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/_depot_table.html
  - src/orderbuch/adapters/web/templates/_position_body.html
  - tests/**
---

Ein Increment: Spalten, Summenzeile und Kennzahl hängen an denselben
Werten, und das Ausblenden ohne gewählte Ansicht gehört zu den Spalten.

(architect, 2026-12-22: Q1)

## Increments

### INC-1

**Tests zuerst** (sie scheitern, weil `order_costs`, `order_volume`,
`cost_ratio` und die Spalten `ORDER_COSTS` und `COST_RATIO` fehlen):

- `tests/unit/test_valuation.py`: Die Position aus AC-1 (Kauf 10 × 50,00
  mit 5,00, Kauf 10 × 60,00 mit 7,00, Verkauf 5 × 70,00 mit 4,90) hat
  `order_costs` 16,90, `order_volume` 1.450,00 und eine Quote, die mit
  `pct` 1,17 ergibt; ohne Kosten 0 und 0 (AC-4); `value_depot` mit
  einer offenen und einer geschlossenen Position summiert beide und
  teilt die Summen (AC-2); `sort_positions` nach beiden Spalten in
  beiden Richtungen, eine geschlossene Position wird nach ihrem Wert
  einsortiert (AC-3).
- `tests/web/test_depot_view.py`: ohne `hide` fehlen „Kosten (€)“ und
  „Kostenquote (%)“; `hide=` zeigt sie; das Menü mit allen Haken führt
  zu `/?hide=`, ohne die beiden zu `/`; `hide=gain` zeigt die neuen
  Spalten und blendet nur „Gewinn (€)“ aus; `sort=cost_ratio` sortiert,
  die Überschrift trägt `aria-sort` (AC-3). Bestehende Tests, die die
  Überschriften oder die Werte von `hide` aufzählen, werden angepasst.
- `tests/web/test_depot.py`: mit `hide=` und `closed=1` zeigen die Zeile
  der Position 16,90 und 1,17, die geschlossene Position ihre Werte und
  die Summenzeile Kosten und Quote aller Orders; mit `hide=` ohne
  `closed` zählt die Summenzeile die geschlossene Position mit (AC-1,
  AC-2).
- `tests/web/test_position.py`: „Ordergebühren“ mit „16,90 € · 1,17 %“
  (AC-1).

**Code** nach dem Program design der Spec: die Spalten in
`DepotColumn`, die Felder und Summen in `valuation.py` mit
Sortierschlüsseln, `_DEFAULT_VIEW`, `parse_view`, `depot_url`,
`depot_page` und `_current_view` in `app.py`, Überschriften und Makro
`totals` in `_depot_table.html` und die Kennzahl in
`_position_body.html`.

**Prüfung:** `uv run poe check` scheitert am Commit der Tests und ist am
Tip grün. Von Hand: Depotseite öffnen, die Spalten über „Spalten“
einblenden, nach „Kostenquote (%)“ sortieren, die Adresse neu laden;
eine Positionsseite.

## Risks

- **Adresse:** `hide` fehlend und leer müssen verschieden bleiben, auch in
  `_current_view`, das die Adresse aus dem Header `HX-Current-URL` liest;
  ein Test mit `hide=` über den Knopf „Kurse abrufen“ hält das fest.
- **Breite Tests:** Tests mit fester Spaltenzahl ändern sich; ihre
  Absicht bleibt.
