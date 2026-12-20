---
schema: synapse/v1
type: intent
id: 'ext-0022'
title: 'Depotverlauf auf der Depotseite'
description: 'Die Depotübersicht zeigt über der Tabelle den Verlauf von Marktwert und Einstand je Monatsende aus der Auswertung; er zeichnet nach „Kurse abrufen“ neu und bleibt beim Sortieren stehen.'
profile: small
created: '2026-12-20T13:40:37+01:00'
blast_radius: {files: 6, directories: 3, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-20T13:40:37+01:00'
sources:
- id: request-2026-12-19
  resource: Wunsch des Produktinhabers am 2026-12-19 nach einem Graphen für das komplette Depot
  title: Depot-Graph
- id: wireframe
  resource: docs/items/ext-0022-depotverlauf-auf-der-depotseite/wireframe.html
  title: Wireframe ext-0022
paths:
- src/orderbuch/adapters/web/app.py
- src/orderbuch/adapters/web/templates/depot.html
- src/orderbuch/adapters/web/templates/_depot_body.html
- tests/web/**
---

## Goal

Ich als Anleger sehe auf der Depotübersicht, ohne in die Auswertung zu
wechseln, wie sich Marktwert und Einstand meines ganzen Depots über die
Zeit entwickelt haben. Nach „Kurse abrufen“ zeigt der Graph den neuen
Stand.

## Value

Die Depotübersicht ist die Seite, die der Produktinhaber am häufigsten
öffnet. Den Verlauf gibt es bisher nur in der Auswertung. Dem
Produktinhaber fehlt er vor allem auf der Depotseite; tägliche Werte,
Zeiträume und eine Gewinnlinie braucht es dafür nicht
(Produktinhaber, 2026-12-20).

## Acceptance criteria

**AC-1** Given Orders sind erfasst, when ich die Depotübersicht öffne,
then steht zwischen „Kurse abrufen“ und der Tabelle der Abschnitt
„Verlauf“ mit Marktwert und Einstand je Monatsende und heute, mit
denselben Werten wie der Verlauf der Auswertung.

**AC-2** Given die Depotübersicht ist offen, when „Kurse abrufen“ einen
neuen Kurs speichert, then zeigt der Punkt von heute ohne Neuladen der
Seite den Marktwert mit dem neuen Kurs.

**AC-3** Given die Depotübersicht ist offen, when ich sortiere, Spalten
wähle oder geschlossene Positionen einblende, then bleibt der Graph
stehen, und es entsteht kein zweiter.

**AC-4** Given es ist noch kein Kauf erfasst, when ich die Depotübersicht
öffne, then steht dort wie bisher „Noch keine Käufe erfasst.“ ohne
Graph.

## Out of scope

- Tägliche Punkte statt Monatsenden.
- Zeitraum-Knöpfe für diesen Graphen (eigenes Item).
- Eine Linie für den Gewinn.
- Änderungen am Verlauf der Auswertung und an `charts.js`.

## Blast radius

- **Dateien** (6 in 3 Verzeichnissen): `adapters/web/app.py` (Daten
  des Graphen im Kontext der Depotseite und der Antwort auf den Abruf),
  `templates/depot.html` (ECharts und `charts.js` laden),
  `templates/_depot_body.html` (Abschnitt und Daten), Tests in
  `tests/web/test_depot.py`, `tests/web/test_fetch.py` und
  `tests/web/test_depot_view.py`.
- **Schnittstellen und Schemata:** keine; die Depotseite liest den
  Verlauf aus `Orderbook.analysis()`, die es schon gibt.
- **Komplexität:** low, etwa 150 Zeilen mit Tests. Personenbezogene
  Daten behandelt das Item nicht.

## Approach

**Wo:**
- `_depot_response` in `app.py` legt `chart_data = {"history": [...]}`
  in den Kontext. Die Punkte haben dieselbe Form wie in `analysis_page`
  und kommen aus `orderbook.analysis().history`. Ohne Analyse ist der
  Wert `None`.
- `_depot_body.html` zeigt über dem `include` der Tabelle:
  - `<h2>Verlauf</h2>`;
  - `<div id="history-chart" class="chart" role="img" aria-label="Marktwert und Einstand des Depots je Monatsende">`;
  - das `<script type="application/json" id="chart-data">`.
- `depot.html` lädt `/static/echarts.min.js` und `/static/charts.js` wie
  `analysis.html`.

**Warum so:**
- `charts.js` zeichnet schon jedes `#history-chart` aus `chart-data`,
  also braucht es keinen neuen Code im Browser.
- Der Abruf tauscht `#depot-body` aus. Damit kommen Graph und Daten neu,
  `htmx:beforeSwap` gibt den alten Graphen frei, und `htmx:afterSwap`
  zeichnet neu (AC-2).
- Sortieren und Spalten tauschen nur `#depot-table`. Der Graph steht
  außerhalb davon und bleibt (AC-3).

**Abwägung:**
- `analysis()` rechnet mehr als den Verlauf, auch Aufteilung und
  Wertentwicklung. Für ein Depot mit einer Handvoll Papiere ist das
  ohne Belang.
- Eine eigene Methode `Orderbook.history()` hätte `application/`
  berührt und das volle Profil verlangt (Produktinhaber, 2026-12-20).

**Prüfung:** `charts.js` und das Neuzeichnen beim Tausch sind schon in
`tests/web/test_charts_script.py` getestet. Die neuen Tests prüfen die
HTML-Antworten.

## Steps

1. **Test zuerst:**
   - `tests/web/test_depot.py`: Die Depotseite mit Orders hat
     `#history-chart` vor der Tabelle, `chart-data` mit denselben
     Punkten wie `/analysis`, und lädt `echarts.min.js` und
     `charts.js`. Ohne Käufe fehlen Graph und Daten (AC-1, AC-4).
   - `tests/web/test_fetch.py`: Die Antwort auf `/prices/fetch` enthält
     `#history-chart` und `chart-data`; der Punkt von heute rechnet mit
     dem neuen Kurs (AC-2).
   - `tests/web/test_depot_view.py`: Die Antwort auf das Sortieren und
     auf das Menü „Spalten“ enthält weder `#history-chart` noch
     `chart-data` (AC-3).
2. `chart_data` in `_depot_response`, Abschnitt und Daten in
   `_depot_body.html`, die Skripte in `depot.html`.
3. `uv run poe check` ist am Tip grün. Von Hand: die Depotseite im
   Browser, „Kurse abrufen“, Sortieren und der Wechsel des Themes.
