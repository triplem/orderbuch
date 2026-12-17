---
schema: synapse/v1
type: plan
id: 'ext-0013'
title: 'Vorschau des Imports prüft wie das Formular, pypdf bleibt leise'
description: 'Ein Increment: Prüfung in der Vorschau und Stufe des Loggers pypdf, als Fix von ext-0012 INC-2.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-17T20:47:13+01:00'
sources:
- id: spec
  resource: docs/items/ext-0013-vorschau-des-imports-prueft-wie-das-formular-pypdf/spec.md
  title: Spec ext-0013
increments:
- id: INC-1
  title: Vorschau prüft, pypdf bleibt leise
  covers: [AC-1, AC-2, AC-3, AC-4]
  lines: 250
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/model.py
  - src/orderbuch/domain/imports.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/pdf/comdirect.py
  - tests/**
---

## Increments

### INC-1

**Vorschau prüft, pypdf bleibt leise** (AC-1 bis AC-4).

- **Tests zuerst:**
  - `tests/unit/test_import_orders.py` (oder ein neues
    `tests/unit/test_import_checks.py`): mit dem Fake-Leser und fester
    Uhr eine Abrechnung mit Geschäftstag nach heute → „nicht
    übernehmbar: Das Datum darf nicht in der Zukunft liegen.“ (AC-1);
    Kurs 0, Stückzahl 0 und eine ungültige ISIN mit den Texten der
    Formulare, zwei Gründe in einer Zeile hintereinander (AC-2); eine
    ungültige Zeile macht eine gleiche gültige nicht zur Dublette und
    deckt keinen Verkauf (AC-3).
  - `tests/web/test_import.py`: die Vorschau zeigt die Marke, hat für die
    Zeile keine versteckten Felder, und „Übernehmen“ speichert die
    übrigen und zählt sie zu den abgewiesenen (AC-1, AC-3).
  - `tests/integration/test_comdirect.py`: eine PDF aus `write_pdf`, bei
    der pypdf warnt (etwa ohne `%%EOF` oder mit kaputter
    Querverweistabelle), liest wie vorher, und `caplog` hat keinen
    Eintrag von `pypdf` unter ERROR (AC-4).
  - Sie scheitern, weil `ImportStatus.INVALID`, `check_settlement` und
    die Stufe des Loggers fehlen.
- **Code** mit `Fixes: ext-0012 INC-2`: `ImportStatus.INVALID`,
  `check_settlement` über `settlement_from_fields`, die Prüfung in
  `preview_import`, `logging.getLogger("pypdf").setLevel(logging.ERROR)`
  in `comdirect.py`.
- **Prüfung:** `uv run poe check` scheitert am Test-Commit und ist am
  Tip grün. Von Hand: die echten Abrechnungen erneut einlesen; die
  Konsole bleibt ohne Warnungen von pypdf.

## Risks

- **Warnende Test-PDF:** Findet der Lauf keine PDF, bei der pypdf warnt,
  ersetzt er sie durch einen Test, der direkt über den Logger `pypdf`
  eine Warnung schreibt und prüft, dass sie nicht durchkommt; er nennt
  das im Bericht.
