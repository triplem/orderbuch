---
schema: synapse/v1
type: intent
id: 'ext-0023'
title: 'Zeiträume im Depotverlauf'
description: 'Der Depotverlauf auf der Depotseite und in der Auswertung bekommt die Knöpfe 1J, 5J und Alles, vorgewählt 1J; der Browser schneidet die Monatsenden zu, und die Wahl bleibt bei Theme, Sortieren und Abruf.'
profile: small
created: '2026-12-20T14:51:03+01:00'
blast_radius: {files: 6, directories: 3, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-20T14:51:03+01:00'
sources:
- id: request-2026-12-19
  resource: Wunsch des Produktinhabers am 2026-12-19 nach skalierbaren Graphen mit 1W, 1M, 3M, 1J und 5J
  title: Zeiträume der Graphen
- id: wireframe
  resource: docs/items/ext-0023-zeitraeume-im-depotverlauf/wireframe.html
  title: Wireframe ext-0023
paths:
- src/orderbuch/adapters/web/static/charts.js
- src/orderbuch/adapters/web/templates/_depot_body.html
- src/orderbuch/adapters/web/templates/analysis.html
- tests/web/**
---

## Goal

Ich als Anleger wähle beim Verlauf von Marktwert und Einstand meines
Depots, auf der Depotseite wie in der Auswertung, ob ich das letzte
Jahr, die letzten fünf Jahre oder alles sehe. Beim Laden sehe ich das
letzte Jahr.

## Value

Der Produktinhaber wünscht skalierbare Graphen. Die Wertentwicklung hat
ihre Zeiträume seit ext-0018. Beim Depotverlauf zählt für den
Produktinhaber vor allem der lange Blick; der Kursverlauf der Position
braucht keine Knöpfe (Produktinhaber, 2026-12-20).

Der Verlauf hat einen Punkt je Monatsende. Darum gibt es nur die
Zeiträume 1J, 5J und Alles; 1W, 1M, 3M und YTD hätten zu wenige Punkte,
und tägliche Punkte wollte der Produktinhaber dafür nicht
(Produktinhaber, 2026-12-20).

## Acceptance criteria

„Heute“ ist der letzte Punkt des Verlaufs, den der Server immer auf den
heutigen Tag legt. Die Beispiele sind erfunden; heute ist der
20.12.2026, und das Depot hat Orders seit 2019.

**AC-1** Given der Depotverlauf auf der Depotseite oder in der
Auswertung, when die Seite lädt, then stehen über dem Graphen die
Knöpfe „1J“, „5J“ und „Alles“, „1J“ ist gedrückt, und der Graph zeigt
die Punkte ab dem 20.12.2025, also vom 31.12.2025 bis zum 20.12.2026.

**AC-2** Given der Depotverlauf ist zu sehen, when ich „5J“ oder „Alles“
klicke, then zeigt der Graph ohne Neuladen der Seite die Punkte ab dem
20.12.2021 oder alle Punkte, und nur der geklickte Knopf ist gedrückt.

**AC-3** Given das Depot hat Orders erst seit März 2026, when „5J“ oder
„1J“ gewählt ist, then zeigt der Graph alle Punkte ab März 2026, ohne
leeren Bereich davor.

**AC-4** Given „5J“ ist gewählt, when ich das Theme wechsle, in der
Depottabelle sortiere oder „Kurse abrufen“ wähle, then zeigt der neu
gezeichnete Graph weiter 5J, und „5J“ ist gedrückt.

**AC-5** Given die Auswertung, when ich einen Knopf des Depotverlaufs
oder des Vergleichsdiagramms der Wertentwicklung klicke, then ändert
sich nur der Zeitraum dieses einen Diagramms.

## Out of scope

- Knöpfe für den Kursverlauf der Position.
- Tägliche Punkte im Depotverlauf, und die Zeiträume 1W, 1M, 3M und YTD
  dafür.
- Die Wahl über das Laden einer Seite hinaus merken; jede geladene Seite
  beginnt bei 1J.
- Änderungen am Server und an den Daten des Graphen.

## Blast radius

- **Dateien** (6 in 3 Verzeichnissen): `static/charts.js` (Zuschnitt,
  Knöpfe, Zustand), `templates/_depot_body.html` und
  `templates/analysis.html` (Knöpfe über `#history-chart`), Tests in
  `tests/web/test_charts_script.py`, `tests/web/test_depot.py` und
  `tests/web/test_analysis.py`.
- **Schnittstellen und Schemata:** keine; `chart-data` bleibt, wie es
  ist.
- **Komplexität:** low, etwa 200 Zeilen mit Tests. Personenbezogene
  Daten behandelt das Item nicht.

## Approach

**Knöpfe:** Beide Templates setzen über `#history-chart` dieselbe Gruppe
wie die Wertentwicklung:

```html
<div class="ranges" role="group" aria-label="Zeitraum des Verlaufs">
  <button type="button" data-history-range="1J" aria-pressed="true">1J</button>
  <button type="button" data-history-range="5J" aria-pressed="false">5J</button>
  <button type="button" data-history-range="all" aria-pressed="false">Alles</button>
</div>
```

Ein eigenes Attribut `data-history-range` statt `data-range` trennt
beide Gruppen. So greift der vorhandene Klick der Wertentwicklung nicht
auf diese Knöpfe und umgekehrt (AC-5). Die Klasse `ranges` gibt
dasselbe Aussehen, ohne Änderung an `base.html`.

**Zustand:** `charts.js` hält `historyRange = "1J"` als eigene
Variable des Moduls neben `range`. Ein Klick auf `[data-history-range]`
setzt sie, setzt `aria-pressed` der Gruppe und zeichnet nur
`historyChart` neu.

`render()` setzt `aria-pressed` der Knöpfe jedes Mal aus `historyRange`.
Nach „Kurse abrufen“ kommen die Knöpfe neu mit 1J vom Server, und erst
`render()` stellt sie auf die Wahl zurück (AC-4). Theme und Sortieren
behalten die Wahl ohnehin, weil die Variable bleibt.

**Zuschnitt:** `historyChart(history, colours, key)` behält bei 1J und
5J die Punkte, deren Tag am oder nach `rangeStart(today, key)` liegt.
`today` ist der Tag des letzten Punkts. Bei `all` bleiben alle Punkte.
`rangeStart` und `RANGES` gibt es schon; die Achse ist eine
Kategorieachse und beginnt darum mit dem ersten verbliebenen Punkt
(AC-3). `setOption` ersetzt Achse und Reihen mit `notMerge`, wie bei
der Wertentwicklung.

## Steps

1. **Test zuerst:**
   - `tests/web/test_charts_script.py` mit dem nachgebauten `document`
     und ECharts der vorhandenen Tests:
     - die Vorwahl 1J und der Zuschnitt ab `rangeStart` (AC-1);
     - 5J und Alles (AC-2);
     - ein junges Depot (AC-3);
     - die Wahl nach `orderbuch:theme` und nach einem Tausch, der die
       Knöpfe mit 1J neu bringt (AC-4);
     - ein Klick auf `data-history-range`, der `range` der
       Wertentwicklung nicht ändert, und umgekehrt (AC-5).
   - `tests/web/test_depot.py` und `tests/web/test_analysis.py`: Die
     Seiten haben die drei Knöpfe vor `#history-chart`, „1J“ gedrückt
     (AC-1).
2. Knöpfe in `_depot_body.html` und `analysis.html`, Zustand, Klick und
   Zuschnitt in `charts.js`.
3. `uv run poe check` ist am Tip grün. Von Hand: beide Seiten im
   Browser, Klicks, Theme, Sortieren und „Kurse abrufen“.
