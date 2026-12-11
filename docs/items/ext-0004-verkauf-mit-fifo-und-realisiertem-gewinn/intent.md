---
schema: synapse/v1
type: intent
id: 'ext-0004'
title: 'Verkauf mit FIFO und realisiertem Gewinn'
description: 'Verkäufe auf der Positionsseite erfassen, nach FIFO den Käufen zuordnen und den realisierten Gewinn je Verkauf, Position und Depot zeigen; geschlossene Positionen lassen sich im Depot einblenden.'
profile: full
created: '2026-12-10T21:22:21+01:00'
blast_radius: {files: 28, directories: 8, interfaces: ['HTTP-Routen für den Verkauf und den Schalter geschlossener Positionen (nur 127.0.0.1)'], schemas: ['trade.kind BUY und SELL, gespeicherte Werte englisch, user_version 2 ohne Migration'], complexity: high}
generated:
  by: 'human/triplem'
  at: '2026-12-10T21:22:21+01:00'
sources: []
---

## Goal

Ich als Anleger erfasse auf der Seite einer Position einen Verkauf mit
Datum, Stückzahl, Verkaufskurs und optional Kosten, Handelsplatz und
Notiz (US-02). Die verkauften Stück werden nach FIFO den ältesten Käufen
zugeordnet. Ich sehe den realisierten Gewinn in € und % je Verkauf, je
Position und im Depot; Einstand, Marktwert und unrealisierter Gewinn
rechnen nur noch mit den offenen Stück. Eine Position ohne offene Stück
ist geschlossen und lässt sich in der Depotübersicht einblenden.

## Value

Erst mit Verkäufen bildet das Orderbuch das Depot vollständig ab: der
Bestand stimmt, und ich sehe, was ein Verkauf tatsächlich gebracht hat.
Das Item kommt nach dem Korrigieren der Käufe (ext-0003), weil FIFO auf
korrekten Käufen aufbaut, und vor Dividenden und XIRR, die den Bestand
über die Zeit und die Verkaufserlöse brauchen (Produktinhaber,
2026-12-10).

## Acceptance criteria

Die Beispiele rechnen mit den beiden Kauforders aus ext-0002: Order 1 am
01.02.2025, 10 Stück zu 100,00 € und 1,00 € Kosten; Order 2 am 01.08.2025,
5 Stück zu 120,00 € und 1,00 € Kosten; dazu ein Verkauf am 01.10.2025,
12 Stück zu 140,00 € und 2,00 € Kosten, und ein manueller Kurs von
130,00 €. Erlös = Stück × Verkaufskurs − Verkaufskosten; Einstand eines
Verkaufs = verkaufte Stück × Kaufkurs der FIFO-Käufe plus deren
Kaufkosten anteilig nach Stück; realisierter Gewinn = Erlös − Einstand,
in % geteilt durch den Einstand. Steuern bleiben außen vor
(Produktinhaber, 2026-12-10).

**AC-1** Given die beiden Kauforders, when ich auf der Positionsseite den
Verkauf mit Datum, Stück, Verkaufskurs und optional Kosten, Handelsplatz
und Notiz speichere, then zeigt die Liste der Verkäufe Erlös 1.678,00 €,
Einstand 1.241,40 € (Order 1 ganz, von Order 2 zwei Stück mit 0,40 €
anteiligen Kosten), realisierten Gewinn 436,60 € und 35,17 %.

**AC-2** Given der Verkauf und der Kurs 130,00 €, when ich die Position
ansehe, then zeigt sie 3 Stück, Ø-Einstandskurs 120,20 €, Einstand
360,60 €, Marktwert 390,00 €, unrealisierten Gewinn 29,40 € und 8,15 %
und realisierten Gewinn 436,60 €; Order 1 zeigt „davon verkauft 10“,
Order 2 „davon verkauft 2“.

**AC-3** Given das Verkaufsformular, when ich ein Datum in der Zukunft,
eine Stückzahl mit Nachkommastellen oder kleiner oder gleich 0, einen
Verkaufskurs kleiner oder gleich 0 oder Kosten unter 0 eingebe, then wird
nichts gespeichert, und das Formular nennt das Feld und den Grund.

**AC-4** Given die beiden Kauforders, when ich mehr Stück verkaufe, als
am Verkaufsdatum im Bestand sind, etwa 16 Stück am 01.10.2025 oder
12 Stück am 01.03.2025, oder einen Verkauf erfasse, nach dem ein
späterer Verkauf nicht mehr gedeckt wäre, then wird nichts gespeichert,
und die Meldung nennt den verfügbaren Bestand.

**AC-5** Given der Verkauf über 12 Stück, when ich einen Kauf so
korrigiere, umhänge oder lösche (ext-0003), dass ein Verkauf nicht mehr
gedeckt wäre, etwa Order 2 lösche, then wird nichts geändert, und die
Meldung nennt den betroffenen Verkauf.

**AC-6** Given ein Wertpapier ohne manuellen Kurs, dessen jüngste Order
ein Verkauf ist, when ich es ansehe, then gilt der Verkaufskurs als
aktueller Kurs, mit der Herkunft „Order“.

**AC-7** Given der Verkauf über 12 Stück, when ich auch die restlichen
3 Stück verkaufe, then ist die Position geschlossen und fehlt in der
Depotübersicht; mit „Geschlossene Positionen einblenden“ erscheint sie
mit 0 Stück und ihrem realisierten Gewinn.

**AC-8** Given offene und teilweise verkaufte Positionen, when ich die
Depotübersicht öffne, then zeigt sie die Spalte „Realisiert (€)“ je
Position und in der Summenzeile, und Einstand, Marktwert und
unrealisierter Gewinn rechnen nur mit den offenen Stück.

**AC-9** Given erfasste Verkäufe, when ich die Anwendung beende und neu
starte, then sind alle Verkäufe unverändert da.

**AC-10** Given eine Datendatei im Format vor diesem Item, when ich
`orderbuch` mit ihr starte, then beendet sich die Anwendung mit Exit 2
und der Meldung, dass die Datei ein älteres Format hat und neu anzulegen
ist (ADR-0006).

## Out of scope

- Verkäufe korrigieren oder löschen.
- Steuern.
- Andere Verfahren als FIFO.
- Leerverkäufe.
- Dividenden, Gesamtrendite und XIRR (US-07 teilweise, US-09).
- Sortieren der Depottabelle (US-10 teilweise).

(Produktinhaber, 2026-12-10)

## Blast radius

Das Item erweitert jede Schicht um eine zweite Art von Order.

- **Dateien und Verzeichnisse** (etwa 28 Dateien in 8 Verzeichnissen;
  `Purchase` wird zur gemeinsamen Klasse `Trade` für Kauf und Verkauf,
  architect, 2026-12-10):
  `src/orderbuch/domain/` (Verkauf, FIFO-Zuordnung, Bestandsprüfung,
  Bewertung), `src/orderbuch/application/orderbook.py` (Verkauf erfassen,
  Prüfung bei Änderungen aus ext-0003),
  `src/orderbuch/adapters/sqlite/` (Migration, Repository),
  `src/orderbuch/adapters/web/` (Routen, Templates der Position und des
  Depots), `vulture_allowlist.py`, Tests unter `tests/unit/`,
  `tests/integration/` und `tests/web/`.
- **Schnittstellen:** neue HTTP-Routen für den Verkauf und der Schalter
  für geschlossene Positionen im Depot; nur 127.0.0.1.
- **Schemata:** `trade.kind` nimmt `BUY` und `SELL` auf; die übrigen
  gespeicherten Werte werden ebenfalls englisch (`STOCK`, `MANUAL`).
  `user_version` steigt auf 2. Eine Migration entfällt, weil es noch kein
  Release gibt; eine Datendatei mit älterer Version lehnt die Anwendung
  mit einer Meldung ab (Produktinhaber, 2026-12-10).
- **Abhängige Module:** Bewertung und Depot aus ext-0002, Korrigieren und
  Löschen aus ext-0003.
- **Komplexität:** high: FIFO und Bestandsprüfung über die Zeit (Produktinhaber, 2026-12-10).
- **Andere Repositories:** keine. Personenbezogene Daten behandelt das
  Item nicht.
- **Profil:** voll, wegen Schema, Schnittstellen und Teilen, die in
  Reihenfolge aufeinander aufbauen.

Die Seiten sind im Wireframe `wireframe.html` neben diesem Intent
skizziert. Die Summe „Realisiert (€)“ im Depot zählt alle Positionen,
auch ausgeblendete geschlossene; eine ganz verkaufte Kauforder bleibt in
der Liste der Position mit 0,00 € offenem Einstand und „–“ als Gewinn in %
(Produktinhaber, 2026-12-10).
