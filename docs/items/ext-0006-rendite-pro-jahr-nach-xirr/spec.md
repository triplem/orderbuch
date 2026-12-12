---
schema: synapse/v1
type: spec
id: 'ext-0006'
title: 'Rendite pro Jahr nach XIRR'
description: 'Eine reine Funktion der Domäne sucht den internen Zinsfuß der Zahlungen per Bisektion in Decimal; die Bewertung baut die Zahlungen je Position und für das ganze Depot und zeigt das Ergebnis als Kennzahl und Spalte.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-12T11:20:00+01:00'
sources:
- id: intent
  resource: docs/items/ext-0006-rendite-pro-jahr-nach-xirr/intent.md
  title: Intent ext-0006
- id: wireframe
  resource: docs/items/ext-0006-rendite-pro-jahr-nach-xirr/wireframe.html
  title: Wireframe ext-0006
- id: spec-ext-0005
  resource: docs/items/ext-0005-dividenden-und-gesamtrendite/spec.md
  title: Spec ext-0005
adrs: ['0002', '0004', '0005']
triggers: []
---

## Overview

Eine neue Funktion `xirr` in der Domäne rechnet die Rendite pro Jahr aus
datierten Zahlungen (AC-1). Die Bewertung baut die Zahlungen je Position
aus Käufen, Verkäufen, Dividenden und dem heutigen Marktwert der offenen
Stück, bei geschlossenen Positionen bis zum letzten Verkauf (AC-4), und
für das Depot aus allen Zahlungen aller Positionen (AC-3). Unter
365 Tagen zwischen erster und letzter Zahlung ist das Ergebnis leer, und
die Seiten zeigen „–“ (AC-2). Nichts wird gespeichert; jeder Aufruf
rechnet neu (AC-5).

**Voraussetzung:** ext-0002 bis ext-0005 liegen vollständig auf `main`.

## Design

- **Rechnung.** `domain/xirr.py` mit `xirr(flows) -> Decimal | None`.
  Gesucht ist r mit Summe a / (1 + r) ^ (Tage seit der ersten Zahlung /
  365) = 0. Bisektion in `Decimal` zwischen −99,99 % und 10.000 %, bis
  die Grenzen weniger als 0,000001 auseinanderliegen; das Ergebnis wird
  auf 0,0001 gerundet (0,01 %, ADR-0005). Bisektion statt Newton, weil
  sie ohne Ableitung immer konvergiert, sobald die Funktion an den
  Grenzen das Vorzeichen wechselt (architect, 2026-12-12).
- **Kein Ergebnis.** `None`, wenn weniger als 365 Tage zwischen erster und
  letzter Zahlung liegen, wenn alle Zahlungen dasselbe Vorzeichen haben
  oder wenn an den Grenzen kein Vorzeichenwechsel liegt. Die Seiten zeigen
  dann „–“.
- **Zahlungen.** `cash_flows(trades, dividends, market_value, today)` in
  `valuation.py` baut die Liste nach den Regeln des Intents; der
  Marktwert kommt nur bei offenen Stück dazu. Im Depot sind es die
  Zahlungen aller Positionen, auch der geschlossenen.
- **Bewertungsdatum.** `Orderbook` gibt `self._clock.today()` an
  `value_position` und `value_depot` weiter; die Tests setzen die Uhr auf
  den 01.03.2026.
- **Anzeige.** Position: Kennzahl „Rendite p. a.“ neben „Gesamtgewinn“
  (Wireframe, Ansicht 1). Depot: Spalte „Rendite p. a. (%)“ nach
  „Gesamt (%)“ (Wireframe, Ansicht 2).

## Interfaces

- **HTTP:** keine neue Route; `GET /positions/{id}` zeigt die Kennzahl
  „Rendite p. a.“, `GET /` die Spalte „Rendite p. a. (%)“.
- **Schema:** keine Änderung.

## Program design

```python
# domain/xirr.py
def xirr(flows: list[tuple[date, Decimal]]) -> Decimal | None

# domain/valuation.py  (Änderungen)
def cash_flows(trades, dividends, market_value: Decimal, today: date) -> list[tuple[date, Decimal]]
PositionValue: + xirr: Decimal | None
DepotValue: + xirr: Decimal | None
value_position(..., today: date); value_depot(positions, today: date)
```

**Aufrufketten.**

- AC-1, AC-2, AC-4, AC-5: `GET /positions/{id}` → `Orderbook.position` →
  `value_position(..., today)` → `cash_flows` → `xirr`.
- AC-3, AC-4: `GET /` → `Orderbook.depot` → `value_depot(positions,
  today)` → Zahlungen aller Positionen → `xirr`.

**Tests nach ADR-0004.** Unit: `xirr` mit dem Beispiel (59,11 %,
22,57 %, 60,72 %), einer einfachen Verdopplung in genau 365 Tagen
(100 %), weniger als 365 Tagen, nur negativen Zahlungen; `cash_flows`
mit Kauf, Verkauf, Dividende und Marktwert; `value_position` und
`value_depot` mit der Uhr auf 01.03.2026. Web: Position und Depot nach
Wireframe.

## Risks and triggers

- Keine Trigger: keine neue Route, kein Schema, keine Abhängigkeit.
- **Numerik:** Bisektion in `Decimal` mit gebrochenem Exponenten; die
  Tests vergleichen mit Werten, die eine Tabellenkalkulation
  (XINTZINSFUSS) bestätigt.
- **Laufzeit:** etwa 30 Schritte je Position und Aufruf; bei einem
  privaten Depot unkritisch.

## Decisions

- Zahlungen: Käufe, Verkäufe, Dividenden und der Marktwert der offenen
  Stück heute; Zinstage tatsächlich/365 (Produktinhaber, 2026-12-12).
- XIRR je Position und im Depot aus allen Zahlungen zusammen
  (Produktinhaber, 2026-12-12).
- „–“ unter 365 Tagen zwischen erster und letzter Zahlung, auch bei
  geschlossenen Positionen (Produktinhaber, 2026-12-12).
- Bisektion statt Newton (Produktinhaber, 2026-12-12).
- Anzeige als Kennzahl und Spalte nach „Gesamt (%)“ mit Hinweis „ab einem
  Jahr Haltedauer“ (Produktinhaber, 2026-12-12).
