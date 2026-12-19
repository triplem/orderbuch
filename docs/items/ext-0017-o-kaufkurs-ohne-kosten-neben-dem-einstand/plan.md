---
schema: synapse/v1
type: plan
id: 'ext-0017'
title: 'Ø-Kaufkurs ohne Kosten neben dem Einstand'
description: 'Ein Increment: avg_price in der Bewertung, Kennzahl auf der Positionsseite und zwei waagerechte Linien im Kursdiagramm.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-19T12:20:17+01:00'
sources:
- id: spec
  resource: docs/items/ext-0017-o-kaufkurs-ohne-kosten-neben-dem-einstand/spec.md
  title: Spec ext-0017
- id: wireframe
  resource: docs/items/ext-0017-o-kaufkurs-ohne-kosten-neben-dem-einstand/wireframe.html
  title: Wireframe ext-0017
increments:
- id: INC-1
  title: Ø-Kaufkurs als Kennzahl und Linie
  covers: [AC-1, AC-2, AC-3, AC-4]
  lines: 300
  paths:
  - src/orderbuch/domain/valuation.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/_position_body.html
  - src/orderbuch/adapters/web/static/charts.js
  - tests/**
---

Ein Increment: Kennzahl und Linie hängen am selben Wert und sind
zusammen klein (architect, 2026-12-19: Q1).

## Increments

### INC-1

**Ø-Kaufkurs als Kennzahl und Linie** (AC-1 bis AC-4).

- **Tests zuerst:**
  - `tests/unit/test_valuation.py`:
    - 1 Stück zu 16,40 € mit 12,40 € Kosten → `avg_price` 16,40,
      `avg_cost` 28,80 (AC-1);
    - 10 zu 100,00 €, 10 zu 120,00 €, 15 verkauft → `avg_price` 120,00
      (AC-2);
    - eine geschlossene Position → `None` (AC-4).
  - `tests/web/test_position.py`:
    - „Ø-Kaufkurs 16,40 €“ steht vor „Ø-Einstandskurs 28,80 €“;
    - eine geschlossene Position zeigt „Ø-Kaufkurs – €“;
    - `chart-data` hat `avg_price` und `avg_cost`, bei einer
      geschlossenen Position `null` (AC-1, AC-3, AC-4).
  - `tests/web/test_charts_script.py`, mit Node und nachgebautem ECharts
    wie bisher:
    - zwei Reihen „Ø-Kaufkurs“ und „Ø-Einstandskurs“ mit zwei Punkten
      vom ersten bis zum letzten Tag, gestrichelt und gepunktet, in den
      Farben aus den Variablen, in der Legende genannt;
    - der Tooltip zeigt „Ø-Kaufkurs: 16,40 €“;
    - ohne Werte gibt es keine der beiden Reihen (AC-3, AC-4).
  - Sie scheitern, weil `avg_price`, die Kennzahl und die Reihen fehlen.
- **Code:** `avg_price` in `PositionValue` und `value_position`,
  Schlüssel in `_price_chart`, Kennzahl in `_position_body.html`, Reihen
  und Tooltip in `charts.js`.
- **Prüfung:** `uv run poe check` scheitert am Test-Commit und ist am
  Tip grün. Von Hand: die Seite des Wertpapiers aus der Frage vom
  2026-12-19 im hellen und im dunklen Theme ansehen.

## Risks

- **Größe:** Etwa 250 bis 300 Zeilen, gut die Hälfte Tests. Wird es
  mehr, bleibt es ein Hinweis (`plan-drift`), keine Ablehnung.
