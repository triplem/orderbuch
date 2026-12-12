---
schema: synapse/v1
type: intent
id: 'ext-0006'
title: 'Rendite pro Jahr nach XIRR'
description: 'Je Position und im Depot die Rendite pro Jahr nach XIRR aus Käufen, Verkäufen, Dividenden und dem heutigen Marktwert zeigen; unter einem Jahr zwischen erster und letzter Zahlung steht „–“.'
profile: full
created: '2026-12-12T11:12:28+01:00'
blast_radius: {files: 10, directories: 6, interfaces: [], schemas: [], complexity: medium}
generated:
  by: 'human/triplem'
  at: '2026-12-12T11:12:28+01:00'
sources: []
---

## Goal

Ich als Anleger sehe je Position und im Depot die Rendite pro Jahr nach
XIRR, also den internen Zinsfuß aller Zahlungen: Käufe, Verkäufe,
Dividenden und den heutigen Marktwert der offenen Stück (US-07
teilweise, US-10 teilweise).

## Value

Gewinn in € und Gesamtrendite in % sagen nicht, wie lange das Geld
gebunden war. Erst die Rendite pro Jahr macht Positionen mit
verschiedenen Haltedauern und Zahlungszeitpunkten vergleichbar. Das Item
kommt nach den Dividenden (ext-0005), weil XIRR sie als Zahlungen
einrechnet (Produktinhaber, 2026-12-12).

## Acceptance criteria

Die Beispiele rechnen mit der Lage am Ende von ext-0005 und dem
Bewertungsdatum 01.03.2026. Welt-ETF: Kauf am 01.02.2025 über 1.001,00 €,
Dividende am 15.06.2025 über 8,50 €, Kauf am 01.08.2025 über 601,00 €,
Verkauf am 01.10.2025 mit Erlös 1.678,00 €, Dividende am 15.12.2025 über
2,10 €, Marktwert der 3 offenen Stück 390,00 €. Beispiel-Aktie: Kauf am
01.04.2025 über 1.000,00 €, Marktwert 900,00 €, keine Dividenden.

Zahlungen: Käufe negativ mit Stück × Kurs + Kosten, Verkäufe positiv
mit Erlös, Dividenden positiv mit dem Nettobetrag, dazu der Marktwert der
offenen Stück als positive Zahlung am Bewertungsdatum. Zinstage
tatsächlich/365. Eine Rendite pro Jahr gibt es erst, wenn zwischen der
ersten und der letzten Zahlung mindestens 365 Tage liegen; sonst steht
dort „–“ (Produktinhaber, 2026-12-12).

**AC-1** Given der Welt-ETF, when ich seine Position ansehe, then zeigt
sie „Rendite p. a.“ 59,11 %.

**AC-2** Given die Beispiel-Aktie (334 Tage zwischen Kauf und
Bewertungsdatum), when ich ihre Position ansehe, then zeigt sie bei
„Rendite p. a.“ „–“ und den Hinweis „ab einem Jahr Haltedauer“.

**AC-3** Given Welt-ETF und Beispiel-Aktie, when ich die Depotübersicht
öffne, then zeigt sie die Spalte „Rendite p. a. (%)“ mit 59,11 und „–“,
und die Summenzeile zeigt 22,57, gerechnet aus allen Zahlungen beider
Positionen zusammen, nicht als Mittelwert.

**AC-4** Given der Welt-ETF, when ich die restlichen 3 Stück am
01.03.2026 für zusammen 404,00 € Erlös verkaufe, then ist die Position
geschlossen und zeigt 60,72 %, gerechnet bis zum letzten Verkauf ohne
Marktwert; verkaufe ich sie stattdessen am 15.01.2026, liegen weniger als
365 Tage zwischen erster und letzter Zahlung, und sie zeigt „–“. Im Depot
zählen ihre Zahlungen in der Summenzeile mit, auch wenn geschlossene
Positionen ausgeblendet sind (Produktinhaber, 2026-12-12).

**AC-5** Given eine Position, when ich eine Order, einen Verkauf oder
eine Dividende erfasse, korrigiere oder lösche, then zeigt die Position
beim nächsten Aufruf die neu gerechnete Rendite; gespeichert wird sie
nicht.

## Out of scope

- Zeitgewichtete Rendite.
- XIRR über gewählte Zeiträume, etwa das laufende Jahr.
- Steuern und Fremdwährungen.
- XIRR im Verlauf und in Grafiken (Item F, US-08, US-11).

(Produktinhaber, 2026-12-12)

## Blast radius

Eine reine Rechnung in der Domäne und eine Kennzahl auf zwei bestehenden
Seiten; keine neue Route, kein neues Feld, keine Änderung des Schemas.

- **Dateien und Verzeichnisse** (etwa 10 Dateien in 6 Verzeichnissen):
  `src/orderbuch/domain/` (neues Modul `xirr.py`, Bewertung),
  `src/orderbuch/application/orderbook.py`, Templates der Position und
  des Depots unter `src/orderbuch/adapters/web/templates/`, Tests unter
  `tests/unit/` und `tests/web/`.
- **Schnittstellen:** keine; die Seiten zeigen eine Kennzahl mehr.
- **Schemata:** keine.
- **Abhängige Module:** Bewertung von Position und Depot.
- **Komplexität:** medium, wegen der Nullstellensuche.
- **Andere Repositories:** keine. Personenbezogene Daten behandelt das
  Item nicht.
- **Profil:** voll, weil zwei Increments zusammen mehr als 300 Zeilen
  bringen (Produktinhaber, 2026-12-12).

Die Seiten sind im Wireframe `wireframe.html` neben diesem Intent
skizziert.
