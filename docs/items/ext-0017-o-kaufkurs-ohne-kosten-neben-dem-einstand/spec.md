---
schema: synapse/v1
type: spec
id: 'ext-0017'
title: 'Ø-Kaufkurs ohne Kosten neben dem Einstand'
description: 'value_position rechnet avg_price aus den offenen FIFO-Stück ohne Kosten; die Positionsseite zeigt es vor dem Ø-Einstandskurs, und das Kursdiagramm zieht Ø-Kaufkurs und Ø-Einstandskurs als zwei waagerechte Reihen.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-19T12:20:17+01:00'
sources:
- id: intent
  resource: docs/items/ext-0017-o-kaufkurs-ohne-kosten-neben-dem-einstand/intent.md
  title: Intent ext-0017
- id: wireframe
  resource: docs/items/ext-0017-o-kaufkurs-ohne-kosten-neben-dem-einstand/wireframe.html
  title: Wireframe ext-0017
adrs: ['0005']
triggers: []
---

## Overview

`PositionValue` bekommt das Feld `avg_price`. Das ist der nach Stück
gewichtete Kaufkurs der offenen Lots ohne Kosten, `None` bei einer
geschlossenen Position (AC-1, AC-2, AC-4). `_position_body.html` zeigt
es als „Ø-Kaufkurs“ vor „Ø-Einstandskurs“. `_price_chart` gibt beide
Werte an das Diagramm, und `charts.js` zeichnet sie als zwei waagerechte
Reihen in den Farben des Themes (AC-3). Wie die Seite aussieht, zeigt
`wireframe.html`.

## Design

**Rechnen:** `value_position` hat die offenen Lots schon aus
`allocate_fifo`. `avg_price = sum(lot.open * lot.purchase.price) /
quantity` über die Lots mit `open > 0`; ohne offene Stück ist es `None`.
Gerundet wird nicht (ADR-0005); die Anzeige rundet über den Filter `eur`
wie beim Ø-Einstandskurs. Einstand, Gewinn und Rendite bleiben
unverändert.

**Feld:** `avg_price` steht in `PositionValue` direkt nach `avg_cost`.
`git grep -n "PositionValue(" src tests` findet nur den Aufruf in
`value_position`, der die Felder in ihrer Reihenfolge übergibt; er
bekommt den Wert an der neuen Stelle.

**Kennzahl:** `<div><span>Ø-Kaufkurs</span>{{ position.avg_price|eur }}
€</div>` vor dem Ø-Einstandskurs. `eur` zeigt `None` als „–“ (AC-4).

**Diagrammdaten:** `_price_chart` gibt zusätzlich `"avg_price"` und
`"avg_cost"` als Zahl oder `null` mit, wie die übrigen Werte über
`tojson`.

**Linien:** `priceChart` zeichnet für jeden Wert, der nicht `null` ist,
eine Reihe `type: "line"`. Ihre zwei Punkte liegen am ersten und am
letzten Tag der Kurse, mit `symbol: "none"`. Varianten:

- `markLine` an der Kursreihe: erscheint nicht in der Legende, AC-3
  verlangt das aber.
- Eigene Reihen: erscheinen in Legende und Tooltip und lassen sich über
  die Legende ausblenden.

Gewählt sind eigene Reihen. Gestaltet sind sie so:

- Ø-Kaufkurs: gestrichelt in `--muted`.
- Ø-Einstandskurs: gepunktet in `--fg`.
- Die Kurslinie bleibt durchgezogen in `--accent`; Kauf und Verkauf
  bleiben Punkte in `--pos` und `--neg`.

(architect, 2026-12-19: Q1)

Der Tooltip mit `trigger: "item"` nennt bei diesen Reihen nur Name und
Wert, also „Ø-Kaufkurs: 16,40 €“, ohne Datum. Die Legende nennt
„Ø-Kaufkurs“ und „Ø-Einstandskurs“ nach den bisherigen Einträgen. Bei
`orderbuch:theme` zeichnet `redraw` die Reihen wie alles andere neu
(ext-0016).

## Interfaces

Keine. Die Daten des Diagramms stehen nur in der Seite selbst
(`<script type="application/json" id="chart-data">`) und bekommen zwei
Schlüssel.

## Program design

```python
# domain/valuation.py
@dataclass(frozen=True)
class PositionValue:
    ...
    avg_cost: Decimal | None
    avg_price: Decimal | None  # neu: ohne Kosten, offene Stück nach FIFO
    ...


# value_position
open_lots = [lot for lot in allocation.lots if lot.open]
avg_price = (
    sum((lot.open * lot.purchase.price for lot in open_lots), Decimal(0)) / quantity
    if quantity
    else None
)


# adapters/web/app.py, _price_chart
return {..., "avg_price": position.avg_price, "avg_cost": position.avg_cost}
```

```text
charts.js priceChart(prices, marks, colours, levels)
  levels = [{name: "Ø-Kaufkurs", value: data.avg_price, style: dashed, colour: muted},
            {name: "Ø-Einstandskurs", value: data.avg_cost, style: dotted, colour: fg}]
  für jedes level mit value != null:
    series {name, type: "line", symbol: "none", lineStyle: {type, color},
            data: [[erster Tag, value], [letzter Tag, value]]}
  tooltip: Reihe ohne Tagesdetail → "Name: Betrag"
```

- **AC-1, AC-2:** `GET /positions/{id}` → `Orderbook.position` →
  `value_position` → `avg_price`; Template zeigt die Kennzahl.
- **AC-3:** `_price_chart` → `chart-data` → `render` → `priceChart`.
- **AC-4:** `avg_price is None`, also „–“, und keine Linien, weil beide
  Werte `null` sind.

## Risks and triggers

- **Skala:** `yAxis` hat `scale: true`. Liegt der Ø-Einstandskurs weit
  über allen Kursen, streckt sich die Achse, und die Kurslinie wird
  flacher. Gewollt, denn genau den Abstand soll man sehen.
- **Wenige Kurse:** Mit nur einem Kurs fallen erster und letzter Tag
  zusammen, und die Linie ist ein Punkt. Der Test nutzt mehrere Kurse;
  eine offene Position hat immer mindestens den Kurs ihrer Order.
- Keine Trigger: keine Abhängigkeit, Schnittstelle, kein Schema, kein
  Sicherheitspfad, keine personenbezogenen Daten.

## Decisions

- Eigene Reihen statt `markLine`, damit Legende und Tooltip sie nennen;
  Strichart und Farben wie unter Design (Q1).
- `avg_price` nach FIFO über die offenen Stück wie der Einstand
  (Produktinhaber, 2026-12-19).
