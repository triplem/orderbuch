---
schema: synapse/v1
type: plan
id: 'ext-0007'
title: 'Depot sortieren und Spalten ausblenden'
description: 'Zwei Increments nach Verhalten: Depot sortieren mit Standardansicht und robusten Parametern, dann Spalten ausblenden mit Erhalt der Ansicht in der Adresse.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-12T11:40:00+01:00'
sources:
- id: spec
  resource: docs/items/ext-0007-depot-sortieren-und-spalten-ausblenden/spec.md
  title: Spec ext-0007
- id: wireframe
  resource: docs/items/ext-0007-depot-sortieren-und-spalten-ausblenden/wireframe.html
  title: Wireframe ext-0007
increments:
- id: INC-1
  title: Depot sortieren
  covers: [AC-1, AC-2, AC-3, AC-6]
  lines: 350
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/*.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/*.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
- id: INC-2
  title: Spalten ausblenden
  covers: [AC-4, AC-5]
  lines: 300
  paths:
  - src/orderbuch/adapters/web/*.py
  - src/orderbuch/adapters/web/templates/**
  - tests/conftest.py
  - tests/unit/**
  - tests/web/**
---

## Increments

Beide Increments setzen voraus, dass ext-0002 bis ext-0006 vollständig
auf `main` liegen; die Regel `plan` von synapse erzwingt das. Der Build
ist `uv run poe check`.

### INC-1

**Depot sortieren** (AC-1, AC-2, AC-3, AC-6).

**Tests zuerst.**

- `tests/unit/test_valuation.py`: `sort_positions` mit jeder Spalte auf-
  und absteigend; `None` bei `xirr` und `gain_pct` in beiden Richtungen
  am Ende (AC-2); gleiche Werte nach Name; Name ohne Groß- und
  Kleinschreibung (AC-6).
- `tests/web/test_depot_view.py`: `parse_view` mit unbekannten Werten
  ergibt die Standardansicht; Klick auf „Gewinn (%)“ ergibt
  Beispiel-Aktie vor Welt-ETF und „▲“, der zweite „▼“ (AC-1);
  Summenzeile unten mit denselben Werten (AC-3); `closed=1` bleibt in den
  Links erhalten; mit `HX-Request` nur die Tabelle.

Sie scheitern, weil `DepotColumn`, `sort_positions`, `parse_view` und die
Links fehlen.

**Code.** `DepotColumn`; `sort_positions`; `DepotView`, `parse_view`,
`depot_url`; Route `/` mit `sort` und `dir`; Überschriften als Links mit
Pfeil.

**Verifikation.** Build grün; im Browser jede Spalte einmal sortieren
und Zurück prüfen.

### INC-2

**Spalten ausblenden** (AC-4, AC-5).

**Tests zuerst.**

- `tests/web/test_depot_view.py`: ohne „Realisiert (€)“ und
  „Dividenden (€)“ fehlen beide in Kopf, Zeilen und Summe; `name` in
  `hide` wird ignoriert; das Formular mit `show` leitet auf die Adresse
  mit `hide` um (AC-4); die Adresse aus AC-5 ergibt dieselbe Ansicht,
  Sortieren erhält `hide` und `hide` erhält die Sortierung.

Sie scheitern, weil `hide`, das Menü und die bedingten Spalten fehlen.

**Code.** `hide` in `DepotView` und `depot_url`; Menü „Spalten“ als
`<details>` mit Formular; bedingte Spalten im Depot-Template.

**Verifikation.** Build grün; im Browser Spalten aus- und einblenden,
neu laden, Lesezeichen öffnen.

## Risks

1. **INC-1, Template:** zwölf Überschriften als Links mit allen
   Parametern; `depot_url` hält das an einer Stelle.
2. **INC-2, Formular ohne htmx:** das Umrechnen von `show` in `hide`
   braucht die Umleitung; der Test deckt beide Wege ab.
