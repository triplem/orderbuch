---
schema: synapse/v1
type: plan
id: 'ext-0026'
title: 'Gebühren-Hinweis in den Orderformularen'
description: 'Ein Increment: cost_hint in der Domain, das Fragment _cost_hint.html mit dem Endpunkt GET /orders/cost-hint und seine Einbindung in die drei Orderformulare.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-22T09:13:44+01:00'
sources:
- id: spec
  resource: docs/items/ext-0026-gebuehren-hinweis-in-den-orderformularen/spec.md
  title: Spec ext-0026
- id: wireframe
  resource: docs/items/ext-0026-gebuehren-hinweis-in-den-orderformularen/wireframe.html
  title: Wireframe ext-0026
increments:
- id: INC-1
  title: Gebühren-Hinweis in Kauf, Verkauf und Order bearbeiten
  covers: [AC-1, AC-2, AC-3, AC-4, AC-5]
  lines: 260
  paths:
  - src/orderbuch/domain/validation.py
  - src/orderbuch/adapters/web/app.py
  - src/orderbuch/adapters/web/templates/_cost_hint.html
  - src/orderbuch/adapters/web/templates/_purchase_form.html
  - src/orderbuch/adapters/web/templates/_sale_form.html
  - src/orderbuch/adapters/web/templates/_order_form.html
  - tests/**
---

Ein Increment: Rechnung, Fragment und Einbindung sind ein Verhalten,
und keines davon lässt sich ohne die anderen im Formular sehen.

(architect, 2026-12-22: Q1)

## Increments

### INC-1

**Tests zuerst** (sie scheitern, weil `cost_hint`, `CostHint`, der
Endpunkt `/orders/cost-hint` und das Fragment fehlen):

- `tests/unit/test_validation.py`: 1 × 16,40 mit Kosten 12,40 gibt
  `CostHint` mit dem Volumen 16,40 und einem Anteil, der mit `pct`
  75,61 ergibt (AC-1); 100 × 18,00 mit 12,40 gibt `None`, 10 × 62,00
  mit 12,40 den Anteil genau 0,02 (AC-2); ein leeres Feld, Stück „abc“,
  Kurs 0 und Kosten −1 geben `None`; der Kurs „1.000,50“ wird wie im
  Formular gelesen (AC-3).
- `tests/web/test_cost_hint.py`: `GET /orders/cost-hint` mit
  1 / 16,40 / 12,40 liefert `<p id="cost-hint" class="msg"` mit dem Text
  aus AC-1; mit 100 / 18,00 / 12,40 und mit Stück „abc“ das leere
  `<p id="cost-hint" hidden`, beide mit Status 200 (AC-1 bis AC-3). Die
  Seiten „Kauf erfassen“, „Verkauf erfassen“ und „Order bearbeiten“
  enthalten `#cost-hint` mit `hx-get="/orders/cost-hint"` und
  `hx-trigger="input from:closest form delay:300ms"`; „Order
  bearbeiten“ einer gespeicherten Order 1 × 16,40 mit 12,40 zeigt den
  Text beim Öffnen, ebenso das Kaufformular, das nach einem Fehler (etwa
  ohne Datum) mit 1 / 16,40 / 12,40 zurückkommt (AC-4). Ein Kauf mit 1 ×
  16,40 und 12,40 wird gespeichert und steht danach in der Position
  (AC-5).

**Code** nach dem Program design der Spec: `COST_HINT_SHARE`,
`CostHint` und `cost_hint` in `domain/validation.py`; die globale
Jinja-Funktion `cost_hint` und der Endpunkt `cost_hint_fragment` in
`app.py`; das Fragment `_cost_hint.html` und seine Einbindung nach dem
Feld `costs` in den drei Formularen.

**Prüfung:** `uv run poe check` scheitert am Commit der Tests und ist am
Tip grün. Von Hand im Browser: in „Kauf erfassen“ 1 / 16,40 / 12,40
tippen, der Hinweis kommt ohne Neuladen; auf 100 Stück ändern, er
verschwindet; hell und dunkel.

## Risks

- **Doppelte Rechnung:** Endpunkt und erstes Zeichnen rufen dieselbe
  Funktion; ein Test je Weg hält sie gleich.
- **Prüfungen des Builds:** `vulture` könnte den Endpunkt als ungenutzt
  melden, wenn ihn nur der Router ruft; die übrigen Endpunkte von
  `app.py` zeigen, wie das bisher gelöst ist.
