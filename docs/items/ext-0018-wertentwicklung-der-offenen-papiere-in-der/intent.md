---
schema: synapse/v1
type: intent
id: 'ext-0018'
title: 'Wertentwicklung der offenen Papiere in der Auswertung'
description: 'Die Auswertung bekommt einen Abschnitt „Wertentwicklung“: eine Tabelle je offenem Papier mit YTD, Abstand zum 52-Wochen-Hoch und Entwicklung seit Kauf, und ein auf 100 % normiertes Vergleichsdiagramm mit den Zeiträumen 1W bis 5J.'
profile: full
created: '2026-12-19T16:34:21+01:00'
blast_radius: {files: 9, directories: 7, interfaces: [], schemas: [], complexity: medium}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-19T16:34:21+01:00'
sources:
- id: request-2026-12-19
  resource: Wunsch des Produktinhabers am 2026-12-19 nach der Wertentwicklung der einzelnen Papiere und skalierbaren Graphen
  title: Wertentwicklung je Papier
---

## Goal

Ich als Anleger sehe in der Auswertung, wie sich der Kurs jedes Papiers
entwickelt, das ich gerade halte, unabhängig vom Gewinn meiner Position.
Eine Tabelle zeigt seit Jahresbeginn, den Abstand zum Hoch der letzten 52
Wochen und die Entwicklung seit meinem Kauf. Ein Diagramm vergleicht die
Papiere auf 100 % normiert über einen Zeitraum, den ich mit 1W, 1M, 3M,
YTD, 1J oder 5J wähle.

## Value

Der Gesamtgewinn je Position sagt, was ich mit einem Papier verdient
habe; er sagt nicht, wie gut das Papier selbst läuft. Der Produktinhaber
möchte die Papiere vergleichen und so später entscheiden, wo er
nachkauft (Produktinhaber, 2026-12-19). Die Hinweise zum Nachkaufen
folgen als eigenes Item auf diesen Zahlen.

## Acceptance criteria

Die Beispiele sind erfunden; heute ist der 19.12.2026.

**AC-1** Given der Welt-ETF ist offen, sein letzter bekannter Kurs ist
88,00 €, sein letzter Kurs am oder vor dem 31.12.2025 ist 80,00 €, sein
höchster Kurs seit dem 19.12.2025 ist 100,00 € und sein Ø-Kaufkurs
(ext-0017) ist 80,00 €, when ich die Auswertung öffne, then hat die
Tabelle im Abschnitt „Wertentwicklung“ die Zeile „Welt-ETF“ (Link zur
Position) mit Kurs „88,00“, „YTD (%)“ „10,00“, „Abstand zum 52-W.-Hoch
(%)“ „−12,00“ und „Seit Kauf (%)“ „10,00“; Gewinne stehen grün, Verluste
rot, wie in der Depot-Tabelle.

**AC-2** Given ein offenes Papier hat keinen Kurs am oder vor dem 31.12.
des Vorjahres, when ich die Tabelle ansehe, then steht bei „YTD (%)“ „–“;
ein Hinweis unter der Tabelle sagt, dass nur gespeicherte Kurse zählen
und keine älteren nachgeladen werden (Produktinhaber, 2026-12-19).

**AC-3** Given mehrere offene Papiere, when ich das Diagramm im
Abschnitt ansehe, then zeigt es je Papier eine Linie, normiert auf 100 %
am Beginn des Zeitraums; die Knöpfe 1W, 1M, 3M, YTD, 1J und 5J wählen
den Zeitraum, 1J ist vorgewählt, ein Klick zeichnet ohne neues Laden der
Seite, und der Tooltip nennt Datum, Papier und Prozent.

**AC-4** Given ein Papier hat keinen Kurs am oder vor dem Beginn des
gewählten Zeitraums, when der Zeitraum gewählt ist, then beginnt seine
Linie mit seinem ersten Kurs im Zeitraum bei 100 %, und ein Hinweis unter
dem Diagramm sagt das.

**AC-5** Given Orders sind erfasst, aber keine Position ist offen, when
ich die Auswertung öffne, then zeigt der Abschnitt „Wertentwicklung“
„Keine offenen Positionen.“ und kein Diagramm.

**AC-6** Given das Diagramm ist gezeichnet, when das Theme wechselt,
then zeichnet es in den Farben des Themes neu (ext-0016) und behält den
gewählten Zeitraum.

## Out of scope

- Geschlossene Positionen.
- Ältere Kurse nachladen; 5J füllt sich mit der Zeit.
- Hinweise zum Nachkaufen (eigenes Item).
- Zeitraum-Knöpfe für die übrigen Diagramme.

(Produktinhaber, 2026-12-19)

## Blast radius

- **Dateien** (etwa 9 in 7 Verzeichnissen): neu `domain/performance.py`
  (YTD, Hoch, seit Kauf, Kursreihen), `application/orderbook.py`
  (`Analysis` bekommt die Wertentwicklung), `adapters/web/app.py` und
  `templates/analysis.html` (Tabelle, Daten des Diagramms),
  `static/charts.js` (Vergleichsdiagramm mit Knöpfen),
  `vulture_allowlist.py` falls nötig, Tests unter `tests/unit/` und
  `tests/web/`.
- **Schnittstellen und Schemata:** keine; gerechnet wird aus den
  gespeicherten Kursen und Orders.
- **Komplexität:** medium, etwa 500 Zeilen mit Tests. Personenbezogene
  Daten behandelt das Item nicht.
- **Profil:** voll, weil das Item mehr als drei Verzeichnisse und 300
  Zeilen berührt; zwei Increments (Produktinhaber, 2026-12-19).
