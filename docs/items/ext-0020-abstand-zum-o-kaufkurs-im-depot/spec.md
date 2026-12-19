---
schema: synapse/v1
type: spec
id: 'ext-0020'
title: 'Abstand zum Ø-Kaufkurs im Depot'
description: 'PositionValue bekommt den Abstand des Kurses zum Ø-Kaufkurs, DepotColumn die Spalte avg_price_gap mit Sortierschlüssel, und _depot_table.html zeigt Spalte und Marke „unter Ø-Kaufkurs“ am Namen.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-19T23:04:17+01:00'
sources:
- id: intent
  resource: docs/items/ext-0020-abstand-zum-o-kaufkurs-im-depot/intent.md
  title: Intent ext-0020
- id: wireframe
  resource: docs/items/ext-0020-abstand-zum-o-kaufkurs-im-depot/wireframe.html
  title: Wireframe ext-0020
adrs: ['0005']
triggers: []
---

## Overview

`value_position` in `domain/valuation.py` rechnet je offener Position
den Abstand `avg_price_gap = (Kurs − Ø-Kaufkurs) / Ø-Kaufkurs` und legt
ihn in `PositionValue` ab; bei einer geschlossenen Position ist er
`None` (AC-1 bis AC-3). `DepotColumn` bekommt die Spalte
`AVG_PRICE_GAP` mit eigenem Sortierschlüssel (AC-4). Ausblenden und
Adresse übernehmen die Spalte über das vorhandene `DepotView` von
selbst (AC-5). `_depot_table.html` zeigt die Spalte hinter
„Gewinn (%)“ und die Marke „unter Ø-Kaufkurs“ am Namen. Wie die Tabelle
aussieht, zeigt `wireframe.html`.

## Design

**Wert:** Der Abstand ist ein Verhältnis wie `gain_pct` und wird wie es
intern nicht gerundet (ADR-0005). Der Filter `pct` zeigt ihn auf zwei
Nachkommastellen, ohne Zeichen %, das in der Überschrift steht. Er
bezieht sich auf `avg_price`, den Ø-Kaufkurs ohne Kosten aus ext-0017,
und auf `price.price`, den Kurs, den die Zeile zeigt, gleich welcher
Herkunft (abgerufen, manuell oder Order).

**Wo gerechnet wird:** Zwei Wege wurden verglichen.

- Im Template aus `avg_price` und `price.price`: kein neues Feld, aber
  die Sortierung braucht den Wert ohnehin in der Domain, und Jinja
  rechnete dann dasselbe ein zweites Mal.
- Als Feld in `PositionValue` (gewählt): ein Ort für Anzeige, Farbe,
  Marke und Sortierung, getestet in `tests/unit/test_valuation.py`.

**Farbe und Marke:** Die Zelle nimmt das vorhandene Makro `gain_class`:
negativ in der Farbe für Verlust, positiv für Gewinn, null ohne Farbe.
Die Marke erscheint, wenn `avg_price_gap < 0` ist. Beide folgen dem
ungerundeten Wert, wie die Farbe der übrigen Prozentspalten. Liegt der
Kurs nur um Bruchteile eines Hundertstelprozents unter dem Ø-Kaufkurs,
zeigt die Zelle „0,00“ in der Farbe für Verlust, und die Marke steht da,
denn der Kurs liegt tatsächlich darunter.

(agent's choice, to confirm: Q1)

Die Marke ist `<span class="tag below">unter Ø-Kaufkurs</span>` hinter
der Marke Aktie/ETF. `base.html` bekommt dafür die Regel
`.tag.below { color: var(--neg); border-color: var(--neg); }`, weil
`.tag` die Farbe von `.neg` überschreibt (gleiche Spezifität, `.tag`
steht später). Über die Variable folgt sie dem dunklen Theme.

**Spalte:** `AVG_PRICE_GAP = "avg_price_gap"` steht in `DepotColumn`
hinter `GAIN_PCT`, und in der Liste `headings` des Templates mit der
Beschriftung „Abstand zum Ø-Kaufkurs (%)“ an derselben Stelle. Sie ist
ohne gewählte Ansicht sichtbar. Das Menü „Spalten“ liest `headings`, die
Adresse `DepotColumn`; beides nimmt die Spalte ohne Änderung an
`app.py` auf.

**Zeilen:**

- Offene Position: die Zelle mit `avg_price_gap|pct` hinter
  `gains(position)`.
- Geschlossene Position: „–“ an derselben Stelle.
- Summenzeile: eine leere Zelle. Das Makro `gains` dient auch der
  Summe; darum steht die neue Zelle nicht in ihm, sondern in jeder Zeile
  hinter dem Aufruf.

**Sortierung:** `_SORT_KEYS[AVG_PRICE_GAP] = lambda p: p.avg_price_gap`.
Eine geschlossene Position hat `None` und steht nach `sort_positions`
in beiden Richtungen am Ende; gleiche Werte stehen nach Name. Die
Spalte kommt zusätzlich in `_OPEN_SHARE_COLUMNS`, damit sie dort steht,
wo die übrigen Spalten offener Anteile stehen.

## Interfaces

Der Wert `avg_price_gap` kommt zu den Werten des Parameters `sort` und
der Liste `hide` der Depotadresse hinzu; die übrigen Werte bleiben. Kein
Schema, keine Datei, kein Schlüssel der Konfiguration.

## Program design

```text
domain/model.py
  class DepotColumn(StrEnum): ... GAIN_PCT; AVG_PRICE_GAP = "avg_price_gap"; REALIZED ...

domain/valuation.py
  @dataclass PositionValue: ... avg_price; avg_price_gap: Decimal | None (nach gain_pct) ...
  value_position(...):
    avg_price_gap = (point.price - avg_price) / avg_price if avg_price else None
  _OPEN_SHARE_COLUMNS |= {AVG_PRICE_GAP}
  _SORT_KEYS[AVG_PRICE_GAP] = lambda p: p.avg_price_gap

templates/_depot_table.html
  headings: ... (GAIN_PCT, "Gewinn (%)"), (AVG_PRICE_GAP, "Abstand zum Ø-Kaufkurs (%)"), (REALIZED, ...)
  name: ... {% if position.avg_price_gap is not none and position.avg_price_gap < 0 %}
              <span class="tag below">unter Ø-Kaufkurs</span>{% endif %}
  offen:        gains(position) · cell(AVG_PRICE_GAP, gain_class(gap)) gap|pct · realized(position)
  geschlossen:  ... GAIN_PCT – · cell(AVG_PRICE_GAP) – · realized(position)
  Summe:        gains(depot) · cell(AVG_PRICE_GAP) leer · realized(depot)

templates/base.html
  .tag.below { color: var(--neg); border-color: var(--neg); }
```

`avg_price` ist bei einer offenen Position nie null, weil ein Kauf einen
positiven Preis hat (Validierung bei der Erfassung); die Bedingung
`if avg_price` deckt nur den Fall `None` ab.

- **AC-1, AC-2:** `tests/unit/test_valuation.py` rechnet 16,40 €
  gegen 15,06 €, 19,42 € und 16,40 €; `tests/web/test_depot.py` liest
  die Zellen −8,17, 18,41 und 0,00, ihre Klassen und die Marke.
- **AC-3:** geschlossene Position im Unit-Test mit `None`, im Web-Test
  „–“ ohne Marke und die leere Zelle der Summenzeile.
- **AC-4:** `tests/unit/test_valuation.py` sortiert nach
  `AVG_PRICE_GAP` in beiden Richtungen mit einer geschlossenen Position
  am Ende; `tests/web/test_depot_view.py` nimmt die Spalte in seine
  Liste der Überschriften auf.
- **AC-5:** `tests/web/test_depot_view.py` blendet die Spalte über
  `hide=avg_price_gap` aus und findet die Marke weiter.

## Risks and triggers

- **Vorhandene Tests mit fester Spaltenzahl** oder Liste der
  Überschriften brechen mit der neuen Spalte. Der Lauf passt sie an;
  das gehört zum Increment.
- **Verwechslung mit „Gewinn (%)“:** Der Abstand misst ohne Kosten und
  weicht darum von „Gewinn (%)“ ab, das die Kosten einrechnet. Die
  Überschrift nennt den Ø-Kaufkurs ausdrücklich.
- **Breite der Tabelle:** Eine dreizehnte Spalte macht die Tabelle
  breiter; ausblenden lässt sie sich wie jede andere.
- Keine Trigger: keine Abhängigkeit, kein Schema, kein Sicherheitspfad;
  personenbezogene Daten behandelt das Item nicht.

## Decisions

- Der Abstand ist ein Feld von `PositionValue`, nicht im Template
  gerechnet, damit Sortierung und Anzeige denselben Wert nehmen.
- Farbe und Marke folgen dem ungerundeten Wert (Q1 oben).
