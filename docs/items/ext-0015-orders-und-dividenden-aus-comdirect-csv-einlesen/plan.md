---
schema: synapse/v1
type: plan
id: 'ext-0015'
title: 'Orders und Dividenden aus comdirect-CSV einlesen'
description: 'Drei Increments nach Verhalten: WKN am Wertpapier, Orders aus der Abrechnungen-CSV über eine Liste von Lesern, Dividenden aus der Umsätze-CSV.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-18T11:05:42+01:00'
sources:
- id: spec
  resource: docs/items/ext-0015-orders-und-dividenden-aus-comdirect-csv-einlesen/spec.md
  title: Spec ext-0015
- id: wireframe
  resource: docs/items/ext-0015-orders-und-dividenden-aus-comdirect-csv-einlesen/wireframe.html
  title: Wireframe ext-0015
increments:
- id: INC-1
  title: WKN am Wertpapier
  covers: [AC-6, AC-8]
  lines: 400
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/sqlite/*.py
  - src/orderbuch/adapters/pdf/*.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/*.html
  - tests/**
- id: INC-2
  title: Orders aus der Abrechnungen-CSV
  covers: [AC-1, AC-4, AC-5]
  lines: 500
  paths:
  - pyproject.toml
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/pdf/*.py
  - src/orderbuch/adapters/csv/*.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/*.html
  - src/orderbuch/main.py
  - tests/**
- id: INC-3
  title: Dividenden aus der Umsätze-CSV
  covers: [AC-2, AC-3, AC-4, AC-7]
  lines: 600
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/csv/*.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/*.html
  - tests/**
---

Drei Increments nach Verhalten (architect, 2026-12-18).

## Increments

### INC-1

**WKN am Wertpapier** (AC-6, AC-8).

- **Tests zuerst:**
  - `tests/integration/test_sqlite.py`: eine neue Datendatei hat die
    Spalte `wkn`, `SCHEMA_VERSION` ist 5, eine Datei mit Version 4 wird
    abgelehnt; `by_wkn` findet ein Wertpapier, zwei Wertpapiere ohne WKN
    sind erlaubt, zwei mit derselben WKN nicht.
  - `tests/unit/test_validation.py`: `check_wkn` nimmt leer und sechs
    Zeichen `[A-Z0-9]` (Kleinbuchstaben werden groß), lehnt anderes ab.
  - `tests/web/test_security_edit.py`: Feld „WKN“ im Formular, Änderung
    wird gespeichert, „Diese WKN gehört schon zu „…“.“ bei einer WKN
    eines anderen Wertpapiers.
  - `tests/unit/test_parse_settlement.py`: der PDF-Leser liefert die WKN
    aus der Zeile der Bezeichnung.
  - `tests/unit/test_import_orders.py`: „Übernehmen“ legt ein neues
    Wertpapier mit WKN an, trägt bei einem bekannten ohne WKN nach, lässt
    eine vorhandene abweichende WKN und trägt keine WKN eines anderen
    Wertpapiers nach.
  - Sie scheitern, weil Spalte, `wkn`-Felder und `check_wkn` fehlen.
- **Code:** `Security.wkn`, `Settlement.wkn`, `check_wkn`,
  `validate_security(..., wkn)`, `correct_security(..., wkn)`,
  `SecurityRepository.by_wkn`, Spalte `wkn TEXT UNIQUE`, `SCHEMA_VERSION
  = 5`, Feld in `_security_fields.html` und `SecurityFields`, WKN im
  PDF-Leser, `_store` mit WKN.
- **Prüfung:** `uv run poe check` scheitert am Test-Commit und ist am
  Tip grün. Von Hand: neue Datendatei anlegen, eine PDF einlesen, die
  WKN im Formular sehen.

### INC-2

**Orders aus der Abrechnungen-CSV** (AC-1, AC-4 für Orders, AC-5).

- **Tests zuerst:**
  - `tests/unit/test_parse_csv.py`: `parse_settlements` mit genau der
    Kopfzeile aus dem Abschnitt „Dateiformate“ der Spec, Zeichen für
    Zeichen, und erfundenen Zeilen in deren Aufbau (UTF-8 mit und ohne BOM, US-Zahlen, Kosten
    aus „Entgelt (Summe eigen und fremd)“, Ordernummer, WKN), Zeile in
    Fremdwährung und mit Bruchstücken als „Zeile N: …“.
  - `tests/integration/test_csv_reader.py`: `ComdirectCsvReader().read`
    gibt `None` für Bytes mit `%PDF`, „keine bekannte CSV der comdirect“
    für eine fremde CSV, eine Liste von `Settlement` für die
    Abrechnungen-CSV.
  - `tests/unit/test_import_orders.py`: `preview_import` mit zwei Lesern
    nimmt den ersten, der nicht `None` liefert; eine Order aus PDF und
    dieselbe aus CSV gibt „doppelt in der Auswahl“.
  - `tests/web/test_import.py`: Dateiauswahl nimmt `.pdf,.csv`; Vorschau
    mit der Zeile aus AC-1 und leerer Börse; Notiz „Ordernummer …“ nach
    „Übernehmen“.
  - Sie scheitern, weil `ImportReader`, die Liste der Leser und
    `adapters/csv` fehlen.
- **Code:** `SettlementReader` → `ImportReader` mit `list[ImportItem] |
  str | None` (der PDF-Leser gibt `[settlement]`, einen Grund oder
  `None` ohne `%PDF`); `Orderbook(..., import_readers=())`;
  `adapters/csv/comdirect.py` mit `ComdirectCsvReader` und
  `parse_settlements`; `main.py` übergibt beide Leser; `pyproject.toml`
  nennt `orderbuch.adapters.csv` im Unabhängigkeitsvertrag und `csv` im
  Verbotsvertrag (Sicherheitspfad); `accept` in `import.html`.
- **Prüfung:** `uv run poe check` scheitert am Test-Commit und ist am
  Tip grün. Von Hand: die echte Abrechnungen-CSV einlesen und die 31
  Orders gegen den Export prüfen.

### INC-3

**Dividenden aus der Umsätze-CSV** (AC-2, AC-3, AC-4 für Dividenden,
AC-7).

- **Tests zuerst:**
  - `tests/unit/test_parse_csv.py`: `parse_credits` mit erfundener
    Umsätze-CSV in Latin-1 nach dem Aufbau im Abschnitt „Dateiformate“
    der Spec, mit zwei Abschnitten und als Export nur mit „Umsätze
    Depot“ (leere Liste): Kupon-Zeile mit WKN,
    Datum aus „ERTRAEGNISGUTSCHRIFT VOM“, ohne dieses Datum der
    Buchungstag, Betrag, Referenz; andere Vorgänge, Kontostand und eine
    Überweisung mit erfundenem Namen und IBAN tauchen in keinem Ergebnis
    und keinem Grund auf (AC-7); Kupon-Zeile ohne WKN als „Zeile N:
    keine Dividende erkennbar“.
  - `tests/unit/test_imports.py`: Dividende über gespeicherte WKN, über
    eine Order der Auswahl mit neuem Wertpapier, „Wertpapier mit WKN X
    unbekannt“, Dubletten nach (ISIN, Datum, Betrag), „nicht
    übernehmbar“ bei Datum in der Zukunft.
  - `tests/unit/test_import_orders.py`: `import_orders` speichert die
    Dividende mit Notiz „Kupon Ref. …“ und ordnet erneut ein.
  - `tests/web/test_import.py`: Dividenden-Zeilen in der Vorschau nach
    Wireframe, versteckte Felder `wkn` und `amount` mit `kind=DIVIDEND`,
    Meldung „N übernommen, M abgewiesen.“.
  - Sie scheitern, weil `DividendCredit`, `parse_credits` und das
    Einordnen von Dividenden fehlen.
- **Code:** `DividendCredit`, `ImportItem`, `ImportStatus.UNKNOWN`,
  `ImportRow.item` und `security_name`; `classify` und
  `item_from_fields` für Dividenden; `parse_credits` und Erkennung der
  Umsätze-CSV; Speichern der Dividenden; Felder in `app.py` und
  `_import_preview.html`.
- **Prüfung:** `uv run poe check` scheitert am Test-Commit und ist am
  Tip grün. Von Hand: die echten Exporte und PDFs in eine neue
  Datendatei einlesen; die elf Kupon-Zeilen erscheinen mit Nettobetrag,
  A1JA1R hat 344 Stück, wenn die PDFs der Orders vor 2021 dabei sind.

## Risks

- **INC-1, Schema:** Danach lehnt das Orderbuch die bisherige
  Datendatei ab (ADR-0006); der Produktinhaber legt eine neue an.
- **INC-1, Konstruktor:** `Security` und `Settlement` bekommen ein Feld
  am Ende mit Vorgabe, damit die vielen Aufrufe bleiben.
- **INC-2, Umbenennung des Ports:** berührt PDF-Leser, `main.py` und
  Tests aus ext-0012; der Review prüft, dass dort nur die Umbenennung und
  die Liste der Leser hinzukommen.
- **INC-2, Sicherheitspfad:** `pyproject.toml` ändert nur Verträge von
  import-linter, keine Abhängigkeit.
- **INC-3, persönliche Daten:** Der Review prüft, dass aus der
  Umsätze-CSV nur `DividendCredit` den Adapter verlässt und Gründe nur
  Zeilennummern nennen.
- **INC-3, Größe:** etwa 600 Zeilen, gut die Hälfte Tests.
