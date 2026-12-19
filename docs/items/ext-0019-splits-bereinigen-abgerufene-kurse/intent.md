---
schema: synapse/v1
type: intent
id: 'ext-0019'
title: 'Splits bereinigen abgerufene Kurse'
description: 'Nach jedem Kursabruf sucht das Orderbuch in den abgerufenen Kursen eines Papiers einen Sprung, der wie ein Split aussieht, lässt ihn sich mit einem Aufruf von EODHD bestätigen und teilt dann die älteren abgerufenen Kurse durch das Verhältnis.'
profile: full
created: '2026-12-19T17:09:09+01:00'
blast_radius: {files: 9, directories: 6, interfaces: ['PriceSource.splits (Port)'], schemas: [], complexity: medium}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-19T17:09:09+01:00'
sources:
- id: probe-ext-0018-inc-1
  resource: Probe von ext-0018 INC-1 mit der echten Datendatei am 2026-12-19, YTD −95 % bei IE00B3YLTY66 nach einem Split 1:25 im Februar 2026
  title: Unbereinigter Split in abgerufenen Kursen
---

## Goal

Ich als Anleger sehe die Kurse eines Papiers nach einem Split so, als
hätte es den Split schon immer gegeben: Ältere abgerufene Kurse passen
zu den neuen, und Kursdiagramm, Verlauf und Wertentwicklung zeigen keinen
Absturz, den es nicht gab. Das geschieht beim Kursabruf von selbst,
auch für die Kurse, die heute schon in der Datendatei liegen.

## Value

EODHD liefert den Schlusskurs unbereinigt. Der Split 1:25 des SPDR
ACWI IMI im Februar 2026 lässt dessen Kurse von etwa 258 € auf 10,31 €
fallen, und die Wertentwicklung (ext-0018) zeigt −95 % seit
Jahresbeginn. Der Produktinhaber hat den kostenlosen Tarif von EODHD
mit wenigen Aufrufen am Tag; der Abruf soll deshalb nur dann nach
Splits fragen, wenn die Kurse einen vermuten lassen (Produktinhaber,
2026-12-19).

## Acceptance criteria

Die Beispiele sind erfunden.

**AC-1** Given ein Papier hat abgerufene Kurse bis 258,00 € am
20.02.2026 und ab 10,31 € am 23.02.2026, und EODHD meldet einen Split
25:1 am 23.02.2026, when ich „Kurse abrufen“ wähle, then sind alle
abgerufenen Kurse vor dem 23.02.2026 durch 25 geteilt (258,00 € wird
10,32 €); die Kurse ab dem 23.02.2026, manuelle Kurse und Kurse aus
Orders bleiben.

**AC-2** Given die Kurse aus AC-1 sind bereinigt, when ich erneut
abrufe, then bleiben sie, wie sie sind, und der Abruf fragt EODHD nicht
nach Splits.

**AC-3** Given ein Papier wird zum ersten Mal abgerufen und sein Jahr
von EODHD enthält einen Split, when der Abruf läuft, then ist das
gespeicherte Jahr nach diesem Abruf bereinigt wie in AC-1.

**AC-4** Given die abgerufenen Kurse eines Papiers haben keinen Sprung
von einem Kurstag zum nächsten um mehr als den Faktor 1,8 nach oben oder
unten, when ich abrufe, then fragt der Abruf EODHD für dieses Papier
nicht nach Splits; ein Abruf braucht so viele Aufrufe wie heute
(Produktinhaber, 2026-12-19).

**AC-5** Given ein Sprung, für den EODHD keinen Split meldet oder die
Split-Daten im Tarif nicht liefert, when ich abrufe, then bleiben die
Kurse, wie sie sind; der Bericht des Abrufs nennt bei dem Papier
„Möglicher Split am 23.02.2026 nicht bestätigt: …“ mit dem Grund, und
der Abruf der übrigen Papiere läuft weiter.

**AC-6** Given EODHD meldet einen umgekehrten Split 1:10, when ich
abrufe, then sind die älteren abgerufenen Kurse mit 10 malgenommen.

## Out of scope

- Orders, Stückzahlen und Einstand vor einem Split
  (Kapitalmaßnahmen).
- Bereinigung um Ausschüttungen.
- Manuelle Kurse und Kurse aus Orders.
- Splits ohne Sprung von mehr als dem Faktor 1,8.

(Produktinhaber, 2026-12-19)

## Blast radius

- **Dateien** (etwa 9 in 6 Verzeichnissen): `domain/ports.py`
  (`PriceSource.splits`), neu `domain/splits.py` (Sprung finden,
  Kurse bereinigen), `domain/model.py` (Hinweis am Ergebnis des
  Abrufs), `application/orderbook.py` (Abruf), `adapters/prices/eodhd.py`
  (Aufruf der Split-Daten), `templates/_depot_body.html` (Hinweis im
  Bericht), Tests unter `tests/unit/` und `tests/integration/` mit
  `tests/conftest.py` (Fake der Kursquelle).
- **Schnittstellen:** Der Port `PriceSource` bekommt die Methode
  `splits`; die einzige Verbindung nach außen bleibt der Adapter unter
  `adapters/prices/` (ADR-0008), mit einem weiteren Pfad bei EODHD.
- **Schemata:** keine; bereinigte Kurse überschreiben die gespeicherten
  abgerufenen Kurse über `upsert_fetched`.
- **Komplexität:** medium, etwa 350 Zeilen mit Tests. Personenbezogene
  Daten behandelt das Item nicht.
- **Profil:** voll, weil sich ein Port ändert und das Item mehr als drei
  Verzeichnisse berührt (Produktinhaber, 2026-12-19).
