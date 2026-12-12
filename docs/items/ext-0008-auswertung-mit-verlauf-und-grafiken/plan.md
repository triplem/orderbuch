---
schema: synapse/v1
type: plan
id: 'ext-0008'
title: 'Auswertung mit Verlauf und Grafiken'
description: 'Drei Increments nach Verhalten: Auswertung mit ECharts und Verlauf, Aufteilung und Gewinn je Position, Kursgrafik der Position.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-12T12:00:00+01:00'
sources:
- id: spec
  resource: docs/items/ext-0008-auswertung-mit-verlauf-und-grafiken/spec.md
  title: Spec ext-0008
- id: wireframe
  resource: docs/items/ext-0008-auswertung-mit-verlauf-und-grafiken/wireframe.html
  title: Wireframe ext-0008
- id: adr-0007
  resource: docs/adr/0007-browser-libraries-as-files-under-static.md
  title: ADR-0007
increments:
- id: INC-1
  title: Auswertung mit Verlauf
  covers: [AC-1, AC-2, AC-6, AC-7, AC-8]
  lines: 500
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/*.py
  - src/orderbuch/adapters/web/templates/**
  - src/orderbuch/adapters/web/static/**
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
- id: INC-2
  title: Aufteilung und Gewinn je Position
  covers: [AC-3, AC-4]
  lines: 300
  paths:
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/templates/**
  - src/orderbuch/adapters/web/static/charts.js
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
- id: INC-3
  title: Kursgrafik der Position
  covers: [AC-5]
  lines: 300
  paths:
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/*.py
  - src/orderbuch/adapters/web/templates/**
  - src/orderbuch/adapters/web/static/charts.js
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
---

## Increments

Alle Increments setzen voraus, dass ext-0002 bis ext-0007 vollständig auf
`main` liegen; die Regel `plan` von synapse erzwingt das. Die Zahlen der
Beispiele stehen in den Akzeptanzkriterien des Intents. Der Build ist
`uv run poe check`.

### INC-1

**Auswertung mit Verlauf** (AC-1, AC-2, AC-6, AC-7, AC-8).

**Tests zuerst.**

- `tests/unit/test_history.py`: `month_ends` vom 01.02.2025 bis
  01.03.2026, über einen Jahreswechsel und den 29.02.2028;
  `depot_history` mit dem Welt-ETF ergibt die vier Punkte aus AC-1; ein
  Kurs vom 15.01.2026 zählt am 31.12.2025 noch nicht (AC-2).
- `tests/unit/test_valuation.py`: `current_price` mit `as_of` vor, an und
  nach einem manuellen Kurs.
- `tests/web/test_analysis.py`: Menüpunkt „Auswertung“; `chart-data`
  enthält den Verlauf aus AC-1; ohne Orders „Noch keine Orders erfasst.“
  und kein `chart-data` (AC-6); keine Seite der Anwendung bindet
  `http://` oder `https://` ein, und die Prüfsummen in
  `static/README.md` stimmen mit den Dateien (AC-7).

Sie scheitern, weil `history.py`, `as_of`, die Route und die Dateien
fehlen.

**Code.** `domain/history.py`; `current_price(as_of)`;
`Orderbook.analysis` mit dem Verlauf; Route `/analysis`;
`analysis.html`; Menüpunkt; `static/echarts.min.js`, `static/charts.js`
mit der Linie und dem Hinweis im deutschen Format; `static/README.md`
mit htmx und ECharts.

**Verifikation.** Build grün; im Browser ohne Netz die Auswertung öffnen,
die Linie und den Hinweis (AC-8) prüfen.

### INC-2

**Aufteilung und Gewinn je Position** (AC-3, AC-4).

**Tests zuerst.**

- `tests/unit/test_valuation.py`: `allocation` nach Wertpapier und nach
  Art mit 69,77 % und 30,23 %, ohne die Alt-Aktie; Summe der Prozente
  100,00.
- `tests/web/test_analysis.py`: `chart-data` enthält beide Ringe und die
  Balken mit 476,60, 50,00 und −100,00 in dieser Reihenfolge.

Sie scheitern, weil `allocation` und die Reihen fehlen.

**Code.** `Share`, `allocation`; `Analysis` mit Ringen und Balken;
Grafiken in `charts.js` und `analysis.html`.

**Verifikation.** Build grün; im Browser Ringe und Balken mit Hinweis
prüfen.

### INC-3

**Kursgrafik der Position** (AC-5).

**Tests zuerst.**

- `tests/unit/test_valuation.py`: `price_series` des Welt-ETF mit vier
  Kursen und ihrer Herkunft; `trade_marks` mit zwei Käufen und einem
  Verkauf.
- `tests/web/test_position.py`: die Positionsseite enthält `chart-data`
  mit Kursen und Markierungen und lädt `charts.js`.

Sie scheitern, weil `price_series`, `trade_marks` und die Grafik fehlen.

**Code.** `price_series`, `trade_marks`; `Orderbook.position` mit den
Reihen; Grafik in `position.html` und `charts.js`.

**Verifikation.** Build grün; im Browser die Kursgrafik mit Markierungen
prüfen.

## Risks

1. **INC-1, Größe:** `echarts.min.js` hat wenige, sehr lange Zeilen; zählt
   `plan-drift` sie mit und überschreitet INC-1 dadurch 500 Zeilen, ist
   das kein Grund zu teilen.
2. **INC-1, Prüfsumme:** der Test liest `static/README.md`; ein Update
   der Datei ohne neue Prüfsumme lässt den Build scheitern, wie gewollt.
3. **Alle, Browser:** `charts.js` prüft nur die Person im Browser; jede
   Rechnung bleibt in der Domäne.
