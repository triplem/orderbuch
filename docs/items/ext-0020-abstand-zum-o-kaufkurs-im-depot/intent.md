---
schema: synapse/v1
type: intent
id: 'ext-0020'
title: 'Abstand zum Ø-Kaufkurs im Depot'
description: 'Die Depottabelle bekommt die sortier- und ausblendbare Spalte „Abstand zum Ø-Kaufkurs (%)“, und eine offene Position, deren Kurs unter dem Ø-Kaufkurs liegt, trägt am Namen die Marke „unter Ø-Kaufkurs“.'
profile: full
created: '2026-12-19T22:59:52+01:00'
blast_radius: {files: 7, directories: 4, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-19T22:59:52+01:00'
sources:
- id: request-2026-12-19
  resource: Wunsch des Produktinhabers am 2026-12-19 nach Hinweisen, welche Papiere man nachkaufen könnte
  title: Nachkauf-Hinweise
- id: wireframe
  resource: docs/items/ext-0020-abstand-zum-o-kaufkurs-im-depot/wireframe.html
  title: Wireframe ext-0020
---

## Goal

Ich als Anleger sehe in der Depotübersicht je offener Position, wie weit
der aktuelle Kurs über oder unter meinem Ø-Kaufkurs liegt, und erkenne
an einer Marke auf einen Blick, welche Papiere gerade unter meinem
Ø-Kaufkurs stehen. Ich kann nach diesem Abstand sortieren.

## Value

Der Produktinhaber möchte Hinweise, wo ein Nachkauf in Frage kommt. Das
Orderbuch gibt dazu keinen Rat; es zeigt eine Tatsache: wo der Kurs
heute unter dem Preis liegt, zu dem im Schnitt gekauft wurde
(Produktinhaber, 2026-12-19). Die Depotseite ist die Seite, die der
Produktinhaber am häufigsten sieht, darum steht der Hinweis dort.
Zielgewichte und eigene Schwellen bleiben für später.

## Acceptance criteria

Die Beispiele sind erfunden. Der Abstand ist (Kurs − Ø-Kaufkurs) /
Ø-Kaufkurs, in Prozent mit zwei Nachkommastellen gerundet wie die
übrigen Prozentspalten (ADR-0005), ohne Zeichen %, das in der
Überschrift steht.
Die Spalte steht hinter „Gewinn (%)“ und ist ohne gewählte Ansicht
sichtbar; das Wireframe `wireframe.html` zeigt die Tabelle.

(agent's choice, to confirm: Q1)

**AC-1** Given eine offene Position mit Ø-Kaufkurs 16,40 € und aktuellem
Kurs 15,06 €, when ich die Depotübersicht öffne, then zeigt die Spalte
„Abstand zum Ø-Kaufkurs (%)“ −8,17 in der Farbe für Verlust, und neben
dem Namen steht die Marke „unter Ø-Kaufkurs“.

**AC-2** Given eine offene Position mit Ø-Kaufkurs 16,40 € und aktuellem
Kurs 19,42 €, when ich die Depotübersicht öffne, then zeigt die Spalte
18,41 in der Farbe für Gewinn und keine Marke; liegt der Kurs genau
auf dem Ø-Kaufkurs, zeigt sie 0,00 ohne Farbe und keine Marke.

**AC-3** Given eine geschlossene Position ist eingeblendet, when ich die
Depotübersicht öffne, then zeigt die Spalte bei ihr „–“ und keine Marke,
und in der Summenzeile bleibt die Spalte leer.

**AC-4** Given mehrere Positionen, when ich auf die Überschrift
„Abstand zum Ø-Kaufkurs (%)“ klicke, then sind die Zeilen aufsteigend
nach dem Abstand sortiert, und ein zweiter Klick kehrt die Reihenfolge
um, wie bei den übrigen Spalten.

**AC-5** Given die Spalte ist sichtbar, when ich sie im Menü „Spalten“
abwähle und übernehme, then verschwindet sie aus der Tabelle, die
Adresse hält das wie bei den übrigen Spalten fest, und die Marke am
Namen bleibt.

## Out of scope

- Zielgewichte je Papier und die Abweichung davon.
- Eigene Schwellen, etwa ein Abstand zum 52-Wochen-Hoch.
- Die Kennzahl auf der Positionsseite und in der Auswertung.
- Jede Empfehlung, ob oder wie viel nachgekauft werden soll.

## Blast radius

- **Dateien** (etwa 7 in 4 Verzeichnissen): `domain/model.py` (neue
  Spalte in `DepotColumn`), `domain/valuation.py` (Abstand je Position
  und Sortierschlüssel), `adapters/web/templates/_depot_table.html`
  (Überschrift, Zelle, Marke), `templates/base.html` (Farbe der
  Marke), Tests in `tests/unit/test_valuation.py`
  und unter `tests/web/`.
- **Schnittstellen und Schemata:** keine; der Abstand wird aus Kurs und
  Ø-Kaufkurs gerechnet, gespeichert wird nichts.
- **Abhängige Module:** `application/orderbook.py` und
  `adapters/web/app.py` nutzen `DepotColumn` für Sortierung und Spalten
  und übernehmen die neue Spalte ohne eigene Änderung.
- **Komplexität:** low, etwa 150 Zeilen mit Tests. Personenbezogene
  Daten behandelt das Item nicht.
- **Profil:** voll, weil das Item vier Verzeichnisse berührt und das
  kleine Profil drei erlaubt; ein Increment (Produktinhaber,
  2026-12-19).
