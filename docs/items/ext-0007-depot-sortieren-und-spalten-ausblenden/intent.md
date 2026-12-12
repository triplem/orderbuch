---
schema: synapse/v1
type: intent
id: 'ext-0007'
title: 'Depot sortieren und Spalten ausblenden'
description: 'Die Depotübersicht per Klick auf die Überschriften sortieren und Spalten über ein Menü ausblenden; die Ansicht steht in der Adresse und überlebt Neuladen und Lesezeichen.'
profile: full
created: '2026-12-12T11:15:37+01:00'
blast_radius: {files: 8, directories: 6, interfaces: ['Parameter sort, dir und hide an GET / (nur 127.0.0.1)'], schemas: [], complexity: low}
generated:
  by: 'human/triplem'
  at: '2026-12-12T11:15:37+01:00'
sources: []
---

## Goal

Ich als Anleger sortiere die Depotübersicht mit einem Klick auf eine
Spaltenüberschrift auf- oder absteigend und blende Spalten über ein Menü
„Spalten“ aus und wieder ein. Die Ansicht steht in der Adresse der Seite,
sodass ein Lesezeichen oder Neuladen sie erhält (US-10).

## Value

Mit Verkauf, Dividenden und XIRR hat die Depotübersicht zwölf Spalten. Erst
mit Sortieren sehe ich schnell die besten und schlechtesten Positionen,
und mit Ausblenden bleibt die Tabelle lesbar. Das Item kommt nach XIRR
(ext-0006), weil es alle Spalten kennen muss (Produktinhaber,
2026-12-12).

## Acceptance criteria

Die Beispiele rechnen mit der Depotübersicht am Ende von ext-0006:
Beispiel-Aktie mit Gewinn −10,00 % und Rendite p. a. „–“, Welt-ETF mit
8,15 % und 59,11 %, dazu „Alt-Aktie“, geschlossen, mit realisiertem
Gewinn 50,00 €.

**AC-1** Given die Depotübersicht, when ich auf „Gewinn (%)“ klicke, then
stehen die Positionen aufsteigend (Beispiel-Aktie, dann Welt-ETF), und
die Überschrift zeigt „▲“; klicke ich noch einmal, stehen sie absteigend
mit „▼“.

**AC-2** Given die Depotübersicht, when ich nach „Rendite p. a. (%)“
sortiere, then stehen Positionen mit „–“ in beiden Richtungen am Ende.

**AC-3** Given eine sortierte Depotübersicht, when ich sie ansehe, then
steht die Summenzeile unten, und ihre Werte sind dieselben wie
unsortiert.

**AC-4** Given die Depotübersicht, when ich im Menü „Spalten“ die Haken
bei „Realisiert (€)“ und „Dividenden (€)“ entferne, then fehlen beide
Spalten in den Zeilen und in der Summenzeile; „Wertpapier“ lässt sich
nicht ausblenden. Setze ich die Haken wieder, erscheinen sie wieder.

**AC-5** Given eine nach „Gewinn (%)“ absteigend sortierte Übersicht ohne
„Realisiert (€)“ mit eingeblendeten geschlossenen Positionen, when ich
die Seite neu lade oder ihr Lesezeichen öffne, then sehe ich dieselbe
Ansicht.

**AC-6** Given die Depotübersicht ohne Angaben in der Adresse, when ich
sie öffne, then stehen die Positionen nach Name von A bis Z, ohne
Unterschied von Groß- und Kleinschreibung, und alle Spalten sind
sichtbar; unbekannte Angaben in der Adresse werden ignoriert, ohne
Fehlermeldung (Produktinhaber, 2026-12-12).

## Out of scope

- Ansicht in der Datendatei speichern.
- Filter nach Art (ETF, Aktie) oder Suche.
- Spalten umordnen oder in der Breite ändern.
- Sortieren der Listen auf der Positionsseite.

(Produktinhaber, 2026-12-12)

## Blast radius

Das Item ändert nur die Depotübersicht; Daten und Bewertung bleiben
unverändert.

- **Dateien und Verzeichnisse** (etwa 8 Dateien in 6 Verzeichnissen):
  `src/orderbuch/domain/` (Sortierung), `src/orderbuch/application/orderbook.py`,
  `src/orderbuch/adapters/web/app.py` (Parameter von `GET /`),
  das Depot-Template, Tests unter `tests/unit/` und `tests/web/`.
- **Schnittstellen:** neue Parameter `sort`, `dir` und `hide` an `GET /`,
  neben `closed` aus ext-0004; nur 127.0.0.1.
- **Schemata:** keine.
- **Abhängige Module:** keine außer der Depotübersicht.
- **Komplexität:** low (Produktinhaber, 2026-12-12).
- **Andere Repositories:** keine. Personenbezogene Daten behandelt das
  Item nicht.
- **Profil:** voll, wegen der neuen Parameter (Produktinhaber,
  2026-12-12).

Die Seite ist im Wireframe `wireframe.html` neben diesem Intent skizziert.
