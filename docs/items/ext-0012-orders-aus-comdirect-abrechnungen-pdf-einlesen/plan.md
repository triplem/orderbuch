---
schema: synapse/v1
type: plan
id: 'ext-0012'
title: 'Orders aus comdirect-Abrechnungen (PDF) einlesen'
description: 'Zwei Increments nach Verhalten: Abrechnungen mit pypdf lesen, dann die Seite Import mit Vorschau und Übernehmen.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-16T21:49:30+01:00'
sources:
- id: spec
  resource: docs/items/ext-0012-orders-aus-comdirect-abrechnungen-pdf-einlesen/spec.md
  title: Spec ext-0012
- id: wireframe
  resource: docs/items/ext-0012-orders-aus-comdirect-abrechnungen-pdf-einlesen/wireframe.html
  title: Wireframe ext-0012
increments:
- id: INC-1
  title: Abrechnungen lesen
  covers: [AC-7, AC-8]
  lines: 350
  paths:
  - pyproject.toml
  - uv.lock
  - vulture_allowlist.py
  - src/orderbuch/domain/model.py
  - src/orderbuch/domain/ports.py
  - src/orderbuch/adapters/pdf/*.py
  - tests/**
- id: INC-2
  title: Vorschau und Übernehmen
  covers: [AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8]
  lines: 900
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/*.html
  - src/orderbuch/main.py
  - tests/**
---

Zwei Increments statt drei, damit Vorschau und Übernehmen zusammen
geprüft werden (architect, 2026-12-16).

## Increments

### INC-1

**Abrechnungen lesen** (AC-7, AC-8). Der Leser für comdirect-Abrechnungen
nach Spec, noch ohne Seite.

- **Tests zuerst:**
  - `tests/pdf_writer.py`: eine Hilfsfunktion `write_pdf(lines) -> bytes`,
    die eine einseitige PDF mit Helvetica schreibt, je Eintrag eine
    Textzeile an fester Position, ohne neue Abhängigkeit (ADR-0004).
  - `tests/unit/test_parse_settlement.py`: `parse_settlement` mit
    erfundenem Text im Aufbau der Spec: Kauf aus AC-2 mit allen Feldern
    (Ordernummer, Geschäftstag, Börse, Bezeichnung, ISIN, Stück, Kurs,
    Kosten), Verkauf mit „6,40-“ (Kosten 6,40), Zeilen in umgekehrter
    Reihenfolge wie bei pypdf, fehlende Zeile „Summe Entgelte“ (Kosten
    0,00), und die Gründe aus AC-7: keine Wertpapierabrechnung (auch bei
    fehlendem Pflichtfeld), Kurs nicht in EUR, Bruchstücke.
  - `tests/integration/test_comdirect.py`: `ComdirectReader().read` mit
    PDFs aus `write_pdf` liefert die `Settlement` aus AC-2; Bytes ohne
    PDF und eine abgeschnittene PDF geben „keine lesbare PDF“; eine
    Abrechnung mit erfundenem Namen, Anschrift, IBAN und Depotnummer gibt
    eine `Settlement`, in deren `repr` keine dieser Angaben steht (AC-8).
  - Sie scheitern, weil `Settlement`, `SettlementReader` und
    `adapters/pdf/comdirect.py` fehlen.
- **Code:**
  - `pypdf` in `dependencies` von `pyproject.toml`, `uv.lock` neu
    gesperrt; `pypdf` in die `forbidden_modules` des Verbotsvertrags.
    Beides ist Paketmanager-Konfiguration, ein Sicherheitspfad.
  - `Settlement` in `domain/model.py`, `SettlementReader` in
    `domain/ports.py`.
  - `adapters/pdf/comdirect.py` mit `extract_text`, `parse_settlement`
    und `ComdirectReader`; Ausnahmen von pypdf werden zu „keine lesbare
    PDF“, ohne ihren Text weiterzugeben.
- **Prüfung:** `uv run poe check` scheitert am Test-Commit und ist am
  Tip grün. Von Hand nach dem Merge: die Person liest ihre echten
  Abrechnungen außerhalb des Repositorys mit `ComdirectReader` und
  vergleicht die Felder.

### INC-2

**Vorschau und Übernehmen** (AC-1 bis AC-8). Die Seite „Import“ nach
Spec und Wireframe.

- **Tests zuerst:**
  - `tests/conftest.py`: ein Fake-Leser, der Dateinamen auf `Settlement`
    oder einen Grund abbildet.
  - `tests/unit/test_imports.py`: `classify` mit Dubletten gegen
    gespeicherte Orders und innerhalb der Auswahl (die erste wird
    übernommen), Deckung eines Verkaufs durch einen Kauf derselben
    Auswahl, „nicht gedeckt: 20 St. vorhanden, 30 St. verkauft“ und der
    Text für einen gespeicherten späteren Verkauf (Q1 der Spec), Marke
    „neues Wertpapier“.
  - `tests/unit/test_import_orders.py`: `preview_import` schreibt nichts;
    `import_orders` legt unbekannte Wertpapiere als ETF an, speichert
    nach Geschäftstag mit Notiz „Ordernummer …“, ordnet erneut ein (eine
    inzwischen gespeicherte Zeile zählt als abgewiesen) und speichert bei
    fehlerhaften Feldern nichts.
  - `tests/web/test_import.py`: Link „Import“ im Depot, leere Seite mit
    Dateiauswahl `multiple`, Vorschau mit den Zeilen aus AC-2 und den
    Gründen aus AC-7, mehr als 50 Dateien und eine Datei über 5 MB (Q2
    der Spec), versteckte Felder nur für Zeilen „wird übernommen“,
    „Übernehmen“ mit Ergebnis „N Orders übernommen, M abgewiesen“ und
    Link zur Depotübersicht, 409 ohne Leser, ganze Seite ohne htmx.
  - Ein Web-Test mit einer PDF aus `write_pdf` und dem echten
    `ComdirectReader` von der Vorschau bis zur gespeicherten Order.
  - Sie scheitern, weil `classify`, `preview_import`, `import_orders` und
    die Routen fehlen.
- **Code:**
  - `ImportStatus`, `ImportRow`, `Unread`, `ImportPreview`,
    `ImportResult` in `domain/model.py`; `domain/imports.py` mit
    `classify` und `settlement_from_fields`.
  - `Orderbook(..., settlement_reader=None)` mit `can_import`,
    `preview_import` und `import_orders`.
  - Routen `GET /import`, `POST /import/preview`, `POST /import`;
    Templates `import.html` und `_import_preview.html`; Link in
    `depot.html`; `main.py` baut `ComdirectReader()`.
- **Prüfung:** `uv run poe check` scheitert am Test-Commit und ist am
  Tip grün. Von Hand nach dem Merge: die Person liest ihre Abrechnungen
  über die Seite ein und prüft Vorschau, Dubletten und Bestand.

## Risks

- **INC-1, Layout:** Nur zwei echte Abrechnungen sind gesichtet; ältere
  können anders aussehen. Die Handprobe nach INC-1 liest alle vorhandenen
  Abrechnungen, bevor INC-2 startet; Abweichungen kommen als Fix vor
  INC-2.
- **INC-1, Sicherheitspfad:** `pyproject.toml` und `uv.lock` ändern sich;
  der Review prüft, dass nur `pypdf` dazukommt.
- **INC-1, PDF-Schreiber:** pypdf muss die erzeugten PDFs so lesen wie
  echte; der Integrationstest prüft genau das.
- **INC-2, Größe:** etwa 900 Zeilen, davon gut die Hälfte Tests; der
  Review dauert länger als bei den bisherigen Increments.
- **INC-2, persönliche Daten:** Der Review prüft, dass weder Dateiinhalt
  noch Text von pypdf in eine Meldung, ein Log oder ein verstecktes Feld
  gelangt.
