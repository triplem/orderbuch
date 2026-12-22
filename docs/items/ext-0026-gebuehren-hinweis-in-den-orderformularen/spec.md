---
schema: synapse/v1
type: spec
id: 'ext-0026'
title: 'Gebühren-Hinweis in den Orderformularen'
description: 'cost_hint in domain/validation.py rechnet aus Stück, Kurs und Kosten den Anteil der Kosten am Ordervolumen; das Fragment _cost_hint.html zeigt ihn ab 2 % unter dem Feld Kosten der drei Orderformulare, beim ersten Zeichnen über eine Jinja-Funktion und beim Tippen über GET /orders/cost-hint.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-22T09:13:07+01:00'
sources:
- id: intent
  resource: docs/items/ext-0026-gebuehren-hinweis-in-den-orderformularen/intent.md
  title: Intent ext-0026
- id: wireframe
  resource: docs/items/ext-0026-gebuehren-hinweis-in-den-orderformularen/wireframe.html
  title: Wireframe ext-0026
adrs: ['0002', '0005']
triggers: []
---

## Overview

Eine reine Funktion `cost_hint(quantity, price, costs)` in
`domain/validation.py` liest die drei Felder so, wie sie getippt sind,
mit `parse_quantity` und `parse_decimal`, und gibt `CostHint(share,
volume)` zurück, wenn die Kosten 2 % des Ordervolumens oder mehr sind,
sonst `None`; ein leeres oder ungültiges Feld gibt `None` (AC-2, AC-3).
Das Fragment `_cost_hint.html` schreibt den Hinweis aus AC-1 in ein
`<p id="cost-hint" class="msg">` oder ein leeres, verborgenes
`<p id="cost-hint">`. Die drei Formulare binden das Fragment unter dem
Feld Kosten ein: Beim ersten Zeichnen rechnet eine Jinja-Funktion
`cost_hint` aus den Werten des Formulars, sodass eine gespeicherte teure
Order und ein Formular nach einem Fehler den Hinweis sofort zeigen
(AC-4); beim Tippen holt htmx das Fragment von `GET /orders/cost-hint`
neu (AC-1, AC-4). Das Speichern ändert sich nicht (AC-5).

## Design

Das Wireframe `wireframe.html` zeigt das Formular mit und ohne Hinweis.

**Wo die Rechnung steht.** In der Domain, weil sie eine Regel des
Orderbuchs ist und ohne Web prüfbar sein soll (ADR-0002). Die Funktion
nimmt die getippten Texte, weil der Hinweis vor dem Speichern und vor
der Prüfung des Formulars erscheint. Sie nutzt die Parser, die auch
`validate_purchase` nutzt, damit Hinweis und Speichern dieselben Zahlen
lesen. Die Schwelle `COST_HINT_SHARE = Decimal("0.02")` ist eine
Konstante; einstellbar ist sie nicht (Out of scope).

**Wie der Hinweis beim Tippen kommt.** Verglichen:

| Weg | Aufwand | Folge |
|---|---|---|
| htmx-Anfrage an den Server | ein GET-Endpunkt, ein Fragment | dieselbe Rechnung und Rundung wie überall, kein eigenes JavaScript |
| JavaScript im Browser | ein Skript, das deutsche Zahlen liest und rundet | zweite Umsetzung von `parse_decimal` und der Rundung aus ADR-0005 |

Gewählt ist die htmx-Anfrage. Das Fragment selbst trägt
`hx-get="/orders/cost-hint"`,
`hx-trigger="input from:closest form delay:300ms"`,
`hx-include="closest form"` und `hx-swap="outerHTML"`: Jede Eingabe im
Formular fragt nach einer Pause von 300 ms einmal nach; der Endpunkt
liest nur `quantity`, `price` und `costs`.

(agent's choice, to confirm: Q1)

**Erstes Zeichnen.** Die Jinja-Funktion `cost_hint` (als globale
Funktion der Templates registriert, neben den Filtern `eur` und `pct`)
ruft die Domain-Funktion mit `form.quantity`, `form.price` und
`form.costs`. So braucht keine der drei Antworten
`_purchase_response`, `_sale_response` und `_order_response` einen
neuen Schlüssel im Kontext.

(agent's choice, to confirm: Q2)

**Darstellung.** `<p class="msg">` wie die Fehlermeldungen eines Felds,
also in der Farbe für Verlust; Anteil mit dem Filter `pct`, Volumen mit
`eur`. Ohne Hinweis bleibt ein leeres `<p id="cost-hint" hidden>`
stehen, damit htmx ein Ziel zum Ersetzen hat.

## Interfaces

- `GET /orders/cost-hint?quantity=…&price=…&costs=…` liefert das
  Fragment `_cost_hint.html`, immer mit Status 200; fehlende Parameter
  zählen als leer. Der Endpunkt dient nur den eigenen Formularen.
- Keine Änderung an Speicherwegen, Formularfeldern oder Schema.

## Program design

**Domain, `src/orderbuch/domain/validation.py`:**

```python
COST_HINT_SHARE = Decimal("0.02")

@dataclass(frozen=True)
class CostHint:
    share: Decimal   # costs / volume, ungerundet
    volume: Decimal  # quantity * price

def cost_hint(quantity: str, price: str, costs: str) -> CostHint | None:
    """The share of the costs in the volume of an order as typed, once it is 2 % or more."""
```

`None`, wenn `parse_quantity` oder `parse_decimal` von Kurs oder Kosten
`None` gibt, der Kurs nicht größer als 0 ist oder die Kosten kleiner
als 0 sind, oder wenn `costs / volume < COST_HINT_SHARE`.

**Web, `src/orderbuch/adapters/web/app.py`:**

- `_TEMPLATES.env.globals["cost_hint"] = cost_hint`.
- `@router.get("/orders/cost-hint")`
  `def cost_hint_fragment(request, quantity: str = "", price: str = "", costs: str = "") -> HTMLResponse`
  rendert `_cost_hint.html` mit `hint=cost_hint(quantity, price, costs)`.

**Templates, `src/orderbuch/adapters/web/templates/`:**

- `_cost_hint.html`: mit `hint` den Text „Die Kosten sind
  {{ hint.share|pct }} % des Ordervolumens ({{ hint.volume|eur }} €).
  Ab 2 % lohnt sich eine größere Order oder ein Sparplan.“, ohne `hint`
  das leere `<p hidden>`; beide mit `id="cost-hint"` und den
  htmx-Attributen.
- `_purchase_form.html`, `_sale_form.html`, `_order_form.html`: direkt
  nach dem Feld `costs`
  `{% with hint = cost_hint(form.quantity, form.price, form.costs) %}{% include "_cost_hint.html" %}{% endwith %}`.

**Aufrufkette je AC:**

- AC-1, AC-2: Eingabe → htmx `GET /orders/cost-hint` →
  `cost_hint_fragment` → `cost_hint` → `_cost_hint.html` ersetzt
  `#cost-hint`.
- AC-3: `cost_hint` gibt `None` → leeres Fragment; der Endpunkt prüft
  nichts sonst und meldet keinen Fehler.
- AC-4: Seite oder Formular nach Fehler → Template → Jinja-Funktion
  `cost_hint` → Fragment mit Hinweis; Verkauf und Bearbeiten wie AC-1.
- AC-5: `purchase_post`, `sale_post`, `order_edit_post` bleiben
  unverändert.

**Tests:**

- `tests/unit/test_validation.py`: 1 × 16,40 mit 12,40 gibt den Anteil
  0,7560…, gerundet 75,61, und das Volumen 16,40; 100 × 18,00 mit
  12,40 gibt `None`; 10 × 62,00 mit 12,40 gibt genau 0,02; leer, „abc“,
  Kurs 0 und negative Kosten geben `None`; „1.000,50“ als Kurs liest sich
  wie im Formular.
- `tests/web/test_cost_hint.py`: Der Endpunkt liefert den Text aus AC-1
  mit Klasse `msg`, bei 0,69 % und bei „abc“ das leere `p hidden`. Die
  Seiten „Kauf erfassen“, „Verkauf erfassen“ und „Order bearbeiten“
  enthalten das Fragment mit `hx-get="/orders/cost-hint"`; „Order
  bearbeiten“ einer gespeicherten Order 1 × 16,40 mit 12,40 zeigt den
  Text schon beim Öffnen, ebenso ein Kaufformular nach einem Fehler
  beim Speichern; mit dem Hinweis gespeicherte Orders landen wie bisher
  in der Position (AC-5).

## Risks and triggers

- **Anfragen beim Tippen:** Je Pause von 300 ms eine kleine GET-Anfrage
  an den lokalen Server; das Orderbuch läuft auf `127.0.0.1`, die Last
  ist ohne Belang.
- **Notiz im Query-String:** `hx-include="closest form"` schickt alle
  Felder mit, auch Notiz und Handelsplatz; der Server liest nur die drei
  Felder und schreibt nichts in ein Log.
- **Kein Browser in der Sandbox:** Die Tests prüfen Fragment, Endpunkt
  und Attribute; das Tippen im echten Browser prüft der Produktinhaber
  von Hand.
- Keine neue Abhängigkeit, kein Security-Pfad, kein Schema.

## Decisions

- Live-Hinweis in den Formularen Kauf, Verkauf und Order bearbeiten,
  feste Schwelle 2 %, Text mit Anteil, Volumen und Tipp (Produktinhaber,
  2026-12-22).
- Rechnung in der Domain mit den Parsern des Formulars, damit Hinweis
  und Speichern dieselben Zahlen lesen.
