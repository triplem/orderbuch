---
schema: synapse/v1
type: intent
id: 'ext-0011'
title: 'Kurse bei EODHD abrufen'
description: 'Eine Schaltfläche im Depot holt bei EODHD den letzten Schlusskurs jeder offenen Position, beim ersten Mal dazu die Tageskurse eines Jahres, und speichert sie als abgerufene Kurse neben den manuellen.'
profile: full
created: '2026-12-15T21:04:57+01:00'
blast_radius: {files: 20, directories: 9, interfaces: ['EODHD-API (ausgehend, eodhd.com)', 'POST /prices/fetch', 'Option --eodhd-key'], schemas: ['Tabelle price: source FETCHED, SCHEMA_VERSION 4'], complexity: medium}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-15T21:05:00+01:00'
sources:
- id: research-2026-12-15
  resource: Recherche zu Kursquellen ohne und mit Schlüssel, 2026-12-15
  title: Stooq, Tradegate, Yahoo, EODHD, Marketstack im Vergleich
- id: probe-2026-12-15
  resource: Zwei Abrufe mit dem kostenlosen Schlüssel, 2026-12-15
  title: /api/eod/SAP.XETRA und /api/search/DE0007164600 liefern Daten
---

## Goal

Ich als Anleger hole mit einer Schaltfläche „Kurse abrufen“ in der
Depotübersicht den letzten Schlusskurs jeder offenen Position bei EODHD,
statt ihn von Hand einzutragen. Beim ersten Abruf eines Wertpapiers
kommen die Tageskurse des letzten Jahres dazu, damit Kursverlauf und
Auswertung sofort gefüllt sind. Nach dem Abruf sehe ich je Wertpapier,
welcher Kurs gespeichert wurde oder warum keiner.

## Value

Bisher bewertet das Orderbuch eine Position mit dem Kurs ihrer jüngsten
Order oder einem manuellen Kurs; beide veralten, und der Kursverlauf
bleibt lückenhaft. Eine Recherche am 2026-12-15 fand keine verlässliche
Quelle ohne Schlüssel, die automatische Abrufe erlaubt; der kostenlose
Tarif von EODHD (20 Abrufe am Tag) liefert Xetra-Kurse und sucht per
ISIN, beides am 2026-12-15 mit dem Schlüssel des Produktinhabers
geprüft. Für ein privates Depot reichen 20 Abrufe (Produktinhaber,
2026-12-15).

## Acceptance criteria

Die Beispiele nutzen den Welt-ETF (IE00B4L5Y983) aus ext-0002 als offene
Position; die Antworten von EODHD sind im Test nachgebaut, die Uhr steht
auf dem 15.12.2026.

**AC-1** Given ein Depot mit offenen Positionen und eine lesbare
Schlüsseldatei, when ich die Depotübersicht öffne, then steht dort die
Schaltfläche „Kurse abrufen“. Fehlt die Schlüsseldatei, ist die
Schaltfläche gesperrt, und daneben steht „Kein Schlüssel für EODHD: `<Pfad>` fehlt.“ mit dem Pfad, den das
Orderbuch liest.

**AC-2** Given die Suche von EODHD liefert für IE00B4L5Y983 einen
Eintrag an XETRA in EUR mit Schlusskurs 98,76 vom 14.12.2026 und einen
an LSE in GBP, when ich „Kurse abrufen“ wähle, then speichert das
Orderbuch 98,76 € vom 14.12.2026 als abgerufenen Kurs, die
Depotübersicht bewertet den Welt-ETF damit, und über der Tabelle steht
„Welt-ETF: 98,76 € vom 14.12.2026“.

**AC-3** Given für den Welt-ETF gibt es noch keinen abgerufenen Kurs,
when ich „Kurse abrufen“ wähle, then speichert das Orderbuch zusätzlich
die Tagesschlusskurse des letzten Jahres von derselben Börse, und der
Kursverlauf der Position zeigt sie. Beim nächsten Abruf holt es nur den
letzten Schlusskurs, einen Abruf je Wertpapier.

**AC-4** Given die Suche liefert keinen Eintrag an XETRA, aber einen an
einer anderen Börse in EUR, when ich abrufe, then nimmt das Orderbuch
den ersten Eintrag in EUR. Liefert sie keinen Eintrag in EUR, steht dort
„Welt-ETF: kein Kurs in EUR gefunden“; liefert sie gar keinen, steht
dort „Welt-ETF: bei EODHD nicht gefunden“. In beiden Fällen speichert
das Orderbuch nichts für dieses Wertpapier und ruft die übrigen weiter
ab.

**AC-5** Given am selben Tag gibt es einen manuellen, einen abgerufenen
Kurs und den Kurs einer Order, when ich die Position ansehe, then gilt
der manuelle; ohne manuellen gilt der abgerufene vor dem der Order. Der
aktuelle Kurs trägt die Marke „manuell“, „abgerufen“ oder „Order“
(Produktinhaber, 2026-12-15).

**AC-6** Given EODHD meldet das Tageslimit, lehnt den Schlüssel ab oder
ist nicht erreichbar, when ich abrufe, then bricht der Abruf ab, über der
Tabelle steht „Abruf abgebrochen: `<Grund>`“, die bis dahin geholten Kurse
bleiben gespeichert, und die Wertpapiere ohne Kurs sind genannt.

**AC-7** Given eine geschlossene Position, when ich abrufe, then ruft
das Orderbuch für sie nichts ab.

**AC-8** Given ich starte das Orderbuch mit `--eodhd-key <pfad>`, when
ich abrufe, then liest es den Schlüssel aus dieser Datei; ohne die
Option aus `~/.config/orderbuch/eodhd.key`. Der Schlüssel steht nie in
der Datendatei, im Log, in einer Meldung oder einer Seite.

## Out of scope

- Umrechnung von Kursen in USD, GBP oder anderen Währungen in EUR.
- Ein automatischer oder zeitgesteuerter Abruf.
- Kurse während des Handelstags; nur Tagesschlusskurse.
- Eine zweite Kursquelle neben EODHD.
- Abrufe für geschlossene Positionen.
- Die Eingabe oder Änderung des Schlüssels über die Oberfläche.

(Produktinhaber, 2026-12-15)

## Blast radius

- **Dateien** (etwa 20 in 9 Verzeichnissen):
  - `domain/model.py` (Herkunft „abgerufen“), `domain/ports.py` (Port für
    die Kursquelle, gespeicherte abgerufene Kurse),
    `domain/valuation.py` (Vorrang am selben Tag);
  - `application/orderbook.py` (Abruf je offener Position);
  - `adapters/prices/` neu (EODHD), `adapters/sqlite/database.py` und
    `repositories.py`;
  - `adapters/web/app.py`, `templates/depot.html`, neu `templates/_depot_body.html`,
    `templates/_position_body.html`; `main.py` (Option, Schlüsseldatei);
  - Tests unter `tests/unit/`, `tests/integration/` und `tests/web/`.
- **Schnittstellen:** ausgehend die API von EODHD (`/api/search`,
  `/api/eod`); die Route `POST /prices/fetch`; die Option `--eodhd-key`.
- **Schemata:** die Tabelle `price` erlaubt in `source` zusätzlich
  `FETCHED`; `SCHEMA_VERSION` steigt auf 4. Nach ADR-0006 lehnt das
  Orderbuch ältere Datendateien danach mit einer Meldung ab; vorhandene
  Testdateien müssen neu angelegt werden.
- **Sicherheitspfade:** keine; `[sandbox] hosts` bleibt, weil Build und
  Lauf EODHD nie erreichen (ADR-0008). Der Schlüssel liegt außerhalb
  des Repositorys und der Sandbox.
- **Komplexität:** medium. Personenbezogene Daten behandelt das Item
  nicht; der Schlüssel ist ein Geheimnis.
- **Profil:** voll, weil das Item eine Schnittstelle und ein Schema
  ändert.
