---
schema: synapse/v1
type: spec
id: 'ext-0009'
title: 'Deutsches Datum in Formularen und kleine Fehler'
description: 'Das Makro field baut Datumsfelder als Textfelder TT.MM.JJJJ, die Vorbelegung nimmt das deutsche Format und für den Kurs das Datum der Uhr; attrs wird nicht mehr escaped; die Depotübersicht fragt bei leerer Liste nach ausgeblendeten Positionen.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-13T15:20:00+01:00'
sources:
- id: intent
  resource: docs/items/ext-0009-deutsches-datum-in-formularen-und-kleine-fehler/intent.md
  title: Intent ext-0009
adrs: []
triggers: []
---

## Overview

Das Makro `field` gibt jedes Datumsfeld als Textfeld mit dem Platzhalter
„TT.MM.JJJJ“ aus (AC-1); die Vorbelegung nimmt das deutsche Format, und
das Kursformular bietet das Datum der Uhr an (AC-2). Die Prüfung der
Eingabe bleibt, wie sie ist, denn sie versteht TT.MM.JJJJ schon (AC-3).
`attrs` wird im Makro nicht mehr escaped (AC-4). Die Depotübersicht
zeigt ihre Tabelle, sobald es eine Position gibt, auch eine
ausgeblendete geschlossene (AC-5).

**Voraussetzung:** ext-0002 bis ext-0007 liegen auf `main`.

## Design

- **Datumsfeld.** `_field.html`: Ist `type` `"date"`, gibt das Makro
  `type="text"` und `placeholder="TT.MM.JJJJ"` aus. Die fünf Formulare
  rufen es schon mit `type="date"` auf und bleiben unverändert. Ein
  Textfeld statt `<input type="date">`, weil der Browser dessen Format
  nach seiner eigenen Sprache wählt und die Seite das nicht ändern kann
  (Produktinhaber, 2026-12-13).
- **Eingabe.** `_parse_date` in `domain/validation.py` nimmt TT.MM.JJJJ
  mit ein- oder zweistelligem Tag und Monat sowie ISO; es bleibt
  unverändert. Nach einem Fehler gibt das Formular die Eingabe so zurück,
  wie sie kam.
- **Vorbelegung.** `_edit_form` und `dividend_edit_page` in `app.py`
  nehmen `_german_date` statt `isoformat()`. Das Kursformular bekommt
  `_german_date(Orderbook.today())`; dafür gibt `Orderbook.today()` das
  Datum seiner Uhr zurück, damit der Web-Adapter keine eigene Uhr braucht.
  Kauf, Verkauf und Dividende erfassen bleiben ohne Vorbelegung, wie
  bisher.
- **Attribute.** `{{ attrs|safe }}` in `_field.html`; die Werte stehen
  fest in den Templates und kommen nie aus einer Eingabe.
- **Leeres Depot.** `_depot_response` in `app.py` setzt `has_positions`:
  wahr, wenn die angezeigte Liste Positionen hat oder
  `Orderbook.depot(include_closed=True)` welche liefert. Die zweite
  Abfrage läuft nur bei leerer Liste. `depot.html` fragt `has_positions`
  statt `depot.positions or depot.realized` (Produktinhaber, 2026-12-13).

## Interfaces

Keine. Die Formulare senden `date` weiter als Text; der Server nimmt
TT.MM.JJJJ und ISO an wie bisher.

## Program design

```python
# application/orderbook.py
class Orderbook:
    def today(self) -> date              # neu: Datum der Uhr

# adapters/web/app.py
def _new_price_fields(request) -> PriceFields   # neu: Datum der Uhr, deutsch
# _edit_form, dividend_edit_page: _german_date statt isoformat()
# _depot_response: context["has_positions"]

# templates/_field.html: type "date" -> text + placeholder; attrs|safe
# templates/depot.html: {% if has_positions %}
```

**Aufrufketten.**

- AC-1, AC-4: jedes Formular → Makro `field`.
- AC-2: `GET /orders/{id}/edit` → `_edit_form`; `GET /dividends/{id}/edit`
  → `dividend_edit_page`; `GET /positions/{id}` → `_position_response` →
  `_new_price_fields` → `Orderbook.today`.
- AC-3: `POST` der Formulare → `_parse_date` (unverändert).
- AC-5: `GET /` → `_depot_response` → `Orderbook.depot` (zweimal bei
  leerer Liste) → `depot.html`.

**Tests nach ADR-0004.** Web: alle fünf Formulare ohne `type="date"` und
mit Platzhalter; Vorbelegung bei Order, Dividende und Kurs; Eingaben
„1.8.2025“, „01.08.2025“, „31.02.2025“, „August“; Attribute ohne `&#34;`;
Depot nur aus geschlossener Position mit Gewinn 0 und Dividende; leeres
Depot ohne Orders.

## Risks and triggers

- Keine Trigger: keine Schnittstelle, kein Schema, keine Abhängigkeit.
- **Kein Kalender mehr:** Wer den Kalender des Browsers nutzte, tippt das
  Datum jetzt; das ist gewollt (Produktinhaber, 2026-12-13).
- **`|safe`:** nur für feste Werte aus den Templates; eine Eingabe darf
  nie in `attrs` landen.

## Decisions

- Textfeld TT.MM.JJJJ statt `<input type="date">` oder eigenem Kalender
  (Produktinhaber, 2026-12-13).
- Leeres Depot über eine zweite Abfrage in der Route statt einer Zahl in
  `DepotValue` (Produktinhaber, 2026-12-13).
- Volles Profil, damit das Kursformular das Datum der Uhr anbieten kann
  (Produktinhaber, 2026-12-13).
