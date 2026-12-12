---
schema: synapse/v1
type: spec
id: 'ext-0007'
title: 'Depot sortieren und Spalten ausblenden'
description: 'GET / nimmt sort, dir und hide; eine reine Funktion der Domäne sortiert die bewerteten Positionen mit fehlenden Werten am Ende, das Template blendet Spalten aus, und htmx hält die Ansicht in der Adresse.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-12T11:40:00+01:00'
sources:
- id: intent
  resource: docs/items/ext-0007-depot-sortieren-und-spalten-ausblenden/intent.md
  title: Intent ext-0007
- id: wireframe
  resource: docs/items/ext-0007-depot-sortieren-und-spalten-ausblenden/wireframe.html
  title: Wireframe ext-0007
- id: spec-ext-0006
  resource: docs/items/ext-0006-rendite-pro-jahr-nach-xirr/spec.md
  title: Spec ext-0006
adrs: ['0002', '0003', '0004']
triggers: [interface]
---

## Overview

Die Depotübersicht nimmt an `GET /` die Parameter `sort`, `dir` und
`hide` neben `closed` aus ext-0004 (AC-5). Die Überschriften sind Links,
die die Sortierung setzen oder umkehren (AC-1); eine reine Funktion der
Domäne sortiert die Positionen und stellt fehlende Werte ans Ende
(AC-2); die Summenzeile rechnet unabhängig davon und steht unten (AC-3).
Das Menü „Spalten“ blendet Spalten über `hide` aus (AC-4). Ohne Parameter
oder mit unbekannten Werten gilt die Standardansicht (AC-6).

**Voraussetzung:** ext-0002 bis ext-0006 liegen vollständig auf `main`.

## Design

- **Spalten.** Ein Enum `DepotColumn` in `domain/` nennt die zwölf
  Spalten mit englischem Wert (ADR-0003): `name`, `quantity`, `price`,
  `cost`, `market_value`, `gain`, `gain_pct`, `realized`, `dividends`,
  `total_gain`, `total_pct`, `xirr`. Die Überschriften auf Deutsch stehen
  im Template.
- **Sortieren.** `sort_positions(positions, column, descending)` in
  `domain/valuation.py` sortiert eine Liste von `PositionValue`. `name`
  vergleicht ohne Groß- und Kleinschreibung (`casefold`); bei gleichem
  Wert entscheidet der Name. `None` (etwa XIRR „–“, `gain_pct` ohne
  offene Stück) steht in beiden Richtungen am Ende. `value_depot` bleibt
  unverändert, damit die Summen nicht von der Reihenfolge abhängen.
- **Ausblenden.** `hide` ist eine Liste von Werten aus `DepotColumn`,
  durch Komma getrennt; `name` wird ignoriert. Das Template gibt eine
  Spalte in Kopf, Zeilen und Summenzeile nur aus, wenn sie nicht in
  `hide` steht. Das Menü ist ein `<details>` mit einem Formular aus
  Checkboxen; das Formular sendet die sichtbaren Spalten, und die Route
  rechnet daraus `hide`.
- **Parameter prüfen.** Die Route liest die Parameter als Text; ein
  unbekannter Wert in `sort`, `dir` oder `hide` fällt auf die
  Standardansicht zurück bzw. wird ausgelassen, ohne Fehler (AC-6).
- **htmx.** Links und Formular tragen `hx-get`, `hx-target` auf die
  Tabelle und `hx-push-url="true"`, sodass die Adresse die Ansicht hält
  (AC-5) und Zurück im Browser die vorige Ansicht zeigt. Ohne htmx sind
  es normale Links und ein normales `GET`-Formular. Mit `HX-Request`
  liefert die Route nur die Tabelle, wie der Schalter aus ext-0004.
- **Erhalt der übrigen Parameter.** Jeder Link und das Formular tragen
  die übrigen Parameter weiter; eine Hilfsfunktion `depot_url(view,
  **change)` im Web-Adapter baut die Adresse.

## Interfaces

- **HTTP** (nur 127.0.0.1): `GET /` mit den optionalen Parametern
  - `sort`: ein Wert aus `DepotColumn`, Standard `name`;
  - `dir`: `asc` oder `desc`, Standard `asc`;
  - `hide`: Werte aus `DepotColumn`, durch Komma getrennt, Standard leer;
  - `closed`: wie in ext-0004.

  Das Formular „Spalten“ sendet `show` je sichtbarer Spalte und die
  übrigen Parameter; die Route leitet mit 303 auf die Adresse mit `hide`
  um bzw. antwortet mit `HX-Push-Url`.
- **Schema:** keine Änderung.

## Program design

```python
# domain/model.py
class DepotColumn(StrEnum): NAME = "name"; QUANTITY = "quantity"; PRICE = "price"; ...

# domain/valuation.py
def sort_positions(positions: list[PositionValue], column: DepotColumn,
                   descending: bool) -> list[PositionValue]

# adapters/web/app.py
@dataclass(frozen=True) class DepotView: sort: DepotColumn; descending: bool;
    hidden: frozenset[DepotColumn]; closed: bool
def parse_view(sort: str, dir: str, hide: str, closed: str) -> DepotView
def depot_url(view: DepotView, **change) -> str
```

**Aufrufketten.**

- AC-1, AC-2, AC-6: `GET /?sort=…&dir=…` → `parse_view` →
  `Orderbook.depot` → `sort_positions` → Template.
- AC-3: `value_depot` wie bisher, Summenzeile unten im Template.
- AC-4: Formular „Spalten“ → `GET /` mit `show` → `hide` → Template.
- AC-5: Adresse mit allen Parametern → dieselbe Ansicht.

**Tests nach ADR-0004.** Unit: `sort_positions` mit allen Spalten in
beiden Richtungen, `None` am Ende, gleiche Werte nach Name; `parse_view`
mit unbekannten Werten. Web: Pfeile in den Überschriften, Reihenfolge der
Zeilen, Summenzeile unten, ausgeblendete Spalten in Kopf, Zeilen und
Summe, Erhalt der übrigen Parameter, Antwort mit und ohne `HX-Request`.

## Risks and triggers

- **interface:** neue Parameter an `GET /`.
- **Viele Kombinationen:** zwölf Spalten, zwei Richtungen, Ausblenden und
  `closed`; die Tests prüfen jede Spalte einmal und die Kombinationen aus
  AC-5.
- Keine neue Abhängigkeit.

## Decisions

- Sortieren und Ausblenden, gehalten in der Adresse; keine Speicherung in
  der Datendatei (Produktinhaber, 2026-12-12).
- Standard: nach Name A–Z, alle Spalten sichtbar (Produktinhaber,
  2026-12-12).
- Summenzeile immer unten, „–“ immer am Ende (Produktinhaber,
  2026-12-12).
- Menü „Spalten“ mit Checkboxen, „Wertpapier“ nicht ausblendbar
  (Produktinhaber, 2026-12-12).
- Sortieren in der Domäne statt in SQL oder im Browser, weil die Werte
  erst die Bewertung rechnet (architect, 2026-12-12).
