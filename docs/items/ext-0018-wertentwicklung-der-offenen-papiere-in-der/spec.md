---
schema: synapse/v1
type: spec
id: 'ext-0018'
title: 'Wertentwicklung der offenen Papiere in der Auswertung'
description: 'Ein neues domain/performance.py rechnet je offener Position YTD, Abstand zum 52-Wochen-Hoch und Entwicklung seit Kauf aus price_series; Analysis trägt die Zeilen, analysis.html zeigt sie als Tabelle, und charts.js normiert die Kursreihen je gewähltem Zeitraum auf 100 %.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-19T16:34:21+01:00'
sources:
- id: intent
  resource: docs/items/ext-0018-wertentwicklung-der-offenen-papiere-in-der/intent.md
  title: Intent ext-0018
- id: wireframe
  resource: docs/items/ext-0018-wertentwicklung-der-offenen-papiere-in-der/wireframe.html
  title: Wireframe ext-0018
adrs: ['0005']
triggers: []
---

## Overview

`domain/performance.py` bekommt den Typ `Performance` und die reine
Funktion `performance(position, series, today)`. `Orderbook.analysis`
rechnet für jede offene Position eine Zeile aus ihrer Kursreihe
(`price_series`) und legt die Zeilen als `Analysis.performance` ab, nach
Name sortiert. `analysis.html` zeigt sie als Tabelle, mit dem leeren
Zustand, wenn keine Position offen ist (AC-1, AC-2, AC-5). Für das
Diagramm gibt `app.py` die Kursreihen und den heutigen Tag als Daten
mit. `charts.js` schneidet jede Reihe auf den gewählten Zeitraum zu,
normiert sie auf 100 % und zeichnet sie neu, wenn ein Knopf gewählt wird
oder das Theme wechselt (AC-3, AC-4, AC-6). Wie der Abschnitt aussieht,
zeigt `wireframe.html`.

## Design

**Kurse:** Die Reihe eines Papiers ist `price_series(trades, manual,
fetched)`, ein Kurs je Tag, nach Vorrang gewählt wie heute. Der letzte
Kurs ist `position.price`, also der aktuelle Kurs der Positionsseite.
Andere Quellen gibt es nicht, und nachgeladen wird nichts.

**YTD:** Die Basis ist der letzte Kurs der Reihe am oder vor dem 31.12.
des Vorjahres von `today`. `ytd = price / basis - 1`; ohne Basis ist es
`None` (AC-2).

**Abstand zum 52-Wochen-Hoch:** Das Hoch ist der größte Kurs der Reihe
mit `today - 364 Tage <= Tag <= today`, mindestens aber der letzte Kurs.
`from_high = price / high - 1`, also immer ≤ 0. Einen Kurs gibt es immer,
weil eine offene Position mindestens den Kurs ihrer Order hat.

**Seit Kauf:** `since_purchase = price / position.avg_price - 1` mit dem
Ø-Kaufkurs ohne Kosten aus ext-0017.

Gerundet wird nicht (ADR-0005). Die Anzeige nutzt den Filter `pct` und
die Klassen `pos` und `neg` wie die Depot-Tabelle.

**Tabelle:** Sie steht in einem neuen Abschnitt „Wertentwicklung“ am Ende
von `analysis.html`, mit den Spalten nach dem Wireframe. Der Name führt
auf `/positions/{id}`. Ohne offene Position zeigt der Abschnitt
`<div class="empty">Keine offenen Positionen.</div>` (AC-5). Die
Auswertung zeigt diesen Abschnitt nur, wenn sie überhaupt Daten hat, also
nicht im heutigen leeren Zustand „Noch keine Orders erfasst.“.

**Daten des Diagramms:** `chart_data["performance"] = {"today": today,
"series": [{"label": name, "prices": [[day, price], ...]}]}`, die Reihen
vollständig und in der Reihenfolge der Tabelle. Bei etwa 250 Kursen je
Papier und Jahr bleibt das klein.

**Zeitraum:** Der Beginn ist ein Tag, abhängig von `today`:

- 1W: `today − 7 Tage`;
- 1M, 3M, 1J, 5J: derselbe Tag 1, 3, 12 oder 60 Monate früher, bei
  kürzeren Monaten der letzte Tag des Monats;
- YTD: der 31.12. des Vorjahres.

Die Basis einer Reihe ist ihr letzter Kurs am oder vor dem Beginn. Ohne
einen solchen ist es ihr erster Kurs nach dem Beginn, und die Linie
beginnt erst dort (AC-4). Jeder Punkt im Zeitraum ist `price / basis *
100`. Varianten:

- Der Server rechnet alle sechs Zeiträume vor: Die Daten wären sechsmal
  so groß, und die Regeln stünden in Python.
- Der Browser rechnet den gewählten Zeitraum aus den vollständigen
  Reihen.

Gewählt ist der Browser, weil ein Klick ohne Laden neu zeichnen muss und
die Rechnung klein ist. `today` kommt vom Server, damit die Tests
reproduzierbar bleiben.

(architect, 2026-12-19: Q1)

**Knöpfe:** `<div class="ranges" role="group" aria-label="Zeitraum">`
mit sechs `<button type="button" data-range="1W" ...>`. Der gewählte
Knopf trägt `aria-pressed="true"`; vorgewählt ist 1J. Der Stil folgt
`.btn` mit Variablen aus ext-0016. Der gewählte Zeitraum steht in einer
Variable von `charts.js`. `redraw` bei `orderbuch:theme` zeichnet mit
ihm, sodass der Zeitraum bleibt (AC-6).

**Diagramm:** Je Papier eine Linie mit `symbol: "none"`, die Reihenfarben
wie in ECharts vorgegeben (ext-0016 Q1). Die Y-Achse zeigt Prozent mit
`scale: true` und eine gestrichelte Linie bei 100 % in `--muted`. Der
Tooltip mit `trigger: "axis"` nennt das Datum und je Papier „Name:
108,40 %“. Achsen und Legende kommen über `axis()` und `legend()` wie in
den übrigen Diagrammen.

## Interfaces

Keine. `GET /analysis` zeigt einen weiteren Abschnitt. Die Daten des
Diagramms stehen nur in der Seite und bekommen den Schlüssel
`performance`.

## Program design

```python
# domain/performance.py
@dataclass(frozen=True)
class Performance:
    position: PositionValue
    ytd: Decimal | None
    from_high: Decimal
    since_purchase: Decimal
    prices: list[tuple[date, Decimal]]


def performance(
    position: PositionValue, series: Sequence[tuple[date, Decimal]], today: date
) -> Performance: ...


# application/orderbook.py
@dataclass(frozen=True)
class Analysis:
    ...
    performance: list[Performance] = field(default_factory=list)


# Orderbook.analysis: je offener Position aus depot(include_closed=True)
#   series = price_series(trades, manual, fetched) der SecurityData derselben id
#   performance(position, [(d, p) for d, p, _ in series], today)
```

```text
charts.js
  RANGES = {"1W": days 7, "1M": months 1, "3M": months 3, "YTD": year end, "1J": months 12, "5J": months 60}
  rangeStart(today, key) -> ISO-Tag
  normalize(prices, start) -> [[day, pct]] (Basis wie unter Design)
  performanceChart(data, colours, key)
  Klick auf [data-range]: key setzen, aria-pressed setzen, performanceChart neu
  render() und redraw() nutzen den gesetzten key
```

- **AC-1, AC-2, AC-5:** `GET /analysis` → `Orderbook.analysis` →
  `performance` → `analysis.html`.
- **AC-3, AC-4:** `chart_data.performance` → `render` →
  `performanceChart(…, "1J")`; Klick → `performanceChart(…, key)`.
- **AC-6:** `orderbuch:theme` → `redraw` → `render` mit gesetztem key.

## Risks and triggers

- **Monatsrechnung im Browser:** Der Beginn „derselbe Tag n Monate
  früher“ muss Monatsenden und Schaltjahre richtig behandeln. Die
  Node-Tests prüfen den 31.03. → 29.02. (1M) und den 29.02. → 28.02.
  (1J).
- **Wenige Kurse:** Bei 1W liegen oft nur fünf Kurse im Zeitraum. Eine
  Reihe ohne Kurs im Zeitraum fehlt im Diagramm; der Hinweis aus AC-4
  deckt das mit ab.
- **Größe:** etwa 500 Zeilen in zwei Increments.
- Keine Trigger: keine Abhängigkeit, Schnittstelle, kein Schema, kein
  Sicherheitspfad, keine personenbezogenen Daten.

## Decisions

- Der Browser rechnet den Zeitraum aus den vollständigen Reihen (Q1).
- Abschnitt in der Auswertung statt eigener Seite; nur offene Positionen;
  nur gespeicherte Kurse (Produktinhaber, 2026-12-19).
