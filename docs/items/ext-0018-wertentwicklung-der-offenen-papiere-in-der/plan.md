---
schema: synapse/v1
type: plan
id: 'ext-0018'
title: 'Wertentwicklung der offenen Papiere in der Auswertung'
description: 'Zwei Increments: erst die Tabelle mit YTD, Abstand zum 52-Wochen-Hoch und seit Kauf, dann das normierte Vergleichsdiagramm mit den Zeiträumen.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-19T16:34:21+01:00'
sources:
- id: spec
  resource: docs/items/ext-0018-wertentwicklung-der-offenen-papiere-in-der/spec.md
  title: Spec ext-0018
- id: wireframe
  resource: docs/items/ext-0018-wertentwicklung-der-offenen-papiere-in-der/wireframe.html
  title: Wireframe ext-0018
increments:
- id: INC-1
  title: Tabelle der Wertentwicklung
  covers: [AC-1, AC-2, AC-5]
  lines: 300
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/performance.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/analysis.html
  - tests/**
- id: INC-2
  title: Vergleichsdiagramm mit Zeiträumen
  covers: [AC-3, AC-4, AC-6]
  lines: 350
  paths:
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/analysis.html
  - src/orderbuch/adapters/web/templates/base.html
  - src/orderbuch/adapters/web/static/charts.js
  - tests/**
---

Zwei Increments nach Verhalten (Produktinhaber, 2026-12-19).

## Increments

### INC-1

**Tabelle der Wertentwicklung** (AC-1, AC-2, AC-5).

- **Tests zuerst:**
  - `tests/unit/test_performance.py`:
    - das Beispiel aus AC-1 ergibt YTD 0,10, Abstand −0,12 und seit Kauf
      0,10;
    - ohne Kurs am oder vor dem 31.12. des Vorjahres ist YTD `None`;
    - ein Kurs vor 52 Wochen zählt nicht zum Hoch, der letzte Kurs
      zählt immer.
  - `tests/unit/test_orderbook.py` (oder die Datei, die `analysis`
    heute prüft): `Analysis.performance` hat nur die offenen Positionen,
    nach Name sortiert.
  - `tests/web/test_analysis.py`:
    - die Zeile aus AC-1 mit den Klassen `pos` und `neg`;
    - „–“ und der Hinweis aus AC-2;
    - „Keine offenen Positionen.“, wenn alle Positionen geschlossen sind
      (AC-5).
  - Sie scheitern, weil `domain/performance.py` und der Abschnitt
    fehlen.
- **Code:** `Performance`, `performance`, `Analysis.performance`, die
  Rechnung in `Orderbook.analysis`, der Abschnitt mit Tabelle und Hinweis
  in `analysis.html`.
- **Prüfung:** `uv run poe check` scheitert am Test-Commit und ist am
  Tip grün. Von Hand: die Auswertung mit der echten Datendatei; YTD steht
  bei allen Papieren mit Kursen seit dem 19.12.2025.

### INC-2

**Vergleichsdiagramm mit Zeiträumen** (AC-3, AC-4, AC-6).

- **Tests zuerst:**
  - `tests/web/test_charts_script.py`, mit Node und nachgebautem ECharts:
    - `rangeStart` für alle sechs Knöpfe, auch die Monatsenden und
      Schaltjahre aus der Spec;
    - `normalize` mit Basis vor dem Beginn und ohne sie (AC-4);
    - das Diagramm hat je Papier eine Reihe, die bei 100 beginnt;
    - ein Klick auf 3M zeichnet mit dem neuen Beginn und setzt
      `aria-pressed`;
    - `orderbuch:theme` behält den Zeitraum (AC-6);
    - der Tooltip nennt Datum, Name und Prozent.
  - `tests/web/test_analysis.py`: die sechs Knöpfe mit 1J vorgewählt,
    `chart-data` mit `performance.today` und den Reihen, der Hinweis aus
    AC-4.
  - Sie scheitern, weil Knöpfe, Daten und Diagramm fehlen.
- **Code:** Daten in `app.py`, Knöpfe, Container und Hinweis in
  `analysis.html`, der Stil `.ranges` in `base.html`,
  `rangeStart`, `normalize`, `performanceChart` und die Klicks in
  `charts.js`.
- **Prüfung:** `uv run poe check` scheitert am Test-Commit und ist am
  Tip grün. Von Hand im Browser: die Zeiträume durchklicken und das Theme
  wechseln.

## Risks

- **INC-1, Analysis:** `Analysis` bekommt ein Feld am Ende mit Vorgabe,
  damit bestehende Aufrufe bleiben.
- **INC-2, Monatsrechnung:** siehe Spec; die Tests decken die Ränder ab.
