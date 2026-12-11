---
schema: synapse/v1
type: plan
id: 'ext-0004'
title: 'Verkauf mit FIFO und realisiertem Gewinn'
description: 'Vier Increments nach Verhalten: Trade und Schema 2, Verkauf erfassen und bewerten, Bestandsprüfung bei Korrekturen, Depot mit realisiertem Gewinn und geschlossenen Positionen.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-10T21:55:00+01:00'
sources:
- id: spec
  resource: docs/items/ext-0004-verkauf-mit-fifo-und-realisiertem-gewinn/spec.md
  title: Spec ext-0004
- id: wireframe
  resource: docs/items/ext-0004-verkauf-mit-fifo-und-realisiertem-gewinn/wireframe.html
  title: Wireframe ext-0004
increments:
- id: INC-1
  title: Trade und Schema 2
  covers: [AC-10]
  lines: 500
  paths:
  - vulture_allowlist.py
  - src/orderbuch/main.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/sqlite/*.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/integration/**
  - tests/web/**
- id: INC-2
  title: Verkauf erfassen und bewerten
  covers: [AC-1, AC-2, AC-3, AC-4, AC-6, AC-9]
  lines: 900
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/sqlite/repositories.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/integration/**
  - tests/web/**
- id: INC-3
  title: Bestand bei Korrekturen
  covers: [AC-5]
  lines: 300
  paths:
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
- id: INC-4
  title: Depot mit realisiertem Gewinn
  covers: [AC-7, AC-8]
  lines: 400
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
---

## Increments

Alle Increments setzen voraus, dass ext-0002 und ext-0003 vollständig auf
`main` liegen; die Regel `plan` von synapse erzwingt das. Die Zahlen der
Beispiele stehen in den Akzeptanzkriterien des Intents. Der Build ist
`uv run poe check`.

### INC-1

**Trade und Schema 2** (AC-10).

**Tests zuerst.**

- `tests/integration/test_sqlite.py`: eine Datei mit `user_version` 1
  ergibt `OutdatedDataFile`; eine neue Datei bekommt `user_version` 2
  und nimmt `kind` `BUY`/`SELL`, `type` `STOCK` und `source` `MANUAL`;
  `trades.for_security` liest Käufe und Verkäufe mit ihrer Art.
- `tests/unit/test_main.py`: `main` mit einer Datei im alten Format
  endet mit Exit 2 und der Meldung aus der Spec (AC-10).
- Alle bestehenden Tests ziehen auf `Trade`, `TradeKind.BUY`,
  `SecurityType.STOCK`, `PriceOrigin.MANUAL` und `uow.trades` um; die
  Web-Tests senden `type=STOCK`.

Sie scheitern, weil `Trade`, die englischen Werte, `OutdatedDataFile`
und die Prüfung der Version fehlen.

**Code.** `Purchase` → `Trade` mit `TradeKind`; `PurchaseRepository` →
`TradeRepository` mit den Methoden aus ext-0003; englische Werte in
Enums, Schema und Templates (Auswahl „Aktie“ sendet `STOCK`);
`SCHEMA_VERSION = 2`, `OutdatedDataFile` in `open_database`, Exit 2 in
`main`. Kein Verkauf, kein neues Verhalten außer AC-10.

**Verifikation.** Build grün; `orderbuch --data` mit einer Datei aus
ext-0002 zeigt die Meldung und endet mit Exit 2;
`git grep -n -e Purchase -e AKTIE -e MANUELL -e "'KAUF'" src tests`
findet nur `PurchaseForm`, Anzeigetexte und Formularnamen.

### INC-2

**Verkauf erfassen und bewerten** (AC-1, AC-2, AC-3, AC-4, AC-6, AC-9).

**Tests zuerst.**

- `tests/unit/test_fifo.py`: `allocate_fifo` mit dem Beispiel: Einstand
  des Verkaufs 1.241,40, Erlös 1.678,00, Gewinn 436,60, 35,17 %; Order 1
  ganz verkauft, Order 2 mit 2 verkauft und 360,60 offen; anteilige
  Kosten bei drei Teilverkäufen eines Kaufs mit 1,00 € summieren sich
  exakt; am selben Datum die Reihenfolge der `id`; `Uncovered` für
  16 Stück am 01.10.2025, für 12 Stück am 01.03.2025 und für einen
  Verkauf, nach dem ein späterer ungedeckt ist.
- `tests/unit/test_validation.py`: `validate_sale` mit den Fehlern aus
  AC-3; `uncovered_error` mit beiden Meldungen der Spec.
- `tests/unit/test_valuation.py`: Position nach dem Verkauf mit 3 Stück,
  Ø 120,20, 360,60 / 390,00 / 29,40 / 8,15 % und realisiert 436,60
  (AC-2); Kauforder ohne offene Stück mit 0 und `gain_pct` `None`;
  `current_price` nimmt den Verkaufskurs, wenn er die jüngste Order ist
  und kein manueller Kurs da ist (AC-6).
- `tests/unit/test_orderbook.py`: `record_sale` speichert, lehnt
  ungedeckte Verkäufe ab, ohne zu schreiben, und gibt `None` für ein
  unbekanntes Wertpapier.
- `tests/integration/test_sqlite.py`: Verkäufe nach Wiederöffnen (AC-9).
- `tests/web/test_sales.py`: Formular nach Wireframe 2 und 2b, mit und
  ohne `HX-Request`; nach dem Speichern zeigt die Position die Liste der
  Verkäufe und die Kennzahlen aus AC-1 und AC-2 und „davon verkauft“ je
  Kauforder; Knopf „Verkauf erfassen“ auf der Positionsseite.

Sie scheitern, weil FIFO, Verkaufsformular, `record_sale` und die neue
Bewertung fehlen.

**Code.** `domain/fifo.py`; `SaleForm`, `validate_sale`,
`uncovered_error`; Bewertung nach der Spec; `Orderbook.record_sale`;
Routen `/positions/{id}/sales/new` und `/positions/{id}/sales`;
Templates `sale_new.html`, `_sale_form.html`; Position mit Verkäufen.
Das Depot rechnet über `value_position` schon mit offenen Stück; die
Spalte „Realisiert“ folgt in INC-4.

**Verifikation.** Build grün; von Hand das Beispiel erfassen und die
Zahlen gegen das Intent prüfen.

### INC-3

**Bestand bei Korrekturen** (AC-5).

**Tests zuerst.**

- `tests/unit/test_orderbook.py`: nach dem Verkauf über 12 Stück lehnen
  `delete_purchase` für Order 2, `correct_purchase` mit 1 Stück für
  Order 2 und das Umhängen von Order 2 die Änderung mit der Meldung zum
  Verkauf vom 01.10.2025 ab, und nichts ist geschrieben; eine Korrektur,
  die gedeckt bleibt, geht durch; ein `SELL` lässt sich weder
  korrigieren noch löschen.
- `tests/web/test_order_edit.py` und `test_order_delete.py`: die Meldung
  erscheint im Formular bzw. auf der Positionsseite (Wireframe 3).

Sie scheitern, weil die Prüfung in `correct_purchase` und
`delete_purchase` fehlt.

**Code.** `allocate_fifo` mit der Änderung in beiden Anwendungsfällen,
für altes und neues Wertpapier beim Umhängen; Rückgabe
`list[FieldError]`; Anzeige der Meldung.

**Verifikation.** Build grün.

### INC-4

**Depot mit realisiertem Gewinn** (AC-7, AC-8).

**Tests zuerst.**

- `tests/unit/test_valuation.py`: `value_depot` mit Welt-ETF nach dem
  Verkauf, Beispiel-Aktie und einer geschlossenen Alt-Aktie (realisiert
  50,00): Summen 1.360,60 / 1.290,00 / −70,60 / −5,19 % und realisiert
  486,60, mit und ohne geschlossene Zeilen gleich (AC-8).
- `tests/web/test_depot.py`: Spalte „Realisiert (€)“; ohne Parameter
  fehlt die geschlossene Position, mit `?closed=1` erscheint sie mit
  0 Stück, „geschlossen“ und ihrem realisierten Gewinn (AC-7); der
  Schalter tauscht mit `HX-Request` nur die Tabelle.

Sie scheitern, weil `DepotValue.realized`, `include_closed` und die
Spalte fehlen.

**Code.** `value_depot` und `Orderbook.depot(include_closed)`; Route
`/` mit Parameter `closed`; Depot-Template mit Spalte und Schalter.

**Verifikation.** Build grün; von Hand eine Position ganz verkaufen und
den Schalter prüfen.

## Risks

1. **INC-1, Breite:** das Umbenennen berührt fast jede Datei aus ext-0002
   und ext-0003; meldet `plan-drift` mehr als 500 Zeilen und zeigt der
   Diff nur Umbenennungen, ist das kein Grund zu teilen.
2. **INC-1, eigene Datendatei:** nach dem Merge startet `orderbuch` mit
   einer alten Datei nicht mehr; sie ist neu anzulegen (ADR-0006).
3. **INC-2, Größe:** FIFO, Formular und Bewertung zusammen; mehr als
   900 Zeilen sind ein Zeichen, den Schnitt zu prüfen.
4. **INC-2, Dezimalteilung:** die Regel „letzter Teil trägt den Rest“
   ist der Kern der exakten Summen; der Test mit drei Teilverkäufen
   sichert sie.
5. **INC-3, Umhängen:** zwei Wertpapiere zugleich prüfen; der Test deckt
   den Fall ab, dass das alte ungedeckt würde.
