---
schema: synapse/v1
type: plan
id: 'ext-0011'
title: 'Kurse bei EODHD abrufen'
description: 'Drei Increments nach Verhalten: abgerufene Kurse zählen, Kurse über den Port mit Oberfläche abrufen, EODHD-Adapter mit Schlüsseldatei.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-15T21:20:07+01:00'
sources:
- id: spec
  resource: docs/items/ext-0011-kurse-bei-eodhd-abrufen/spec.md
  title: Spec ext-0011
- id: wireframe
  resource: docs/items/ext-0011-kurse-bei-eodhd-abrufen/wireframe.html
  title: Wireframe ext-0011
- id: adr-0008
  resource: docs/adr/0008-outbound-calls-and-secrets.md
  title: ADR-0008
increments:
- id: INC-1
  title: Abgerufene Kurse zählen
  covers: [AC-5]
  lines: 300
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/sqlite/*.py
  - src/orderbuch/adapters/web/templates/_position_body.html
  - tests/conftest.py
  - tests/unit/**
  - tests/integration/**
  - tests/web/**
- id: INC-2
  title: Kurse über den Port abrufen
  covers: [AC-1, AC-2, AC-3, AC-4, AC-6, AC-7]
  lines: 450
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/*.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
- id: INC-3
  title: EODHD und Schlüsseldatei
  covers: [AC-1, AC-6, AC-8]
  lines: 300
  paths:
  - vulture_allowlist.py
  - src/orderbuch/adapters/prices/*.py
  - src/orderbuch/main.py
  - tests/conftest.py
  - tests/unit/**
  - tests/integration/**
---

## Increments

### INC-1

**Abgerufene Kurse zählen (AC-5).** `PriceOrigin.FETCHED`,
`FetchedPrice`, `PriceRepository.upsert_fetched` und
`fetched_for_security`; die Tabelle `price` erlaubt `FETCHED`,
`SCHEMA_VERSION` 4. `current_price`, `price_series`, `value_position`
und `SecurityData` bekommen `fetched` mit leerem Standard und ranken
am selben Tag manuell > abgerufen > Order. `Orderbook.position`,
`depot` und `analysis` lesen die abgerufenen Kurse;
`_position_body.html` zeigt die Marke „abgerufen“.

Tests zuerst: in `tests/unit/test_valuation.py` die drei Kurse eines
Tages und die Paare daraus; in `tests/integration/test_sqlite.py`
Speichern, Ersetzen am selben Tag, manueller und abgerufener Kurs
nebeneinander und die Ablehnung einer Datei mit Version 3; in
`tests/web/test_position.py` die Marke, mit einem abgerufenen Kurs über
das Repository. Sie scheitern, weil es `FetchedPrice` und `FETCHED` noch
nicht gibt.

Prüfung: `uv run poe check` am Testcommit rot, am Tip grün.

### INC-2

**Kurse über den Port abrufen (AC-1, AC-2, AC-3, AC-4, AC-6, AC-7).**
`Listing`, `FetchResult`, `FetchReport`, `PriceSource`,
`PriceSourceError` und `choose_listing`; `Orderbook(…, price_source)`
mit `can_fetch` und `fetch_prices`; `create_app(orderbook, key_path)`;
`POST /prices/fetch`; Schaltfläche, Hinweis während des Abrufs und
Ergebnisliste nach `wireframe.html` im neuen `_depot_body.html`.

Tests zuerst, mit einer Fake-Quelle in `tests/conftest.py`: die Wahl
der Börse (XETRA, erste in EUR, keine in EUR, nicht gefunden), der
erste Abruf mit Historie und der zweite ohne, geschlossene Positionen
ohne Abruf, Abbruch mit gespeicherten und fehlenden Papieren, die
Zeilen der Ergebnisliste und die gesperrte Schaltfläche mit Pfad. Sie
scheitern, weil Port und Route fehlen.

Prüfung: `uv run poe check`; die Fake-Quelle zählt die Aufrufe, damit
AC-3 „ein Abruf je Wertpapier“ prüfbar ist.

### INC-3

**EODHD und Schlüsseldatei (AC-1, AC-6, AC-8).**
`adapters/prices/eodhd.py` mit `EodhdPriceSource(key, base_url)` über
`urllib.request`, Timeout 10 s; Übersetzung von 401/403, 402/429,
Netzfehler und unerwarteter Antwort in `PriceSourceError`. `main` mit
`--eodhd-key`, `default_key_path(env)` und dem Bau der Quelle nur bei
lesbarer Datei.

Tests zuerst: in `tests/integration/` ein `http.server` auf 127.0.0.1,
der die am 2026-12-15 gesehenen Formen von `search` und `eod` und die
Fehlercodes liefert; dass weder Ausnahme noch `repr` den Schlüssel
enthält; in `tests/unit/test_main.py` die Option, der Standardpfad mit
und ohne `XDG_CONFIG_HOME` und die fehlende Datei. Sie scheitern, weil
der Adapter fehlt.

Prüfung: `uv run poe check`; danach von Hand ein Abruf mit dem echten
Schlüssel durch den Produktinhaber (ADR-0008: der Build ruft EODHD nie).

## Risks

- **INC-1:** die neue Schemaversion lehnt bestehende Datendateien ab
  (ADR-0006); die Testdatei unter `/tmp` muss neu angelegt werden.
- **INC-2:** das größte Increment; wird es deutlich größer als 450
  Zeilen, meldet `plan-drift` das, und die Oberfläche bleibt trotzdem
  darin, weil der Abruf ohne sie nicht zu beurteilen ist (architect,
  2026-12-15).
- **INC-3:** die echte API kann von den nachgebauten Antworten
  abweichen; nur der Abruf von Hand zeigt das. Der Code für 402 ist aus
  der Dokumentation von EODHD, nicht gesehen.
