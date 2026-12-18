---
schema: synapse/v1
type: plan
id: 'ext-0016'
title: 'Dunkles Theme mit Schalter'
description: 'Ein Increment: Variablen und dunkle Werte, Skript im Kopf, Knopf mit theme.js und Diagramme in den Farben des Themes.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-18T23:55:52+01:00'
sources:
- id: spec
  resource: docs/items/ext-0016-dunkles-theme-mit-schalter/spec.md
  title: Spec ext-0016
increments:
- id: INC-1
  title: Dunkles Theme mit Schalter
  covers: [AC-1, AC-2, AC-3, AC-4, AC-5, AC-6]
  lines: 760
  paths:
  - src/orderbuch/adapters/web/templates/base.html
  - src/orderbuch/adapters/web/static/theme.js
  - src/orderbuch/adapters/web/static/charts.js
  - src/orderbuch/adapters/web/static/README.md
  - tests/web/**
---

Ein Increment; es liegt schon als `synapse/ext-0016-inc-1` vor und wird
nach diesem Plan unverändert gemergt (Produktinhaber, 2026-12-18).

## Increments

### INC-1

**Dunkles Theme mit Schalter** (AC-1 bis AC-6).

- **Tests zuerst:**
  - `tests/web/test_theme.py`:
    - Node-Tests für `theme.js` mit nachgebautem `document`,
      `localStorage` und `matchMedia`: Reihenfolge Hell → Dunkel →
      System → Hell, Symbol, `title` und `aria-label`, Speichern und
      Entfernen des Schlüssels, Browser ohne Speicher, Meldung bei einem
      Wechsel des Systems nur bei der Wahl System.
    - Das Skript im Kopf steht vor dem Stylesheet und setzt die
      gespeicherte Wahl.
    - Der Knopf steht in der Navigation, `/static/theme.js` wird
      ausgeliefert.
    - Kontrast ≥ 4,5:1 für die dunklen Farben.
    - Beide dunklen Blöcke sind gleich, die hellen Werte sind die von
      heute, und jede Farbe des Stylesheets ist eine Variable.
  - `tests/web/test_charts_script.py`: Neuzeichnen bei
    `orderbuch:theme`, Farben aus den Variablen.
  - Sie scheitern, weil `theme.js`, der Knopf und die Variablen fehlen.
- **Code:** Variablen und dunkle Werte in `base.html`, Skript im Kopf,
  Knopf und Beschriftung, `theme.js`, `palette()` und `redraw` in
  `charts.js`, `theme.js` in `static/README.md`.
- **Prüfung:** `uv run poe check` scheitert am Test-Commit und ist am
  Tip grün. Von Hand im Browser: hell, dunkel, System, Umschalten, kein
  Aufblitzen beim Laden, Diagramme auf Positionsseite und Auswertung.

## Risks

- **Größe:** etwa 760 Zeilen, davon gut zwei Drittel Tests.
- **Browser:** Wie ECharts und `matchMedia` wirklich arbeiten, zeigt nur
  der Browser; der Review von Hand prüft es vor dem Merge.
