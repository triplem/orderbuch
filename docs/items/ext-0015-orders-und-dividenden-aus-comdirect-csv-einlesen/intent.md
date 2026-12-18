---
schema: synapse/v1
type: intent
id: 'ext-0015'
title: 'Orders und Dividenden aus comdirect-CSV einlesen'
description: 'Die Seite „Import“ liest neben PDFs auch die CSV-Exporte der comdirect: Orders aus der Abrechnungen-CSV und Netto-Dividenden aus den Kupon-Zeilen der Umsätze-CSV, die ihr Wertpapier über die neue WKN am Wertpapier finden.'
profile: full
created: '2026-12-18T08:06:47+01:00'
blast_radius: {files: 22, directories: 10, interfaces: ['POST /import (Zeilen für Dividenden)', 'Formular Wertpapier (Feld WKN)'], schemas: ['Tabelle security: Spalte wkn, SCHEMA_VERSION 5'], complexity: medium}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-18T08:06:47+01:00'
sources:
- id: samples-2026-12-15
  resource: CSV-Exporte der comdirect (Abrechnungen, Umsätze) außerhalb des Repositorys, gesichtet 2026-12-15 und 2026-12-18
  title: Aufbau der Abrechnungen-CSV und der Umsätze-CSV
- id: ext-0012
  resource: docs/items/ext-0012-orders-aus-comdirect-abrechnungen-pdf-einlesen/intent.md
  title: PDF-Import mit Vorschau
---

## Goal

Ich als Anleger lese die CSV-Exporte der comdirect über dieselbe Seite
„Import“ ein wie die PDF-Abrechnungen: aus der Abrechnungen-CSV alle
Orders seit dem 09.06.2021 und aus der Umsätze-CSV die Dividenden netto,
wie sie auf dem Verrechnungskonto gutgeschrieben wurden. Die Vorschau
zeigt Orders und Dividenden gemeinsam, mit Dubletten und Gründen, und
erst „Übernehmen“ speichert.

## Value

Mit ext-0012 kommen die älteren Orders aus PDFs; die jüngeren und alle
Dividenden fehlen noch. Die Ertragsgutschriften als PDF nennen nur den
Betrag vor Steuer, die Umsätze-CSV den Nettobetrag, der für die
Gesamtrendite zählt. Damit ist das Depot vollständig, ohne Orders und
Dividenden von Hand zu erfassen (Produktinhaber, 2026-12-15).

## Acceptance criteria

Die Beispiele nutzen erfundene Zeilen im Aufbau der comdirect; keine
Datei des Produktinhabers kommt ins Repository.

**AC-1** Given eine Abrechnungen-CSV mit der Zeile Kauf des Welt-ETF
(IE00B4L5Y983, WKN A0RPWH) vom 09.06.2021, Stücke 87.000, Kurs 112.420,
Entgelt -43.49, Ordernummer 0000226782881, when ich sie auswähle und
„Vorschau“ wähle, then zeigt die Vorschau „Kauf · Welt-ETF · 09.06.2021 ·
87 St. · 112,42 € · Kosten 43,49 €“ mit leerer Börse und der Marke „wird
übernommen“; nach „Übernehmen“ hat die Order die Notiz „Ordernummer
0000226782881“, und ein neues Wertpapier bekommt Bezeichnung, ISIN, WKN
und den Typ ETF.

**AC-2** Given eine Umsätze-CSV mit einer Kupon-Zeile, deren Buchungstext
„ERTRAEGNISGUTSCHRIFT VOM 11.12.26“ und die WKN A0RPWH nennt, mit Umsatz
1,75, und der Welt-ETF hat die WKN A0RPWH, when ich die Vorschau wähle,
then zeigt sie „Dividende · Welt-ETF · 11.12.2026 · 1,75 €“ mit „wird
übernommen“, und „Übernehmen“ speichert diese Dividende. Nennt der
Buchungstext kein Datum der Gutschrift, gilt der Buchungstag
(Produktinhaber, 2026-12-18).

**AC-3** Given eine Kupon-Zeile mit einer WKN, die kein Wertpapier im
Orderbuch und keine Order derselben Auswahl trägt, when ich die Vorschau
wähle, then trägt die Zeile „Wertpapier mit WKN A0HGV0 unbekannt“ und
wird nicht übernommen. Legt eine Order derselben Auswahl das Wertpapier
mit dieser WKN an, gehört die Dividende zu ihm.

**AC-4** Given eine Dividende mit derselben ISIN, demselben Datum und
demselben Betrag ist schon gespeichert oder steht zweimal in der
Auswahl, when ich die Vorschau wähle, then trägt sie „schon vorhanden“
oder „doppelt in der Auswahl“. Für Orders gilt die Regel aus ext-0012
AC-6 auch zwischen einer PDF und einer CSV derselben Auswahl.

**AC-5** Given eine Auswahl mit PDFs und CSVs, when ich die Vorschau
wähle, then erkennt das Orderbuch die Art jeder Datei an ihrem Inhalt;
eine CSV, die weder Abrechnungen noch Umsätze der comdirect ist, steht
unter „Nicht gelesen“ mit „keine bekannte CSV der comdirect“. Zeilen der
Umsätze außer „Kupon“ (Depotentgelt, Überweisungen, Wertpapierumsätze,
Kontostand) übergeht es ohne Meldung (Produktinhaber, 2026-12-18).

**AC-6** Given ein Wertpapier, when ich „Wertpapier ändern“ öffne, then
zeigt das Formular das Feld „WKN“ und speichert eine Änderung; eine WKN,
die schon zu einem anderen Wertpapier gehört, weist es mit „Diese WKN
gehört schon zu „…“.“ ab. Der PDF-Import speichert die WKN der
Abrechnung bei einem neuen Wertpapier mit.

**AC-7** Given eine Umsätze-CSV mit Kontostand, Überweisungen, Namen und
IBAN, when ich sie einlese und übernehme, then gelangen nur Datum, WKN,
Betrag und die Referenz der Bank („Ref. …“) der Kupon-Zeilen ins
Orderbuch; keine andere Angabe steht in
der Datendatei, der Vorschau, einer Meldung oder dem Log, und keine
Datei wird gespeichert.

**AC-8** Given eine Datendatei aus der Zeit vor diesem Item, when ich das
Orderbuch starte, then lehnt es sie mit „Datendatei … hat ein älteres
Format; bitte neu anlegen.“ ab (ADR-0006); eine neue Datendatei hat das
Feld WKN.

## Out of scope

- Die Wertpapierumsätze der Umsätze-CSV; Orders kommen aus der
  Abrechnungen-CSV und aus PDFs.
- Steuern, Bruttobeträge und Ertragsgutschriften als PDF.
- Kurse in anderen Währungen, Bruchstücke, Exporte anderer Banken.
- Eine Umwandlung älterer Datendateien.
- Die Beschreibung in `README.md`; sie folgt mit dem Plan, wenn er sie
  nennt.

(Produktinhaber, 2026-12-18)

## Blast radius

- **Dateien** (etwa 22 in 10 Verzeichnissen):
  - `domain/model.py` (WKN am Wertpapier, Dividenden im Import),
    `domain/imports.py`, `domain/validation.py` (Prüfung der WKN),
    `domain/ports.py`;
  - `application/orderbook.py` (Vorschau und Übernahme mit Dividenden);
  - ein neuer Adapter für die CSV der comdirect,
    `adapters/pdf/comdirect.py` (WKN);
  - `adapters/sqlite/database.py` und `repositories.py` (Spalte `wkn`);
  - `adapters/web/app.py`, `templates/import.html`,
    `templates/_import_preview.html`, `templates/_security_fields.html`;
  - `main.py`, `pyproject.toml` (Unabhängigkeitsvertrag nennt den neuen
    Adapter), `vulture_allowlist.py`;
  - Tests unter `tests/unit/`, `tests/integration/` und `tests/web/`.
- **Schnittstellen:** `POST /import` bekommt Zeilen für Dividenden; das
  Formular des Wertpapiers das Feld `wkn`.
- **Schemata:** Tabelle `security` bekommt die Spalte `wkn`;
  `SCHEMA_VERSION` steigt auf 5; ältere Datendateien werden nach
  ADR-0006 abgelehnt.
- **Sicherheitspfade:** `pyproject.toml` (Vertrag von import-linter).
- **Komplexität:** medium. Das Item verarbeitet personenbezogene Daten:
  die Umsätze-CSV nennt Kontostand, Überweisungen, Namen und IBAN.
- **Profil:** voll, weil sich ein Schema und Schnittstellen ändern und
  personenbezogene Daten verarbeitet werden.
