---
schema: synapse/v1
type: plan
id: 'ext-0019'
title: 'Splits bereinigen abgerufene Kurse'
description: 'Zwei Increments: erst Sprung finden, Split-Daten holen und bereinigen; dann der Hinweis für unbestätigte Sprünge und der erste Abruf.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-19T17:10:33+01:00'
sources:
- id: spec
  resource: docs/items/ext-0019-splits-bereinigen-abgerufene-kurse/spec.md
  title: Spec ext-0019
increments:
- id: INC-1
  title: Splits erkennen und bereinigen
  covers: [AC-1, AC-2, AC-4, AC-6]
  lines: 300
  paths:
  - vulture_allowlist.py
  - src/orderbuch/domain/ports.py
  - src/orderbuch/domain/splits.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/prices/eodhd.py
  - tests/**
- id: INC-2
  title: Hinweis bei unbestätigtem Sprung
  covers: [AC-3, AC-5]
  lines: 200
  paths:
  - src/orderbuch/domain/model.py
  - src/orderbuch/domain/splits.py
  - src/orderbuch/application/orderbook.py
  - src/orderbuch/adapters/web/templates/_depot_body.html
  - tests/**
---

Zwei Increments nach Verhalten. Jedes deckt mindestens ein Kriterium ab,
deshalb kommt der Port nicht allein in ein eigenes Increment
(architect, 2026-12-19: Q1).

## Increments

### INC-1

**Splits erkennen und bereinigen** (AC-1, AC-2, AC-4, AC-6).

- **Tests zuerst:**
  - `tests/unit/test_splits.py`:
    - `find_jumps` findet den Sprung 258,00 → 10,31 und keinen bei
      Bewegungen unter dem Faktor 1,8;
    - `adjust` teilt durch 25 (258,00 → 10,32), nimmt bei 1:10 mal 10
      und lässt Splits ohne Sprung unbeachtet.
  - `tests/integration/test_eodhd.py`: `splits` liest `{"date",
    "split": "25.000000/1.000000"}` vom Fake-Server und gibt den Faktor
    1/25; die Fehler 402, 429 und 403 ergeben die bekannten Meldungen
    ohne Schlüssel.
  - `tests/unit/test_fetch_prices.py` mit `FakePriceSource.splits`, das
    die Aufrufe zählt:
    - AC-1 bereinigt die Kurse, manuelle und Order-Kurse bleiben;
    - ein zweiter Abruf fragt nicht mehr (AC-2);
    - ohne Sprung gibt es keinen Aufruf von `splits` (AC-4).
  - Sie scheitern, weil `domain/splits.py` und `splits` fehlen.
- **Code:** `PriceSource.splits`, `EodhdPriceSource.splits` mit
  `_split`, `find_jumps`, `adjust`, der Schritt in `_fetch_security`.
  Ein unbestätigter Sprung und ein Fehler der Split-Daten lassen die
  Kurse in diesem Increment still unverändert.
- **Prüfung:** `uv run poe check` scheitert am Test-Commit und ist am
  Tip grün. Von Hand: „Kurse abrufen“ mit der echten Datendatei; die
  Kurse des SPDR ACWI IMI vor dem 23.02.2026 liegen danach um 10 €.

### INC-2

**Hinweis bei unbestätigtem Sprung** (AC-3, AC-5).

- **Tests zuerst:**
  - `tests/unit/test_fetch_prices.py`:
    - ein erster Abruf mit Split im Jahr speichert bereinigt (AC-3);
    - ein Sprung ohne Split ergibt den Hinweis „Möglicher Split am …
      nicht bestätigt: EODHD meldet keinen Split.“;
    - ein `PriceSourceError` der Split-Daten ergibt dessen Meldung im
      Hinweis, und das nächste Papier wird abgerufen (AC-5).
  - `tests/web/test_fetch.py`: Der Bericht zeigt den Hinweis hinter dem
    Kurs des Papiers.
  - Sie scheitern, weil `FetchResult.note` fehlt.
- **Code:** `FetchResult.note`, der Hinweis in `_fetch_security`, die
  Anzeige in `_depot_body.html`.
- **Prüfung:** `uv run poe check` scheitert am Test-Commit und ist am
  Tip grün.

## Risks

- **INC-1, Port:** Jeder Fake der Kursquelle in den Tests braucht
  `splits`; der Lauf ergänzt den in `tests/conftest.py`.
- **INC-1, echte Antwort:** Das Format der Split-Daten prüft erst der
  Abruf von Hand; weicht es ab, folgt ein Fix mit `Fixes: ext-0019
  INC-1`.
