---
schema: synapse/v1
type: intent
id: 'ext-0002'
title: 'Durchstich: Kauf, Kurs und Gewinn'
description: 'Käufe erfassen, Kurse manuell eintragen und Einstand, Marktwert und unrealisierten Gewinn je Order, je Position und im Depot sehen: der erste nutzbare Stand des Orderbuchs.'
profile: full
created: '2026-12-08T18:51:16+01:00'
blast_radius: {files: 25, directories: 10, interfaces: ['HTTP-Routen der Oberfläche (nur 127.0.0.1)', 'Befehl orderbuch mit Option für den Pfad der Datendatei'], schemas: ['SQLite-Schema mit den Tabellen security, trade, price'], complexity: high}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-08T18:55:00+01:00'
sources:
- id: product-intent
  resource: https://claude.ai/artifact/SDxX6ARvns1ipodZ2cSxx2
  title: 'Intent: Persönliches Orderbuch für ETFs und Aktien'
- id: tech-proposal
  resource: https://claude.ai/artifact/4FSbRBkXdAk69TFyENuZXq
  title: 'Technologievorschlag: Persönliches Orderbuch'
---

## Goal

Ich als Anleger erfasse im Browser Käufe von ETFs und Aktien (US-01) und
trage je Wertpapier einen Kurs mit Datum manuell ein (US-05). Ich sehe
Einstandswert, Marktwert und unrealisierten Gewinn in € und % je Kauforder
(US-06), je Position mit Stückzahl und Ø-Einstandskurs (US-07) und im
Depot als Tabelle mit Summenzeile (US-10). Die Daten bleiben nach einem
Neustart erhalten.

## Value

Ich sehe zum ersten Mal meine Käufe mit Einstand, Marktwert und Gewinn auf
allen drei Ebenen, ohne Tabellenkalkulation. Das Item kommt jetzt, weil
jedes spätere Item (Verkauf, Kursabruf, Dividenden, Verlauf, PDF-Import)
auf Kauf, Kurs und Gewinnrechnung aufbaut.

## Acceptance criteria

Die Beispiele rechnen mit zwei Käufen desselben ETFs: Order 1 am
01.02.2025, 10 Stück zu 100,00 € und 1,00 € Kosten; Order 2 am 01.08.2025,
5 Stück zu 120,00 € und 1,00 € Kosten; aktueller Kurs 130,00 €. Intern wird
mit voller Genauigkeit gerechnet, angezeigt mit 2 Nachkommastellen im
deutschen Format.

**AC-1** Given ein noch unbekanntes Wertpapier, when ich einen Kauf mit
Datum, Name, Typ (ETF oder Aktie), ISIN, Stückzahl, Kaufkurs und optional
Kosten, Handelsplatz und Notiz speichere, then erscheint die Order mit
Einstandswert = Stück × Kaufkurs + Kosten, und das Wertpapier ist beim
nächsten Kauf auswählbar.

**AC-2** Given das Erfassungsformular, when ich ein Datum in der Zukunft,
eine Stückzahl oder einen Kaufkurs kleiner oder gleich 0, Kosten unter 0
oder eine ungültige ISIN eingebe, then wird nichts gespeichert, und das
Formular nennt das Feld und den Grund.

**AC-3** Given das Erfassungsformular, when ich eine Stückzahl mit
Nachkommastellen eingebe, etwa 0,5, then wird nichts gespeichert, und das
Formular meldet, dass nur ganze Stück erlaubt sind.

**AC-4** Given ein Wertpapier, when ich einen Kurs mit Datum manuell
eintrage, then zeigt die Anwendung ihn als aktuellen Kurs mit Datum und
der Herkunft „manuell“; bei mehreren Kursen gilt der mit dem jüngsten
Datum, und ein zweiter Eintrag am selben Tag ersetzt den ersten.

**AC-5** Given ein Wertpapier ohne manuellen Kurs, when ich es ansehe,
then gilt der Kaufkurs der jüngsten Order als aktueller Kurs, mit der
Herkunft „Order“.

**AC-6** Given die beiden Beispielorders und der Kurs 130,00 €, when ich
die Orders ansehe, then zeigt Order 1 Einstand 1.001,00 €, Marktwert
1.300,00 €, Gewinn 299,00 € und 29,87 %, und Order 2 Einstand 601,00 €,
Marktwert 650,00 €, Gewinn 49,00 € und 8,15 %.

**AC-7** Given dieselbe Lage, when ich die Position ansehe, then zeigt sie
15 Stück, Ø-Einstandskurs 106,80 €, Einstand 1.602,00 €, Marktwert
1.950,00 €, Gewinn 348,00 € und 21,72 % sowie die Liste ihrer Orders.

**AC-8** Given zwei offene Positionen, when ich die Depotübersicht öffne,
then zeigt sie je Position Einstand, Marktwert und Gewinn in € und %,
nach Name sortiert; die Summenzeile zeigt die Summen, und ihr Gewinn in %
ist Summe Gewinn geteilt durch Summe Einstand, nicht der Mittelwert der
Prozentwerte.

**AC-9** Given erfasste Käufe und Kurse, when ich die Anwendung beende und
neu starte, then sind alle Daten unverändert da.

## Out of scope

- Verkäufe und realisierter Gewinn (US-02).
- Korrigieren und Löschen von Orders (US-03).
- Automatischer Kursabruf (US-04).
- Dividenden, Gesamtrendite und XIRR (US-07 teilweise, US-09).
- Verlauf und Grafiken (US-08, US-11).
- Export und Import (US-12), PDF-Import der comdirect (US-13).
- Sortieren der Depottabelle nach Spalten und das Einblenden geschlossener
  Positionen (US-10 teilweise).
- Bruchstücke: Die Stückzahl ist im ganzen Orderbuch eine ganze Zahl
  (Produktinhaber, 2026-12-08); US-01 des Produkt-Intents ist entsprechend
  anzupassen.

## Blast radius

Das Item füllt alle vier Schichten aus ADR-0002 zum ersten Mal; auf `main`
gibt es nur das Skelett aus 0001.

- **Dateien und Verzeichnisse** (etwa 25 Dateien in 10 Verzeichnissen):
  `src/orderbuch/domain/` (Wertpapier, Kauforder, Kurs, Bewertung je Order,
  Position und Depot mit Decimal, Validierung, Ports),
  `src/orderbuch/application/` (Anwendungsfälle),
  `src/orderbuch/adapters/sqlite/` (Schema und Repositories),
  `src/orderbuch/adapters/web/` (FastAPI-App, Jinja-Templates,
  `static/htmx.min.js`), `src/orderbuch/main.py` (Verdrahtung, Start auf
  127.0.0.1), `pyproject.toml` und `uv.lock` (fastapi, uvicorn, jinja2,
  python-multipart), `vulture_allowlist.py`, Tests unter `tests/unit/`,
  `tests/integration/` und `tests/web/`.
- **Schnittstellen:** die HTTP-Routen der Oberfläche, nur auf 127.0.0.1,
  kein öffentliches API; der Befehl `orderbuch` startet jetzt den Server und
  nimmt den Pfad der Datendatei als Option.
- **Schemata:** das erste SQLite-Schema mit `security`, `trade` und
  `price`, das spätere Items erweitern.
- **Abhängige Module:** keine; auf `main` nutzt noch nichts diese Teile.
- **Komplexität:** high, weil die Muster für Schema, Repositories,
  Web-Adapter und Tests hier zum ersten Mal entstehen und alle späteren
  Items sie übernehmen (Produktinhaber, 2026-12-08).
- **Andere Repositories:** keine. Personenbezogene Daten im Sinne des
  Triggers `personal-data` behandelt das Item nicht: ein Nutzer, nur lokal,
  kein Name und kein Konto (Produktinhaber, 2026-12-08).
- **Profil:** voll, wegen Schema, Schnittstellen, mehr als 300 Zeilen und
  Teilen, die in Reihenfolge aufeinander aufbauen.

Die Seiten sind im Wireframe `wireframe.html` neben diesem Intent skizziert.
