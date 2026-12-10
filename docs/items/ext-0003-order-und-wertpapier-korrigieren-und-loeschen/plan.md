---
schema: synapse/v1
type: plan
id: 'ext-0003'
title: 'Order und Wertpapier korrigieren und löschen'
description: 'Vier Increments nach Verhalten: englische Pfade für die Routen aus ext-0002, Order korrigieren und umhängen, Wertpapier korrigieren, Order löschen; jedes steht auf den vorherigen und lässt den Build grün.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-10T21:10:00+01:00'
sources:
- id: spec
  resource: docs/items/ext-0003-order-und-wertpapier-korrigieren-und-loeschen/spec.md
  title: Spec ext-0003
- id: wireframe
  resource: docs/items/ext-0003-order-und-wertpapier-korrigieren-und-loeschen/wireframe.html
  title: Wireframe ext-0003
increments:
- id: INC-1
  title: Englische Pfade
  covers: [AC-9]
  lines: 400
  paths:
  - vulture_allowlist.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/web/**
- id: INC-2
  title: Order korrigieren und umhängen
  covers: [AC-1, AC-2, AC-3, AC-8]
  lines: 600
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
  title: Wertpapier korrigieren
  covers: [AC-4, AC-5, AC-8]
  lines: 450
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
- id: INC-4
  title: Order löschen
  covers: [AC-6, AC-7, AC-8]
  lines: 450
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
---

## Increments

Alle Increments setzen voraus, dass ext-0002 mit INC-4 (Depotübersicht)
auf `main` liegt; die Regel `plan` von synapse erzwingt das. Die Zahlen
der Beispiele stehen in den Akzeptanzkriterien des Intents. Der Build ist
`uv run poe check` (`checks.build` in `synapse.toml`).

### INC-1

**Englische Pfade** (AC-9).

**Tests zuerst.**

- `tests/web/test_kauf.py` wird zu `tests/web/test_purchase.py`,
  `tests/web/test_kurs.py` zu `tests/web/test_prices.py`; alle Web-Tests
  (auch `test_position.py` und `test_depot.py`) rufen die neuen Pfade der
  Tabelle in der Spec auf und erwarten in Fragmenten die neuen ids
  `purchase-form` und `security-fields`.
- Neu: je alter Pfad (`GET /kauf`, `POST /kauf`,
  `GET /kauf/neues-wertpapier`, `GET /positionen/{id}`,
  `POST /positionen/{id}/kurs`) ein Test, der 404 erwartet.
- Ein Test, dass die Navigation und die Depottabelle auf
  `/purchases/new` und `/positions/{id}` verweisen.

Sie scheitern, weil die Routen noch unter den deutschen Pfaden liegen.

**Code.** Routen in `app.py` umbenennen; Templates `kauf.html`,
`_kauf_form.html`, `_neues_wertpapier.html` umbenennen nach der Spec und
alle `href`, `action`, `hx-*` und ids anpassen, auch in `base.html` und
im Depot-Template; Allowlist von vulture nachziehen. Kein neues
Verhalten außer den Pfaden.

**Verifikation.** Build grün;
`git grep -n -e /kauf -e /positionen -e neues-wertpapier src tests`
findet nur die Tests, die 404 erwarten.

### INC-2

**Order korrigieren und umhängen** (AC-1, AC-2, AC-3, AC-8).

**Tests zuerst.**

- `tests/unit/test_validation.py`: `validate_purchase_edit` nimmt die
  korrigierte Order 2 mit 6 Stück an, verlangt ein bekanntes Wertpapier
  und weist Zukunftsdatum, 0,5 Stück, 0 Stück, Kurs 0 und Kosten −1,00
  mit den Meldungen aus ext-0002 ab (AC-2).
- `tests/unit/test_orderbook.py`: `correct_purchase` ändert Order 2 und
  gibt die Security-Id zurück; mit einem anderen Wertpapier wandert die
  Order (AC-3); eine unbekannte Order gibt `None`; nach einem Fehler ist
  die Order unverändert.
- `tests/integration/test_sqlite.py`: `purchases.get` und
  `purchases.update`, Schließen und Wiederöffnen (AC-8).
- `tests/web/test_order_edit.py`: `GET /orders/{id}/edit` zeigt das
  gefüllte Formular nach Wireframe 2; `POST` mit 6 Stück führt zur
  Position mit Einstand 721,00, 16 Stück, Ø 107,63, Einstand 1.722,00,
  Marktwert 2.080,00, Gewinn 358,00 und 20,79 % (AC-1); Fehler nach
  Wireframe 2b (AC-2); Umhängen zeigt die Order in der neuen Position und
  nicht mehr in der alten (AC-3); mit und ohne `HX-Request`; 404 für eine
  unbekannte Order; die Positionsseite hat je Order den Link
  „Bearbeiten“.

Sie scheitern, weil Route, Anwendungsfall, Validierung und
Repository-Methoden fehlen.

**Code.** `validate_purchase_edit`; `PurchaseRepository.get`/`update`
(Port und SQLite); `Orderbook.purchase` und `correct_purchase`; Routen
`/orders/{id}/edit`; Templates `order_edit.html`, `_order_form.html`;
Link „Bearbeiten“ in `_position_body.html`.

**Verifikation.** Build grün; von Hand eine Order korrigieren und eine
umhängen und beide Positionen und das Depot nachrechnen.

### INC-3

**Wertpapier korrigieren** (AC-4, AC-5, AC-8).

**Tests zuerst.**

- `tests/unit/test_validation.py`: `validate_security` weist leeren
  Namen, unbekannten Typ, falsche Form und falsche Prüfziffer der ISIN ab
  und normalisiert die ISIN in Großbuchstaben; das Kaufformular meldet
  weiter dasselbe (AC-5).
- `tests/unit/test_orderbook.py`: `correct_security` speichert Name, Typ
  und ISIN; die ISIN eines anderen Wertpapiers ergibt
  „Diese ISIN gehört schon zu …“ mit dessen Namen; die eigene ISIN
  unverändert zu speichern ist kein Fehler; unbekanntes Wertpapier gibt
  `None` (AC-4, AC-5).
- `tests/integration/test_sqlite.py`: `securities.update`, Schließen und
  Wiederöffnen (AC-8).
- `tests/web/test_security_edit.py`: Formular nach Wireframe 3, Fehler
  nach 3b; nach dem Speichern zeigen Position, Depot und Kaufformular den
  neuen Namen, und die Orders bleiben (AC-4); der Link „Wertpapier
  bearbeiten“ auf der Positionsseite; 404 für ein unbekanntes Wertpapier.

Sie scheitern, weil `validate_security`, `correct_security`,
`securities.update` und die Route fehlen.

**Code.** `validate_security` aus `_new_security` herauslösen und von
`validate_purchase` nutzen; `DUPLICATE_ISIN`;
`SecurityRepository.update`; `Orderbook.security` und
`correct_security`; Routen `/securities/{id}/edit`; Templates
`security_edit.html`, `_security_form.html`; Link im Kopf der Position.

**Verifikation.** Build grün; von Hand die ISIN auf die eines anderen
Wertpapiers setzen und die Meldung sehen.

### INC-4

**Order löschen** (AC-6, AC-7, AC-8).

**Tests zuerst.**

- `tests/unit/test_orderbook.py`: `delete_purchase` löscht Order 2 und
  gibt `DeleteResult(security_id, remaining=1)`; die einzige Order
  ergibt `remaining=0`; unbekannte Order gibt `None`; `depot()` lässt ein
  Wertpapier ohne Order aus; `position()` gibt für ein Wertpapier ohne
  Order `None` (AC-6, AC-7).
- `tests/integration/test_sqlite.py`: `purchases.delete`, Kurse und
  Wertpapier bleiben, Schließen und Wiederöffnen (AC-7, AC-8).
- `tests/web/test_order_delete.py`: der Knopf „Löschen“ je Order trägt
  `hx-confirm` mit dem Text aus Wireframe 4; `POST /orders/{id}/delete`
  führt zur Position mit 10 Stück, Einstand 1.001,00, Marktwert
  1.300,00, Gewinn 299,00 und 29,87 % (AC-6); die einzige Order zu
  löschen führt zum Depot ohne diese Position, und das Wertpapier steht
  weiter in der Auswahl des Kaufformulars (AC-7);
  `GET /positions/{id}` eines Wertpapiers ohne Order antwortet mit 303
  zu `/`; mit und ohne `HX-Request`; 404 für eine unbekannte Order.

Sie scheitern, weil Löschen, `DeleteResult` und die Behandlung von
Wertpapieren ohne Order fehlen.

**Code.** `PurchaseRepository.delete`; `DeleteResult` und
`Orderbook.delete_purchase`; `depot()` und `position()` für Wertpapiere
ohne Order; Route `/orders/{id}/delete` mit Weiterleitung; Knopf in
`_position_body.html`; Weiterleitung in `GET /positions/{id}`.

**Verifikation.** Build grün; im Browser löschen, die Rückfrage einmal
abbrechen und einmal bestätigen (AC-6 hängt am Dialog des Browsers, den
kein Test prüft).

## Risks

1. **Vor INC-1, Stapel:** Dieser Plan liegt auf ext-0002 INC-3; INC-4 von
   ext-0002 ist noch nicht gebaut. Führt INC-4 von ext-0002 Templates oder
   Routen anders ein als in dessen Plan, muss INC-1 hier deren Namen
   nachziehen; `templates/**` deckt das ab.
2. **INC-1, Umbenennen:** Git zählt umbenannte Dateien mit Änderungen
   leicht als neu; meldet `plan-drift` mehr als 400 Zeilen, ist das kein
   Grund zu teilen, wenn der Diff nur Umbenennungen zeigt.
3. **INC-1, Lesezeichen:** alte Pfade enden in 404 (architect,
   2026-12-10).
4. **INC-3, Kaufformular:** `validate_security` ersetzt `_new_security`;
   die Tests des Kaufformulars aus ext-0002 sichern, dass die Meldungen
   gleich bleiben.
5. **INC-4, Wertpapier ohne Order:** zum ersten Mal möglich; Depot und
   Position müssen es aushalten, sonst scheitert `value_position`.
6. **INC-4, Rückfrage:** `hx-confirm` ist ohne Browser nicht prüfbar; die
   Verifikation von Hand deckt es ab.
