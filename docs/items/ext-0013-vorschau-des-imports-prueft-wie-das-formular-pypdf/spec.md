---
schema: synapse/v1
type: spec
id: 'ext-0013'
title: 'Vorschau des Imports prüft wie das Formular, pypdf bleibt leise'
description: 'check_settlement prüft jede gelesene Abrechnung mit den Prüfhelfern der Formulare, bevor preview_import einordnet; der Leser setzt den Logger pypdf auf ERROR.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-17T20:47:13+01:00'
sources:
- id: intent
  resource: docs/items/ext-0013-vorschau-des-imports-prueft-wie-das-formular-pypdf/intent.md
  title: Intent ext-0013
- id: spec-ext-0012
  resource: docs/items/ext-0012-orders-aus-comdirect-abrechnungen-pdf-einlesen/spec.md
  title: Spec ext-0012
adrs: ['0002', '0004']
triggers: []
---

## Overview

`Orderbook.preview_import` prüft jede gelesene `Settlement` mit einer
neuen reinen Funktion `check_settlement`, die dieselben Prüfhelfer nutzt
wie `settlement_from_fields` bei „Übernehmen“. Eine Zeile mit Fehlern
bekommt `ImportStatus.INVALID` („nicht übernehmbar“) mit den Texten der
Fehler und geht nicht in `classify` (AC-1, AC-2, AC-3). Der Leser in
`adapters/pdf/comdirect.py` setzt beim Laden den Logger `pypdf` auf
ERROR (AC-4).

## Design

**Fehlerklasse:** Die Vorschau ordnet gelesene Abrechnungen ein, ohne sie
zu prüfen, wie `import_orders` sie prüft. `git grep -n "_classify(uow,
settlements)" src` findet zwei Aufrufe: `preview_import` (ungeprüft) und
`import_orders` (geprüft über `settlement_from_fields`). Das Item ändert
nur den ersten.

**Prüfen:** `check_settlement(s, today)` prüft Geschäftstag (nicht in der
Zukunft), Stückzahl (> 0), Kurs (> 0), Kosten (≥ 0) und ISIN mit den
Texten der Formulare aus `domain/validation.py`. Damit beide Wege
dieselben Regeln haben, baut `check_settlement` die Felder einer Zeile
so, wie die Vorschau sie in die versteckten Felder schreibt, und ruft
`settlement_from_fields`; die Fehler gibt es zurück. So gibt es eine
Prüfung, nicht zwei (Optionen: eigene Prüfung je Feld, die von
`settlement_from_fields` abweichen könnte, oder dieser Umweg über die
Felder; gewählt ist der Umweg, Q1 unter Decisions).

**Einordnen:** Zeilen mit `INVALID` stehen in der Vorschau in der
Reihenfolge der Dateien zwischen den übrigen; `classify` sieht nur die
gültigen, also zählen ungültige weder als Dublette noch für die Deckung
(AC-3). `detail` ist die Folge der Fehlertexte, durch ein Leerzeichen
getrennt (AC-2). Das Template zeigt schon `status: detail` und schreibt
versteckte Felder nur für `TAKEN`; die Zahl der abgewiesenen Zeilen
zählt jede Zeile außer `TAKEN` und umfasst so auch `INVALID`.

**Log:** `logging.getLogger("pypdf").setLevel(logging.ERROR)` in
`comdirect.py` beim Laden des Moduls. `git grep -n "from pypdf" src`
findet nur diesen Leser. Die Stufe gilt für den ganzen Prozess; andere
Nutzer von pypdf gibt es nicht.

## Interfaces

Keine. Routen, versteckte Felder und Template bleiben; `ImportStatus`
bekommt den Wert `INVALID = "nicht übernehmbar"`.

## Program design

```python
# domain/model.py
class ImportStatus(StrEnum):
    ...
    INVALID = "nicht übernehmbar"


# domain/imports.py
def check_settlement(s: Settlement, today: date) -> list[FieldError]: ...


# application/orderbook.py, preview_import
checked = [(s, check_settlement(s, today)) for s in settlements]
valid = [s for s, errors in checked if not errors]
rows = _classify(uow, valid)  # danach INVALID-Zeilen in Dateireihenfolge dazu
```

- **AC-1, AC-2:** `POST /import/preview` → `preview_import` →
  `check_settlement` → `ImportRow(s, INVALID, new_security=False,
  detail=" ".join(e.message for e in errors))`.
- **AC-3:** `_classify` bekommt nur `valid`; `import_orders` bleibt.
- **AC-4:** `ComdirectReader.read` wie bisher; nur die Stufe des Loggers.

## Risks and triggers

- **Reihenfolge der Zeilen:** Ungültige Zeilen kommen in
  Dateireihenfolge zwischen die eingeordneten; die Tests prüfen Marke
  und Inhalt, nicht die Position.
- **Logger global:** Die Stufe ERROR gilt für jeden Nutzer von pypdf im
  Prozess; heute gibt es nur den Leser.
- Keine Trigger: keine Abhängigkeit, Schnittstelle, kein Schema, kein
  Sicherheitspfad; personenbezogene Daten werden nicht anders gelesen.

## Decisions

- Eine Prüfung für Vorschau und Übernahme, über `settlement_from_fields`.

(architect, 2026-12-17: Q1)

- Marke „nicht übernehmbar“ mit dem Grund nach Doppelpunkt
  (Produktinhaber, 2026-12-17).
