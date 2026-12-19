---
schema: synapse/v1
type: intent
id: 'ext-0017'
title: 'Ø-Kaufkurs ohne Kosten neben dem Einstand'
description: 'Die Positionsseite zeigt neben dem Ø-Einstandskurs mit Kosten den Ø-Kaufkurs ohne Kosten der offenen Stück, und das Kursdiagramm zieht beide als waagerechte Linien.'
profile: full
created: '2026-12-19T12:20:17+01:00'
blast_radius: {files: 7, directories: 6, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-19T12:20:17+01:00'
sources:
- id: question-2026-12-19
  resource: Frage des Produktinhabers am 2026-12-19, warum ein Kauf zu 16,40 € einen Einstand von 28,80 € hat
  title: Einstand mit Kosten bei kleinen Käufen
---

## Goal

Ich als Anleger sehe auf der Seite einer Position neben dem
Ø-Einstandskurs, der die Kaufkosten enthält, auch den Ø-Kaufkurs ohne
Kosten. Im Kursdiagramm stehen beide als waagerechte Linien, sodass ich
sehe, ab welchem Kurs das Wertpapier selbst und ab welchem die Position
mit Kosten im Plus ist.

## Value

Bei kleinen Käufen fallen die festen Kosten der Bank stark ins Gewicht.
Ein Anteil zu 16,40 € mit 12,40 € Kosten hat einen Einstand von 28,80 €
und zeigt deutlichen Verlust, obwohl der Kurs seit dem Kauf gestiegen
ist. Der Produktinhaber fragte am 2026-12-19 danach und möchte beides
sehen (Produktinhaber, 2026-12-19).

## Acceptance criteria

**AC-1** Given eine offene Position mit einem Kauf von 1 Stück zu
16,40 € und 12,40 € Kosten, when ich ihre Seite öffne, then steht neben
„Ø-Einstandskurs 28,80 €“ die Kennzahl „Ø-Kaufkurs 16,40 €“: der nach
Stück gewichtete Kaufkurs der offenen Stück ohne Kosten.

**AC-2** Given eine Position mit 10 Stück zu 100,00 € und danach 10 Stück
zu 120,00 €, von denen 15 verkauft sind, when ich ihre Seite öffne, then
rechnet „Ø-Kaufkurs“ wie der Einstand nach FIFO nur mit den 5 offenen
Stück und zeigt 120,00 €.

**AC-3** Given eine offene Position, when ich ihr Kursdiagramm ansehe,
then zeigt es über die ganze Breite zwei waagerechte Linien „Ø-Kaufkurs“
und „Ø-Einstandskurs“. Legende und Tooltip benennen sie mit ihrem Wert;
sie sind voneinander, von der Kurslinie und von den Kauf- und
Verkaufsmarken unterscheidbar und folgen dem hellen und dem dunklen
Theme (ext-0016).

**AC-4** Given eine geschlossene Position, when ich ihre Seite öffne,
then zeigt „Ø-Kaufkurs“ „–“ wie „Ø-Einstandskurs“, und das Kursdiagramm
hat keine der beiden Linien.

## Out of scope

- Eine Spalte „Ø-Kaufkurs“ in der Depot-Tabelle.
- Linien in den Diagrammen der Auswertung.
- Jede Änderung, wie Einstand, Gewinn und Rendite gerechnet werden; sie
  enthalten die Kosten weiter.

(Produktinhaber, 2026-12-19)

## Blast radius

- **Dateien** (7 in 6 Verzeichnissen): `domain/valuation.py`
  (Ø-Kaufkurs an der Bewertung der Position), `adapters/web/app.py`
  (beide Werte in den Daten des Kursdiagramms),
  `templates/_position_body.html` (Kennzahl), `static/charts.js` (zwei
  Linien), Tests unter `tests/unit/` und `tests/web/`.
- **Schnittstellen und Schemata:** keine; die Datendatei bleibt, die
  Werte werden aus den gespeicherten Orders gerechnet.
- **Komplexität:** low, etwa 250 Zeilen mit Tests. Personenbezogene
  Daten behandelt das Item nicht.
- **Profil:** voll, weil das Item mehr als die drei Verzeichnisse des
  kleinen Profils berührt (Produktinhaber, 2026-12-19).
