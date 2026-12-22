---
schema: synapse/v1
type: spec
id: 'ext-0027'
title: 'Kostenquote je Position und im Depot'
description: 'PositionValue und DepotValue bekommen order_costs, order_volume und cost_ratio, DepotColumn die Spalten order_costs und cost_ratio mit Sortierschlüssel; die Spalten sind ohne gewählte Ansicht ausgeblendet, und die Positionsseite zeigt „Ordergebühren“.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-22T14:22:41+01:00'
sources:
- id: intent
  resource: docs/items/ext-0027-kostenquote-je-position-und-im-depot/intent.md
  title: Intent ext-0027
- id: wireframe
  resource: docs/items/ext-0027-kostenquote-je-position-und-im-depot/wireframe.html
  title: Wireframe ext-0027
adrs: ['0002', '0005']
triggers: []
---

## Overview

`value_position` summiert über alle Orders einer Position, Käufe und
Verkäufe, die Kosten (`order_costs`) und Stück × Kurs
(`order_volume`) und teilt sie zu `cost_ratio` (AC-1, AC-4).
`value_depot` summiert beide über alle Positionen, geschlossene
eingeschlossen, und teilt erst die Summen (AC-2). `DepotColumn`
bekommt `ORDER_COSTS` und `COST_RATIO` hinter `XIRR`, mit
Sortierschlüsseln; sie gehören nicht zu den Spalten der offenen
Anteile, eine geschlossene Position zeigt sie also (AC-2, AC-3). Die
Ansicht ohne Auswahl blendet beide aus (AC-3). Die Zellen kommen in das
Makro `totals` von `_depot_table.html`, das Positionen, geschlossene
Positionen und Summenzeile schreibt; `_position_body.html` zeigt die
Kennzahl „Ordergebühren“ (AC-1).

## Design

Das Wireframe `wireframe.html` zeigt Tabelle, Menü und Positionsseite.

**Rechnung.** Ungerundet in der Domain (ADR-0005); `cost_ratio` ist
`order_costs / order_volume`. Eine Position hat immer mindestens einen
Kauf, ihr Volumen ist also größer als 0, solange ein Kurs größer als 0
gespeichert ist, was die Prüfung der Formulare verlangt. Für ein leeres
Depot ist die Quote der Summe 0, wie `gain_pct`.

**Ausgeblendet ohne gewählte Ansicht.** Heute nennt die Adresse die
ausgeblendeten Spalten, und ohne `hide` ist nichts ausgeblendet, damit
eine neue Spalte auch in alten Lesezeichen erscheint. Neu:

- `_DEFAULT_VIEW.hidden` ist `{ORDER_COSTS, COST_RATIO}`.
- `parse_view` nimmt ohne Parameter `hide` diese Vorgabe; mit `hide`,
  auch leer (`hide=`), genau die genannten Spalten.
- `depot_url` schreibt `hide` nur, wenn die Auswahl von der Vorgabe
  abweicht, und dann vollständig, auch als leeres `hide=`, wenn alles
  sichtbar ist.
- Die Route `/` reicht `hide` als `str | None` durch, damit fehlend und
  leer verschieden bleiben.

Folge: Ein altes Lesezeichen mit `hide=…` zeigt die beiden neuen
Spalten, eines ohne `hide` nicht. Das Menü „Spalten“ schickt wie bisher
die gezeigten Spalten.

(agent's choice, to confirm: Q1)

**Sortieren.** Wie die übrigen Spalten über `_SORT_KEYS`; gleiche Werte
nach Name. Beide Spalten fehlen in `_OPEN_SHARE_COLUMNS`, weil eine
geschlossene Position Kosten gezahlt hat.

## Interfaces

- Die Adresse der Depotseite: ohne `hide` sind `order_costs` und
  `cost_ratio` ausgeblendet; `hide=` (leer) zeigt alle Spalten. Die
  übrigen Parameter bleiben.
- Keine Änderung an Speicher oder Schema.

## Program design

**`src/orderbuch/domain/model.py`:** `DepotColumn.ORDER_COSTS =
"order_costs"` und `DepotColumn.COST_RATIO = "cost_ratio"` nach `XIRR`.

**`src/orderbuch/domain/valuation.py`:**

- `PositionValue` und `DepotValue` bekommen am Ende `order_costs:
  Decimal`, `order_volume: Decimal` und `cost_ratio: Decimal`, mit
  Vorgabe `Decimal(0)`, damit bestehende Aufrufe ohne sie gültig bleiben.
- `value_position`: `order_costs = sum(t.costs for t in trades)`,
  `order_volume = sum(t.quantity * t.price for t in trades)`,
  `cost_ratio = order_costs / order_volume if order_volume else
  Decimal(0)`.
- `value_depot`: dieselben Summen über `ordered` und die Quote aus den
  Summen.
- `_SORT_KEYS`: `ORDER_COSTS: p.order_costs`, `COST_RATIO: p.cost_ratio`.

**`src/orderbuch/adapters/web/app.py`:** `_DEFAULT_VIEW` mit
`hidden=frozenset({DepotColumn.ORDER_COSTS, DepotColumn.COST_RATIO})`;
`parse_view(sort, dir, hide: str | None, closed)`; `depot_url` vergleicht
`target.hidden` mit `_DEFAULT_VIEW.hidden`; `depot_page(hide: str |
None = None)`; `_current_view` liest `hide` als fehlend, wenn die
Adresse es nicht nennt.

**`_depot_table.html`:** `headings` um `(ORDER_COSTS, "Kosten (€)")` und
`(COST_RATIO, "Kostenquote (%)")`; das Makro `totals` schreibt nach
`XIRR` die Zellen `value.order_costs|eur` und `value.cost_ratio|pct`
ohne Farbe.

**`_position_body.html`:** in `.facts` nach der Rendite
`<div><span>Ordergebühren</span>{{ position.order_costs|eur }} € · {{
position.cost_ratio|pct }} %</div>`.

**Aufrufkette je AC:**

- AC-1, AC-4: `Orderbook.depot` und `Orderbook.position` →
  `value_position` → Template.
- AC-2: `value_depot` summiert alle Positionen, bevor `depot` die
  geschlossenen ausblendet → Summenzeile.
- AC-3: `depot_page` → `parse_view` mit Vorgabe → `depot_url` im Menü
  und in den Überschriften → `sort_positions` mit `_SORT_KEYS`.

**Tests:**

- `tests/unit/test_valuation.py`: die Position aus AC-1 hat
  `order_costs` 16,90, `order_volume` 1.450,00 und eine Quote, die mit
  `pct` 1,17 ergibt; ohne Kosten 0 und 0; `value_depot` mit einer
  offenen und einer geschlossenen Position summiert beide und teilt die
  Summen; `sort_positions` nach beiden Spalten in beiden Richtungen, eine
  geschlossene Position wird mitsortiert.
- `tests/web/test_depot_view.py`: ohne `hide` fehlen beide
  Überschriften; `hide=` zeigt sie; das Menü mit allen Haken führt zu
  `/?hide=` und ohne die beiden zu `/`; `hide=gain` zeigt die neuen
  Spalten; `sort=cost_ratio` sortiert.
- `tests/web/test_depot.py`: mit `hide=` zeigen Position, geschlossene
  Position und Summenzeile die Werte aus AC-1 und AC-2.
- `tests/web/test_position.py`: „Ordergebühren“ mit 16,90 € · 1,17 %.

## Risks and triggers

- **Alte Lesezeichen:** Eines mit `hide=…` zeigt die neuen Spalten. Das
  ist gewollt: Die Adresse sagt, was ausgeblendet ist, und die neuen
  Spalten nennt sie nicht.
- **Tests mit fester Spaltenzahl:** Bestehende Tests, die alle
  Überschriften oder `hide`-Werte aufzählen, ändern sich; der Lauf passt
  sie an und behält ihre Absicht.
- Keine neue Abhängigkeit, kein Security-Pfad, kein Schema.

## Decisions

- Depottabelle und Positionsseite, Käufe und Verkäufe, beide Spalten
  ohne gewählte Ansicht ausgeblendet (Produktinhaber, 2026-12-22).
- Die Quote der Summe aus den Summen, nicht als Mittel der Quoten, wie
  `gain_pct` (ADR-0005).
