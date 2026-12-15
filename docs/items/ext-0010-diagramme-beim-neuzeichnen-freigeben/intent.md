---
schema: synapse/v1
type: intent
id: 'ext-0010'
title: 'Diagramme beim Neuzeichnen freigeben'
description: 'Bevor htmx einen Seitenteil mit Diagramm ersetzt, gibt charts.js dessen ECharts-Instanzen frei, damit jede Aktualisierung der Positionsseite keinen Speicher mehr verliert; dazu eine Regel für Agenten, den Build am Tip vor dem Bericht zu zitieren.'
profile: small
created: '2026-12-15T07:58:53+01:00'
blast_radius: {files: 2, directories: 2, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-15T08:05:00+01:00'
sources:
- id: run-ext-0008-inc-3
  resource: .synapse/runs/ext-0008-inc-3-20261214T1937Z-4d0a.json
  title: Lauf ext-0008 INC-3, Abschnitt „Not verified“
- id: run-ext-0004-inc-2
  resource: ext-0004 INC-2, erster Lauf (gelöscht)
  title: Lauf meldete grünen Build, ruff I001 scheiterte am Tip
paths:
- src/orderbuch/adapters/web/static/charts.js
- tests/web/**
---

## Goal

Ich als Anleger kann auf der Positionsseite beliebig oft Kurse erfassen
und Orders löschen, ohne dass der Browser mit jeder Aktualisierung mehr
Speicher hält. Bevor htmx einen Seitenteil ersetzt, gibt `charts.js` die
ECharts-Instanzen darin frei.

## Value

Seit ext-0008 INC-3 ersetzt htmx nach jedem Kurs und jeder gelöschten
Order den Körper der Positionsseite samt Diagramm. Das neue Element hat
keine Instanz, also legt `chartOn` eine neue an; die alte hängt am
entfernten Element und bleibt in ECharts registriert. Der Lauf von
INC-3 hat das selbst gemeldet, und der Produktinhaber wollte es in einem
eigenen Fix-Item beheben (Produktinhaber, 2026-12-14).

## Acceptance criteria

**AC-1** Given die Positionsseite mit Kursverlauf, when htmx ihren Körper
nach einem neuen Kurs ersetzt, then ruft `charts.js` vor dem Tausch
`echarts.dispose` für jedes Element mit der Klasse `chart` im Ziel des
Tauschs auf, und danach zeichnet es das Diagramm neu wie bisher.

**AC-2** Given ein Tausch durch htmx, dessen Ziel kein Diagramm enthält,
when er stattfindet, then gibt `charts.js` nichts frei und meldet keinen
Fehler.

**AC-3** Given ein Formular mit htmx auf der Positionsseite, when htmx die
Antwort nicht einsetzt, weil sie 204 oder ein Fehler wie 404 ist
(`event.detail.shouldSwap` ist `false`), then gibt `charts.js` nichts
frei, und das Diagramm bleibt sichtbar. htmx 2.0.4 löst
`htmx:beforeSwap` auch in diesem Fall aus (Review des ersten Laufs,
Produktinhaber, 2026-12-15).

## Out of scope

- Änderungen an Aussehen, Daten oder Hinweistexten der Diagramme.
- Ein Browser im Build, npm-Pakete oder eine `package.json`; Node dient
  nur als Laufzeit für den einen Test (ADR-0007 bleibt: kein npm, kein
  Bundler).
- Tests der übrigen Diagrammfunktionen von `charts.js`.

## Blast radius

- **Dateien** (2 in 2 Verzeichnissen):
  `src/orderbuch/adapters/web/static/charts.js` und unter `tests/web/`
  ein neues `test_charts_script.py`.
- **Schnittstellen und Schemata:** keine.
- **Komplexität:** low. Personenbezogene Daten behandelt das Item nicht.

Die Regel für Agenten (siehe Approach) steht in `CLAUDE.md` und kommt
mit diesem Planungs-Branch, nicht mit dem Increment. `CLAUDE.md` ist
ein Sicherheitspfad.

## Approach

`charts.js` hört zusätzlich auf `htmx:beforeSwap`. Nur wenn `event.detail.shouldSwap` wahr ist, sucht der Handler im
Ziel des Tauschs (`event.detail.target`) das Element selbst und alle
Nachfahren mit der Klasse `chart` und ruft für jedes mit Instanz
`echarts.dispose` auf. Der bestehende Handler für `htmx:afterSwap`
zeichnet danach neu.

Der Test startet `charts.js` aus pytest mit `node` und nachgebauten
Objekten für `echarts`, `document` und die Ereignisse von htmx. Er löst
`htmx:beforeSwap` mit einem Ziel aus, das ein Diagramm enthält, und eins
ohne, und prüft, welche Elemente `echarts.dispose` bekommen. So prüft er
das Verhalten statt des Quelltexts (Produktinhaber, 2026-12-15). Fehlt
`node`, scheitert der Test, statt übersprungen zu werden, damit der
Build nie grün ist, ohne `charts.js` geprüft zu haben (Produktinhaber,
2026-12-15). Im Browser prüft der Produktinhaber von Hand.

Aus der Retro der Läufe: Der erste Lauf von ext-0004 INC-2 meldete einen
grünen Build, obwohl ruff am Tip scheiterte. `CLAUDE.md` bekommt
deshalb die Regel, `uv run poe check` direkt vor dem Bericht am Tip zu
starten und dessen letzte Zeilen im Bericht zu zitieren
(Produktinhaber, 2026-12-15).

## Steps

1. Test-Commit: `tests/web/test_charts_script.py` führt `charts.js` in
   Node aus und prüft AC-1 bis AC-3; der Build scheitert, weil noch
   nichts freigegeben wird.
2. Code-Commit: Handler in `charts.js`, mit `Fixes: ext-0008 INC-3`.
