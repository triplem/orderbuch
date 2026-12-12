---
schema: synapse/v1
type: intent
id: 'ext-0005'
title: 'Dividenden und Gesamtrendite'
description: 'Dividenden auf der Positionsseite mit Datum und Nettobetrag erfassen, korrigieren und löschen; je Position und im Depot die Dividenden, den Gesamtgewinn und die Gesamtrendite zeigen.'
profile: full
created: '2026-12-11T23:10:59+01:00'
blast_radius: {files: 20, directories: 8, interfaces: ['HTTP-Routen zum Erfassen, Korrigieren und Löschen von Dividenden (nur 127.0.0.1)'], schemas: ['Neue Tabelle dividend, user_version 3 ohne Migration'], complexity: medium}
generated:
  by: 'human/triplem'
  at: '2026-12-11T23:10:59+01:00'
sources: []
---

## Goal

Ich als Anleger erfasse auf der Seite einer Position Dividenden mit
Datum, Nettobetrag und optional einer Notiz, korrigiere und lösche sie
(US-09). Ich sehe je Position und im Depot die Summe der Dividenden und
den Gesamtgewinn aus unrealisiertem Gewinn, realisiertem Gewinn und
Dividenden in € und als Gesamtrendite in % (US-07 teilweise).

## Value

Erst mit Dividenden zeigt das Orderbuch, was eine Anlage insgesamt
gebracht hat; bei ausschüttenden ETFs und Dividendenaktien fehlt sonst
ein großer Teil des Ertrags. Das Item kommt nach dem Verkauf (ext-0004),
weil die Gesamtrendite den realisierten Gewinn braucht, und vor XIRR,
das Dividenden als Zahlungen einrechnet (Produktinhaber, 2026-12-10).

## Acceptance criteria

Die Beispiele rechnen mit der Lage am Ende von ext-0004: Welt-ETF mit
Käufen über zusammen 1.602,00 € Einstand, nach dem Verkauf 3 Stück offen,
unrealisierter Gewinn 29,40 €, realisierter Gewinn 436,60 €; dazu die
Dividenden 8,50 € am 15.06.2025 und 2,10 € am 15.12.2025, jeweils netto.
Gesamtgewinn = unrealisierter + realisierter Gewinn + Dividenden;
Gesamtrendite = Gesamtgewinn geteilt durch den Einstand aller Käufe,
offener und verkaufter Stück (Produktinhaber, 2026-12-10).

**AC-1** Given eine Position, when ich auf ihrer Seite eine Dividende mit
Datum, Nettobetrag und optional einer Notiz speichere, then erscheint sie
in der Liste der Dividenden der Position, die neueste oben.

**AC-2** Given das Dividendenformular, when ich ein Datum in der Zukunft,
einen Betrag kleiner oder gleich 0 oder einen Betrag eingebe, der keine
Zahl ist, then wird nichts gespeichert, und das Formular nennt das Feld
und den Grund.

**AC-3** Given beide Dividenden, when ich die Position ansehe, then zeigt
sie Dividenden 10,60 €, Gesamtgewinn 476,60 € und Gesamtrendite 29,75 %.

**AC-4** Given beide Dividenden, when ich die Dividende vom 15.12.2025
auf 3,10 € korrigiere, then zeigt die Position Dividenden 11,60 €,
Gesamtgewinn 477,60 € und 29,81 %.

**AC-5** Given beide Dividenden, when ich die Dividende vom 15.06.2025
lösche und die Rückfrage bestätige, then zeigt die Position Dividenden
2,10 €, Gesamtgewinn 468,10 € und 29,22 %; breche ich ab, ändert sich
nichts.

**AC-6** Given der Welt-ETF wie in AC-3 und die Beispiel-Aktie mit
20 Stück, Einstand 1.000,00 €, Marktwert 900,00 € und ohne Dividenden,
when ich die Depotübersicht öffne, then zeigt sie die Spalten
„Dividenden (€)“, „Gesamt (€)“ und „Gesamt (%)“, und die Summenzeile
zeigt Dividenden 10,60 €, Gesamt 376,60 € und 14,47 %, also Summe
Gesamtgewinn geteilt durch Summe Einstand aller Käufe (2.602,00 €), nicht
der Mittelwert der Prozentwerte.

**AC-7** Given ein Wertpapier, when ich eine Dividende mit einem Datum
erfasse, an dem keine Stück im Bestand waren, then wird sie gespeichert;
geprüft werden nur Datum und Betrag (Produktinhaber, 2026-12-10).

**AC-8** Given erfasste, korrigierte und gelöschte Dividenden, when ich
die Anwendung beende und neu starte, then sind alle Dividenden
unverändert da.

**AC-9** Given ein Wertpapier mit Dividenden und nur einer Order, when ich
diese Order lösche oder einem anderen Wertpapier zuordne (ext-0003), then
wird nichts geändert, und die Meldung bittet, zuerst die Dividenden zu
löschen (Produktinhaber, 2026-12-10).

## Out of scope

- Bruttobetrag und Steuern.
- Vorabpauschale und thesaurierende ETFs.
- Fremdwährungen.
- Import von Dividenden aus CSV oder PDF (US-12, US-13).
- Zeitgewichtete Rendite und XIRR (US-07, US-10 teilweise).
- Dividenden im Verlauf und in Grafiken (US-08, US-11).

(Produktinhaber, 2026-12-10)

## Blast radius

Das Item fügt eine dritte Art von Buchung hinzu, die nicht in `trade`
liegt, weil sie keine Stückzahl und keinen Kurs hat.

- **Dateien und Verzeichnisse** (etwa 20 Dateien in 8 Verzeichnissen):
  `src/orderbuch/domain/` (Dividende, Validierung, Bewertung),
  `src/orderbuch/application/orderbook.py`,
  `src/orderbuch/adapters/sqlite/` (Schema, Repository),
  `src/orderbuch/adapters/web/` (Routen, Templates der Position und des
  Depots), `vulture_allowlist.py`, Tests unter `tests/unit/`,
  `tests/integration/` und `tests/web/`.
- **Schnittstellen:** neue HTTP-Routen zum Erfassen, Korrigieren und
  Löschen von Dividenden; nur 127.0.0.1.
- **Schemata:** neue Tabelle `dividend`; `user_version` steigt auf 3,
  ohne Migration (ADR-0006).
- **Abhängige Module:** Bewertung von Position und Depot; Löschen und
  Umhängen von Orders aus ext-0003 (AC-9).
- **Komplexität:** medium (Produktinhaber, 2026-12-10).
- **Andere Repositories:** keine. Personenbezogene Daten behandelt das
  Item nicht.
- **Profil:** voll, wegen Schema und Schnittstellen.

Die Seiten sind im Wireframe `wireframe.html` neben diesem Intent
skizziert.
