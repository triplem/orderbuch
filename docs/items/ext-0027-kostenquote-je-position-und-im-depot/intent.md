---
schema: synapse/v1
type: intent
id: 'ext-0027'
title: 'Kostenquote je Position und im Depot'
description: 'Die Depottabelle bekommt die sortier- und einblendbaren Spalten „Kosten (€)“ und „Kostenquote (%)“ mit der Summe aller Ordergebühren und ihrem Anteil am Ordervolumen, ohne gewählte Ansicht ausgeblendet; die Positionsseite zeigt die Kennzahl „Ordergebühren“.'
profile: full
created: '2026-12-22T14:22:07+01:00'
blast_radius: {files: 7, directories: 5, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-22T14:22:07+01:00'
sources:
- id: request-2026-12-22
  resource: Wunsch des Produktinhabers am 2026-12-22 nach Funktionen aus der Auswertung des Depots, als zweites die Kostenquote
  title: Kostenquote
- id: wireframe
  resource: docs/items/ext-0027-kostenquote-je-position-und-im-depot/wireframe.html
  title: Wireframe ext-0027
---

## Goal

Ich als Anleger sehe je Position und für das ganze Depot, wie viel ich
an Ordergebühren gezahlt habe und welchen Anteil das am Volumen meiner
Orders ausmacht, und kann die Positionen danach sortieren.

## Value

Die Auswertung am 2026-12-22 zeigte Kosten von 0,84 % des
Kaufvolumens im Ganzen, aber einzelne Positionen, bei denen die Gebühr
den Kursgewinn auffraß. ext-0026 warnt vor einer teuren Order beim
Erfassen; diese Kennzahl zeigt, was schon gezahlt ist und wo
(Produktinhaber, 2026-12-22).

## Acceptance criteria

Die Beispiele sind erfunden. Die Kosten sind die Summe der Kosten aller
Käufe und Verkäufe einer Position; das Ordervolumen ist die Summe von
Stück × Kurs derselben Orders; die Kostenquote ist Kosten /
Ordervolumen, in Prozent mit zwei Nachkommastellen gerundet wie die
übrigen Prozentspalten (ADR-0005). Beide Spalten stehen hinter
„Rendite p. a.“ und sind ohne gewählte Ansicht ausgeblendet
(Produktinhaber, 2026-12-22). Das Wireframe `wireframe.html` zeigt Tabelle
und Positionsseite.

**AC-1** Given eine Position mit Kauf 10 × 50,00 € (Kosten 5,00 €),
Kauf 10 × 60,00 € (Kosten 7,00 €) und Verkauf 5 × 70,00 € (Kosten
4,90 €), when ich die Spalten „Kosten (€)“ und „Kostenquote (%)“ im
Menü „Spalten“ einblende, then zeigen sie 16,90 und 1,17
(16,90 / 1.450,00), und die Positionsseite zeigt „Ordergebühren
16,90 € · 1,17 %“.

**AC-2** Given mehrere Positionen, darunter eine geschlossene, when ich
die Spalten einblende, then zeigt die Summenzeile die Kosten aller
Orders aller Positionen und ihren Anteil am Volumen aller dieser Orders,
die geschlossene eingeschlossen, auch wenn geschlossene Positionen
ausgeblendet sind; eine eingeblendete geschlossene Position zeigt ihre
Kosten und Quote.

**AC-3** Given die Depotübersicht ohne gewählte Ansicht, when ich sie
öffne, then fehlen beide Spalten; when ich sie einblende, then hält die
Adresse das fest, und ein Klick auf ihre Überschrift sortiert nach
ihnen wie bei den übrigen Spalten.

**AC-4** Given eine Position, deren Orders keine Kosten haben, when ich
die Spalten einblende, then zeigen sie 0,00 und 0,00.

## Out of scope

- Dividenden, Depot- und Kontogebühren und Steuern.
- Laufende Kosten der Fonds (TER).
- Die Kennzahl in der Auswertung.
- Ein Hinweis auf teure Positionen; ext-0026 warnt beim Erfassen.

## Blast radius

Etwa sieben Dateien in fünf Verzeichnissen:

- `src/orderbuch/domain/model.py`: zwei neue Spalten in `DepotColumn`;
- `src/orderbuch/domain/valuation.py`: Kosten, Ordervolumen und Quote in
  `PositionValue` und `DepotValue`, Sortierschlüssel;
- `src/orderbuch/adapters/web/app.py`: die Spalten ohne gewählte Ansicht
  ausgeblendet;
- `src/orderbuch/adapters/web/templates/_depot_table.html` und
  `_position_body.html`;
- Tests unter `tests/unit/` und `tests/web/`.

Keine Schnittstelle nach außen und kein Schema ändern sich; die
Komplexität ist niedrig.
