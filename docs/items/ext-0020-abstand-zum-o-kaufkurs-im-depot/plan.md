---
schema: synapse/v1
type: plan
id: 'ext-0020'
title: 'Abstand zum Ø-Kaufkurs im Depot'
description: 'Ein Increment: avg_price_gap in der Bewertung, die Spalte AVG_PRICE_GAP mit Sortierung und die Marke „unter Ø-Kaufkurs“ in der Depottabelle.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-19T23:05:06+01:00'
sources:
- id: spec
  resource: docs/items/ext-0020-abstand-zum-o-kaufkurs-im-depot/spec.md
  title: Spec ext-0020
- id: wireframe
  resource: docs/items/ext-0020-abstand-zum-o-kaufkurs-im-depot/wireframe.html
  title: Wireframe ext-0020
increments:
- id: INC-1
  title: Abstand zum Ø-Kaufkurs als Spalte und Marke
  covers: [AC-1, AC-2, AC-3, AC-4, AC-5]
  lines: 250
  paths:
  - src/orderbuch/domain/model.py
  - src/orderbuch/domain/valuation.py
  - src/orderbuch/adapters/web/templates/_depot_table.html
  - src/orderbuch/adapters/web/templates/base.html
  - tests/**
---

Ein Increment: Spalte, Marke und Sortierung hängen am selben Wert, und
keines davon lässt sich ohne die anderen sinnvoll prüfen.

(agent's choice, to confirm: Q1)

## Increments

### INC-1

**Tests zuerst** (sie scheitern, weil `PositionValue.avg_price_gap`
und `DepotColumn.AVG_PRICE_GAP` fehlen):

- `tests/unit/test_valuation.py`: Ø-Kaufkurs 16,40 € gegen den Kurs
  15,06 €, 19,42 € und 16,40 € ergibt einen Abstand, der gerundet
  −8,17 %, 18,41 % und 0 ist; eine geschlossene Position hat `None`
  (AC-1 bis AC-3). `sort_positions` nach `AVG_PRICE_GAP` in beiden
  Richtungen, die geschlossene Position am Ende, gleiche Werte nach Name
  (AC-4).
- `tests/web/test_depot.py`: Die Depotseite zeigt die Überschrift
  „Abstand zum Ø-Kaufkurs (%)“ hinter „Gewinn (%)“, die Zellen −8,17
  mit Klasse `neg`, 18,41 mit `pos` und 0,00 ohne Klasse, die Marke
  `tag below` „unter Ø-Kaufkurs“ nur bei der ersten Position, „–“ bei
  einer geschlossenen Position und eine leere Zelle in der Summenzeile
  (AC-1 bis AC-3).
- `tests/web/test_depot_view.py`: Die Liste der Überschriften nennt die
  neue Spalte; `sort=avg_price_gap` sortiert, `hide=avg_price_gap`
  blendet sie aus, die Marke bleibt, und das Menü „Spalten“ führt sie
  (AC-4, AC-5). Vorhandene Tests mit fester Spaltenzahl werden
  angepasst.

**Code** nach dem Program design der Spec: das Feld und der Wert in
`value_position`, die Spalte in `DepotColumn`, `_SORT_KEYS` und
`_OPEN_SHARE_COLUMNS`, Überschrift, Zellen und Marke in
`_depot_table.html` und die Regel `.tag.below` in `base.html`.

**Prüfung:** `uv run poe check` scheitert am Commit der Tests und ist am
Tip grün. Von Hand: die Depotseite im Browser, hell und dunkel, mit der
Marke beim SPDR ACWI IMI, sobald dessen Kurs unter dem Ø-Kaufkurs liegt.

## Risks

- **Vorhandene Tests** mit fester Liste der Überschriften oder
  Spaltenzahl scheitern mit der neuen Spalte; der Lauf passt sie im
  Commit der Tests an, damit sie zum Tip passen.
- **Unbereinigte Kurse:** Solange die echte Datendatei die Kurse des
  SPDR vor dem Split hält, ist dessen Abstand falsch. „Kurse abrufen“
  bereinigt sie (ext-0019).
