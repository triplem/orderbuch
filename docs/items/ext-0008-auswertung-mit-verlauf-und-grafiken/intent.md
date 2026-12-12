---
schema: synapse/v1
type: intent
id: 'ext-0008'
title: 'Auswertung mit Verlauf und Grafiken'
description: 'Eine Seite „Auswertung“ zeigt den Verlauf von Marktwert und Einstand je Monatsende, die Aufteilung nach Wertpapier und Art und den Gesamtgewinn je Position; die Positionsseite bekommt eine Kursgrafik mit Käufen und Verkäufen.'
profile: full
created: '2026-12-12T11:17:03+01:00'
blast_radius: {files: 16, directories: 8, interfaces: ['Neue Route GET /analysis und statische Dateien (nur 127.0.0.1)'], schemas: [], complexity: medium}
generated:
  by: 'human/triplem'
  at: '2026-12-12T11:17:03+01:00'
sources: []
---

## Goal

Ich als Anleger öffne eine Seite „Auswertung“ und sehe den Verlauf von
Marktwert und Einstand des Depots je Monatsende (US-08), die Aufteilung
des Depots nach Wertpapier und nach Art und den Gesamtgewinn je Position
als Grafiken. Auf der Seite einer Position sehe ich ihre bekannten Kurse
im Zeitverlauf mit den Käufen und Verkäufen (US-11).

## Value

Tabellen zeigen den heutigen Stand; erst Grafiken zeigen, wie sich das
Depot entwickelt hat und wie es aufgeteilt ist. Das Item kommt nach dem
Sortieren (ext-0007), weil es alle Kennzahlen der Positionen braucht, und
vor dem Kursabruf (Item H), der den Verlauf später mit mehr Kursen füllt
(Produktinhaber, 2026-12-12).

## Acceptance criteria

Die Beispiele rechnen mit der Lage am Ende von ext-0006 und dem heutigen
Datum 01.03.2026. Welt-ETF: Käufe am 01.02.2025 (10 Stück zu 100,00 €)
und 01.08.2025 (5 Stück zu 120,00 €), Verkauf am 01.10.2025 (12 Stück zu
140,00 €), manueller Kurs 130,00 € am 15.01.2026. Beispiel-Aktie: Kauf am
01.04.2025 (20 Stück zu 49,95 € und 1,00 € Kosten), manueller Kurs
45,00 € am 15.02.2026. Alt-Aktie: geschlossen, Gesamtgewinn 50,00 €.

Der Wert an einem Tag ist der Bestand an diesem Tag mal dem letzten
bekannten Kurs an oder vor diesem Tag, ob manuell oder aus einer Order;
der Einstand ist der Einstand der offenen Stück nach FIFO an diesem Tag
(Produktinhaber, 2026-12-12).

**AC-1** Given das Depot, when ich im Menü „Auswertung“ öffne, then zeigt
eine Linie Marktwert und Einstand des Depots je Monatsende vom ersten
Kauf an und heute als letzten Punkt; für den Welt-ETF allein sind es am
31.07.2025 1.000,00 € und 1.001,00 €, am 31.08.2025 1.800,00 € und
1.602,00 €, am 31.10.2025 420,00 € und 360,60 € und am 31.01.2026
390,00 € und 360,60 €.

**AC-2** Given ein Kurs, der nach einem Monatsende eingetragen ist, when
ich den Verlauf ansehe, then zählt er erst ab seinem Datum; vorher gilt
der letzte frühere Kurs.

**AC-3** Given Welt-ETF, Beispiel-Aktie und Alt-Aktie, when ich die
Auswertung ansehe, then zeigt ein Ring die Aufteilung des Marktwerts nach
Wertpapier, Beispiel-Aktie 900,00 € (69,77 %) und Welt-ETF 390,00 €
(30,23 %), und ein zweiter nach Art, Aktie 69,77 % und ETF 30,23 %; die
geschlossene Alt-Aktie fehlt in beiden.

**AC-4** Given dieselben Positionen, when ich die Auswertung ansehe, then
zeigt ein Balkendiagramm den Gesamtgewinn je Position: Welt-ETF
476,60 €, Alt-Aktie 50,00 €, Beispiel-Aktie −100,00 €, auch die
geschlossene Position.

**AC-5** Given der Welt-ETF, when ich seine Positionsseite öffne, then
zeigt eine Grafik seine bekannten Kurse im Zeitverlauf (100,00 €,
120,00 €, 140,00 €, 130,00 €) und markiert die beiden Käufe und den
Verkauf an ihren Tagen.

**AC-6** Given ein leeres Depot, when ich die Auswertung öffne, then
steht dort „Noch keine Orders erfasst.“, und es gibt keine Grafik.

**AC-7** Given ein Rechner ohne Internet, when ich die Auswertung öffne,
then erscheinen alle Grafiken; die Seite lädt nichts von außerhalb von
127.0.0.1.

**AC-8** Given die Auswertung, when ich mit der Maus auf einen Punkt,
einen Ring oder einen Balken zeige, then nennt ein Hinweis Datum bzw.
Name und den Betrag im deutschen Format.

## Out of scope

- Kurse aus einer Quelle (Item H); der Verlauf nutzt nur bekannte Kurse.
- Wählbare Zeiträume und Zoom.
- Rendite über die Zeit und XIRR im Verlauf.
- Benchmark oder Vergleich mit einem Index.
- Export der Grafiken als Bild.

(Produktinhaber, 2026-12-12)

## Blast radius

Das Item bringt die erste Grafikbibliothek ins Projekt und eine neue
Seite; Daten und Schema bleiben unverändert.

- **Dateien und Verzeichnisse** (etwa 16 Dateien in 8 Verzeichnissen):
  `src/orderbuch/domain/` (Verlauf, Aufteilung),
  `src/orderbuch/application/orderbook.py`,
  `src/orderbuch/adapters/web/` (Route, Templates, `static/echarts.min.js`
  und ein eigenes Skript), Navigation in `base.html`, Tests unter
  `tests/unit/` und `tests/web/`.
- **Schnittstellen:** neue Route `GET /analysis`; die Positionsseite
  bekommt eine Grafik; nur 127.0.0.1.
- **Schemata:** keine.
- **Abhängigkeiten:** Apache ECharts als Datei unter `static/`, wie
  `htmx.min.js`.
- **Abhängige Module:** Bewertung, FIFO aus ext-0004.
- **Komplexität:** medium (Produktinhaber, 2026-12-12).
- **Andere Repositories:** keine. Personenbezogene Daten behandelt das
  Item nicht.
- **Profil:** voll, wegen der neuen Route und der neuen Abhängigkeit.

Die Seiten sind im Wireframe `wireframe.html` neben diesem Intent
skizziert.
