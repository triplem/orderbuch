---
schema: synapse/v1
type: plan
id: 'ext-0002'
title: 'Durchstich: Kauf, Kurs und Gewinn'
description: 'Vier Increments nach Verhalten: Kauf erfassen, Bewertung je Order und Position, Kurs manuell eintragen, Depotübersicht; jedes steht auf den vorherigen und lässt den Build grün.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-08T19:51:49+01:00'
sources:
- id: spec
  resource: docs/items/ext-0002-durchstich-kauf-kurs-und-gewinn/spec.md
  title: Spec ext-0002
- id: wireframe
  resource: docs/items/ext-0002-durchstich-kauf-kurs-und-gewinn/wireframe.html
  title: Wireframe ext-0002
increments:
- id: INC-1
  title: Kauf erfassen
  covers: [AC-1, AC-2, AC-3, AC-9]
  lines: 1600
  paths:
  - pyproject.toml
  - uv.lock
  - vulture_allowlist.py
  - src/orderbuch/main.py
  - src/orderbuch/domain/model.py
  - src/orderbuch/domain/validation.py
  - src/orderbuch/domain/ports.py
  - src/orderbuch/domain/valuation.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/sqlite/*.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/**
  - src/orderbuch/adapters/web/static/htmx.min.js
  - tests/conftest.py
  - tests/unit/**
  - tests/integration/**
  - tests/web/**
- id: INC-2
  title: Bewertung je Order und Position
  covers: [AC-5, AC-6, AC-7]
  lines: 500
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/valuation.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/format.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
- id: INC-3
  title: Kurs manuell eintragen
  covers: [AC-4]
  lines: 500
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/model.py
  - src/orderbuch/domain/validation.py
  - src/orderbuch/domain/ports.py
  - src/orderbuch/domain/valuation.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/sqlite/*.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/integration/**
  - tests/web/**
- id: INC-4
  title: Depotübersicht
  covers: [AC-8]
  lines: 400
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/valuation.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
---

## Increments

Schnitt nach Verhalten und Größen (architect, 2026-12-08). Jedes Increment
beginnt mit einem Commit, das nur Dateien unter `tests/**` ändert und an
dem `uv run poe check` scheitert; an der Spitze ist der Build grün. Typen,
Signaturen und Aufrufketten stehen im Program design der Spec.

### INC-1

**Kauf erfassen** (AC-1, AC-2, AC-3, AC-9).

**Tests zuerst.**

- `tests/unit/test_validation.py`: `is_valid_isin` (gültig
  `IE00B4L5Y983`, falsche Prüfziffer, falsches Format); `parse_decimal`
  mit Komma, Punkt und beiden Zeichen (ADR-0005); `parse_quantity`
  lehnt `0,5`, `0` und `-1` ab (AC-3); `validate_purchase` mit fester
  `Clock` lehnt Datum in der Zukunft, Kurs ≤ 0 und Kosten < 0 ab und
  nennt je Feld den Grund (AC-2).
- `tests/unit/test_valuation.py`: Einstand einer Order = n·k + c, für
  Order 1 des Beispiels 1.001,00 € (AC-1).
- `tests/integration/test_sqlite.py`: Wertpapier und Kauf in eine
  temporäre Datei schreiben, Verbindung schließen, neu öffnen, beides
  unverändert lesen (AC-9); doppelte ISIN wird abgewiesen; Beträge kommen
  als exakt gleicher `Decimal` zurück.
- `tests/web/test_kauf.py` mit TestClient: `GET /kauf` zeigt das Formular;
  `GET /kauf/neues-wertpapier` liefert die Felder Name, Typ, ISIN;
  `POST /kauf` mit neuem Wertpapier antwortet mit `HX-Redirect` auf
  `/positionen/{id}`, ohne `HX-Request` mit 303; die Positionsseite zeigt
  die Order mit Einstand; beim nächsten `GET /kauf` ist das Wertpapier
  auswählbar (AC-1); ungültige Eingaben liefern das Formular mit den
  Meldungen aus dem Wireframe und speichern nichts (AC-2, AC-3).
- `tests/unit/test_main.py`: `default_data_path` mit und ohne
  `XDG_DATA_HOME`; nicht öffnbare Datei führt zu Exit 2.

Sie scheitern, weil Modell, Validierung, Repositories, App und die
Optionen von `main` fehlen.

**Code.** `pyproject.toml` und `uv.lock` mit fastapi, uvicorn, jinja2,
python-multipart, Dev httpx; `domain/model.py`, `validation.py`,
`ports.py`, `valuation.py` (nur Einstand); `application/orderbook.py`
mit `record_purchase`, `securities`, `position` (Orders mit Einstand);
`adapters/sqlite/` mit `open_database` (Tabellen `security`, `trade`,
`user_version` 1) und `SqliteUnitOfWork`; `adapters/web/app.py`,
Templates `base`, `kauf`, `_kauf_form`, `_neues_wertpapier`, `position`;
`static/htmx.min.js` (htmx 2, 0BSD); `/` leitet auf `/kauf`; `main.py`
mit `--data`, `--port`, Start auf 127.0.0.1; Routen in
`vulture_allowlist.py`.

**Verifikation.** `uv run poe check` grün. Von Hand: `uv run orderbuch
--data $TMPDIR/test.db`, im Browser einen Kauf mit neuem Wertpapier
erfassen, Server beenden, neu starten, Order ist noch da.

### INC-2

**Bewertung je Order und Position** (AC-5, AC-6, AC-7).

**Tests zuerst.**

- `tests/unit/test_valuation.py`: `current_price` ohne manuelle Kurse
  liefert den Kaufkurs der jüngsten Order mit Herkunft „Order“ (AC-5);
  `value_order` für beide Beispielorders bei 130,00 € (AC-6);
  `value_position` ergibt 15 Stück, Ø 106,80, 1.602,00, 1.950,00, 348,00,
  21,72 % (AC-7), geprüft auf `Decimal` vor der Rundung.
- `tests/unit/test_format.py`: `eur` und `pct` runden kaufmännisch und
  schreiben deutsch (1.001,00; 29,87; ,xx5 rundet auf).
- `tests/web/test_position.py`: Positionsseite mit den beiden
  Beispielorders und ohne manuellen Kurs. Der aktuelle Kurs ist 120,00 €
  mit Herkunft „Order“ (AC-5). Order 1 zeigt 1.001,00 / 1.200,00 / 199,00 €
  / 19,88 %, Order 2 zeigt 601,00 / 600,00 / −1,00 € / −0,17 %, die Position
  15 Stück, Ø 106,80, 1.602,00 / 1.800,00 / 198,00 € / 12,36 %. Die neueste
  Order steht oben. Die Werte bei 130,00 € (AC-6, AC-7) prüfen hier die
  Unit-Tests; im Web prüft sie INC-3, sobald sich ein Kurs eintragen lässt.

Sie scheitern, weil `current_price`, `value_order`, `value_position` und
`format.py` fehlen.

**Code.** `domain/valuation.py` vollständig für Order und Position,
`current_price` nur aus Orders; `Orderbook.position` liefert
`PositionValue`; `adapters/web/format.py` mit Jinja-Filtern `eur`, `pct`;
Template `position` mit Kennzahlen nach Wireframe Bildschirm 3.

**Verifikation.** `uv run poe check` grün; von Hand die Positionsseite
gegen das Wireframe.

### INC-3

**Kurs manuell eintragen** (AC-4).

**Tests zuerst.**

- `tests/unit/test_valuation.py`: `current_price` mit manuellen Kursen:
  jüngstes Datum gewinnt; am selben Tag schlägt „manuell“ den Orderkurs;
  ein späterer Orderkurs schlägt einen älteren manuellen Kurs.
- `tests/unit/test_validation.py`: `validate_price` lehnt Datum in der
  Zukunft und Kurs ≤ 0 ab.
- `tests/integration/test_sqlite.py`: `upsert_manual` zweimal am selben
  Tag hinterlässt eine Zeile mit dem zweiten Kurs; Wiederöffnen behält sie.
- `tests/web/test_kurs.py`: `POST /positionen/{id}/kurs` mit 130,00 €
  liefert das Fragment mit aktuellem Kurs 130,00 €, Datum und „manuell“,
  und die Werte aus AC-6 und AC-7; ohne `HX-Request` 303 auf die
  Positionsseite; ungültige Eingaben liefern Meldungen.

Sie scheitern, weil Tabelle `price`, `PriceRepository`, `validate_price`
und die Route fehlen.

**Code.** `ManualPrice` in `model.py`, `PriceRepository` in `ports.py`,
`validate_price`, `current_price` mit manuellen Kursen; Tabelle `price` in
`open_database`; `Orderbook.record_price`; Route und Fragment
`_position_body` mit Kursformular.

**Verifikation.** `uv run poe check` grün; von Hand einen Kurs eintragen,
zweimal am selben Tag, Anzeige prüfen.

### INC-4

**Depotübersicht** (AC-8).

**Tests zuerst.**

- `tests/unit/test_valuation.py`: `value_depot` mit dem Welt-ETF des
  Beispiels und einer zweiten Position (20 Stück, Einstand 1.000,00,
  Kurs 45,00) ergibt Summen 2.602,00 / 2.850,00 / 248,00 und 9,53 %, nicht
  den Mittelwert 5,86 %; Positionen nach Name sortiert.
- `tests/web/test_depot.py`: `GET /` zeigt die Tabelle mit Summenzeile nach
  Wireframe Bildschirm 1 und ohne Käufe den leeren Zustand aus Bildschirm
  1b; Navigation zu „Kauf erfassen“.

Sie scheitern, weil `value_depot`, `Orderbook.depot` und die Depotseite
fehlen; `/` leitet noch auf `/kauf`.

**Code.** `value_depot`, `Orderbook.depot`; Route `/` und Template
`depot`; Navigation in `base`.

**Verifikation.** `uv run poe check` grün; von Hand zwei Wertpapiere
erfassen und die Depotsumme gegen die Positionsseiten rechnen.

## Risks

1. **INC-1, Abhängigkeiten:** fastapi und python-multipart müssen
   Python 3.14 tragen; schlägt `uv lock` fehl, steht INC-1, bis ein ADR
   die Version ändert.
2. **INC-1, htmx-Datei:** die Datei kommt von außen. Dafür steht
   `unpkg.com` in `[sandbox] hosts` von `synapse.toml` (architect,
   2026-12-08). Der Lauf lädt genau
   `https://unpkg.com/htmx.org@2.0.4/dist/htmx.min.js` und schreibt die
   SHA-256-Summe der Datei in die Commit-Nachricht; die Person prüft sie
   beim Review gegen die veröffentlichte Datei.
3. **INC-1, Größe:** das erste Increment legt alle Schichten an; meldet
   `plan-drift` mehr als 1600 Zeilen, ist der Schnitt zu prüfen, nicht zu
   teilen.
4. **INC-3, Schema:** `price` kommt per `CREATE TABLE IF NOT EXISTS` in
   eine bestehende Datei; eine Datei aus INC-1 bekommt die Tabelle beim
   nächsten Start. `user_version` bleibt 1, weil kein Stand vor dem Merge
   des Items ausgeliefert ist.
5. **INC-4:** keine besonderen Risiken; reine Lesesicht.
