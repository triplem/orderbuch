---
schema: synapse/v1
type: intent
id: 'ext-0012'
title: 'Orders aus comdirect-Abrechnungen (PDF) einlesen'
description: 'Eine Seite „Import“ liest mehrere Wertpapierabrechnungen der comdirect (PDF, Kauf und Verkauf) auf einmal, zeigt eine Vorschau mit abgewiesenen Dateien und Dubletten und speichert die Orders erst nach „Übernehmen“, nach Datum geordnet.'
profile: full
created: '2026-12-16T21:24:58+01:00'
blast_radius: {files: 18, directories: 9, interfaces: ['GET /import', 'POST /import/preview', 'POST /import', 'Abhängigkeit pypdf'], schemas: [], complexity: medium}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-16T21:24:58+01:00'
sources:
- id: samples-2026-12-15
  resource: Zwei Wertpapierabrechnungen der comdirect (Kauf 2026, Verkauf 2020) außerhalb des Repositorys, gesichtet 2026-12-15 und 2026-12-16
  title: Aufbau der Abrechnung „Wertpapierkauf“ und „Wertpapierverkauf“
---

## Goal

Ich als Anleger lese die Wertpapierabrechnungen der comdirect als PDF
ein, mehrere auf einmal, statt jede Order von Hand zu erfassen. Vor dem
Speichern sehe ich in einer Vorschau, welche Orders übernommen werden,
welche schon vorhanden sind und welche Dateien das Orderbuch nicht lesen
kann; erst „Übernehmen“ speichert.

## Value

Der CSV-Export der comdirect beginnt am 09.06.2021; ältere Orders fehlen
dort. Die Summe der Stücke von A1JA1R ergibt im Export 343, in den
Ertragsgutschriften 344, es gibt also Orders vor 2021, die nur als
Abrechnung vorliegen. Mit dem PDF-Import kommt der Bestand vollständig
ins Orderbuch, und Gewinn, Rendite und FIFO stimmen. Danach folgt der
CSV-Import (Item G) für die jüngeren Orders (Produktinhaber, 2026-12-15).

## Acceptance criteria

Die Beispiele nutzen erfundene Abrechnungen im Aufbau der comdirect;
keine Abrechnung des Produktinhabers kommt ins Repository.

**AC-1** Given die Depotübersicht, when ich den Link „Import“ wähle,
then öffnet sich die Seite „Import“ mit einer Dateiauswahl für mehrere
PDFs und der Schaltfläche „Vorschau“.

**AC-2** Given eine Kaufabrechnung zum Welt-ETF (IE00B4L5Y983) mit
Geschäftstag 12.03.2019, St. 20, Kurs EUR 50,10, Summe Entgelte EUR 5,90,
Ausführungsplatz XETRA und Ordernummer 000123456789-001, when ich sie
auswähle und „Vorschau“ wähle, then zeigt die Vorschau die Zeile „Kauf ·
Welt-ETF · 12.03.2019 · 20 St. · 50,10 € · Kosten 5,90 € · XETRA“ mit der
Marke „wird übernommen“, und das Orderbuch hat noch nichts gespeichert.

**AC-3** Given die Vorschau aus AC-2, when ich „Übernehmen“ wähle, then
speichert das Orderbuch alle Orders mit der Marke „wird übernommen“
zusammen, nach Geschäftstag geordnet, jede mit der Notiz „Ordernummer
000123456789-001“ ihrer Abrechnung, und die Seite meldet, wie viele
Orders übernommen und wie viele abgewiesen wurden, mit einem Link zur
Depotübersicht.

**AC-4** Given die ISIN einer Abrechnung ist im Orderbuch unbekannt,
when ich übernehme, then legt das Orderbuch das Wertpapier mit der
Bezeichnung aus der Abrechnung und dem Typ ETF an; die Vorschau markiert
es vorher als „neues Wertpapier“. Den Typ kann ich danach wie bisher
ändern (Produktinhaber, 2026-12-15).

**AC-5** Given eine Verkaufsabrechnung vom 28.10.2020 über 15 St. des
Welt-ETF mit Entgelten „6,40-“ und die Kaufabrechnung aus AC-2 in
derselben Auswahl, when ich übernehme, then speichert das Orderbuch den
Kauf und den Verkauf, der Verkauf hat Kosten von 6,40 €, und FIFO deckt
ihn mit dem Kauf. Lautet der Verkauf auf 30 St., deckt ihn der Bestand
auch zusammen mit der Auswahl nicht; die Vorschau zeigt ihn dann als
„nicht gedeckt: 20 St. vorhanden, 30 St. verkauft“ und übernimmt nur ihn
nicht, die übrigen Orders werden übernommen.

**AC-6** Given eine Order mit derselben ISIN, Art, demselben
Geschäftstag, derselben Stückzahl und demselben Kurs ist schon
gespeichert oder steht zweimal in der Auswahl, when ich die Vorschau
wähle, then zeigt sie die Order als „schon vorhanden“ oder „doppelt in
der Auswahl“, und „Übernehmen“ speichert sie nicht noch einmal; von einer
doppelten Order in der Auswahl wird die erste übernommen.

**AC-7** Given in der Auswahl ist eine Datei, die keine Wertpapierabrechnung
ist (etwa eine Ertragsgutschrift), eine mit Kurs in einer anderen Währung
als EUR, eine mit Bruchstücken (St. 1,234) oder eine, die keine lesbare
PDF ist, when ich die Vorschau wähle, then nennt die Vorschau den
Dateinamen mit „keine Wertpapierabrechnung“, „Kurs nicht in EUR“,
„Bruchstücke werden nicht unterstützt“ oder „keine lesbare PDF“, und die
übrigen Dateien werden normal gelesen.

**AC-8** Given eine Abrechnung mit Name, Anschrift, IBAN und
Depotnummer des Anlegers, when ich sie einlese und übernehme, then
speichert das Orderbuch die PDF nicht, und keine dieser Angaben steht in
der Datendatei, in der Vorschau, in einer Meldung oder im Log.

## Out of scope

- Dividenden aus Ertragsgutschriften (PDF); sie nennen den Betrag nur vor
  Steuer. Dividenden kommen netto mit dem CSV-Import (Item G).
- Umrechnung von Kursen in anderen Währungen nach EUR.
- Bruchstücke, etwa aus Sparplänen.
- Steuern aus der Steuermitteilung der Abrechnung.
- Der CSV-Import (Item G) und Abrechnungen anderer Banken.
- Einen Import als Ganzes rückgängig machen; einzelne Orders lassen sich
  wie bisher korrigieren und löschen.

(Produktinhaber, 2026-12-16)

## Blast radius

- **Dateien** (etwa 18 in 9 Verzeichnissen):
  - `domain/model.py` (gelesene Abrechnung, Ergebnis der Vorschau),
    `domain/ports.py` (Port zum Lesen einer Abrechnung);
  - `application/orderbook.py` (Vorschau und Übernahme mit Dubletten
    und FIFO-Deckung);
  - `adapters/pdf/comdirect.py` neu (pypdf);
  - `adapters/web/app.py`, neu `templates/import.html` und
    `templates/_import_preview.html`, `templates/depot.html` (Link);
  - `main.py` (baut den Leser), `vulture_allowlist.py`;
  - `pyproject.toml` und `uv.lock` (Abhängigkeit pypdf);
  - Tests unter `tests/unit/`, `tests/integration/` und `tests/web/`.
- **Schnittstellen:** die Routen `GET /import`, `POST /import/preview`
  und `POST /import`; die neue Abhängigkeit pypdf (die Spec begründet
  sie; ADR-0001 nannte bisher pdfplumber).
- **Schemata:** keine; Orders und Wertpapiere haben alle nötigen Felder.
- **Sicherheitspfade:** `pyproject.toml` und `uv.lock` sind
  Paketmanager-Konfiguration.
- **Komplexität:** medium. Das Item verarbeitet personenbezogene Daten:
  Abrechnungen nennen Name, Anschrift, IBAN und Depotnummer.
- **Profil:** voll, weil das Item Schnittstellen ändert und
  personenbezogene Daten verarbeitet.
