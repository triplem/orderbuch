---
schema: synapse/v1
type: spec
id: 'ext-0003'
title: 'Order und Wertpapier korrigieren und löschen'
description: 'Neue Routen bearbeiten und löschen Kauforders und bearbeiten Wertpapiere, die Routen und Templates aus ext-0002 bekommen englische Namen; die Validierung wird wiederverwendet, die Repositories lernen UPDATE und DELETE, das Schema bleibt.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-10T20:55:00+01:00'
sources:
- id: intent
  resource: docs/items/ext-0003-order-und-wertpapier-korrigieren-und-loeschen/intent.md
  title: Intent ext-0003
- id: wireframe
  resource: docs/items/ext-0003-order-und-wertpapier-korrigieren-und-loeschen/wireframe.html
  title: Wireframe ext-0003
- id: spec-ext-0002
  resource: docs/items/ext-0002-durchstich-kauf-kurs-und-gewinn/spec.md
  title: Spec ext-0002
adrs: ['0002', '0003', '0004', '0005']
triggers: [interface]
---

<!-- A spec describes its item as it was approved and is not kept current;
behaviour changed later lives in later items and in the ADRs
(docs/adr/README.md). -->

## Overview

Jede Zeile der Orders auf der Positionsseite bekommt „Bearbeiten“ und
„Löschen“, der Kopf der Position „Wertpapier bearbeiten“ (Wireframe,
Ansicht 1). Das Formular „Order bearbeiten“ ändert die Felder einer
Kauforder und ihr Wertpapier mit denselben Prüfungen wie beim Erfassen
(AC-1, AC-2, AC-3). Das Formular „Wertpapier bearbeiten“ ändert Name, Typ
und ISIN und weist eine doppelte oder ungültige ISIN und einen leeren
Namen ab (AC-4, AC-5). „Löschen“ fragt mit `hx-confirm` nach und löscht
die Order (AC-6); hat das Wertpapier danach keine Order mehr, führt die
Seite zum Depot, das Wertpapier ohne Orders nicht zeigt (AC-7). Alles
liegt in der SQLite-Datei aus ext-0002 (AC-8). Bewertung und Depot
rechnen wie bisher aus Orders und Kursen; nichts Abgeleitetes wird
gespeichert (ADR-0002). Die Routen und Templates aus ext-0002 bekommen
englische Namen nach der neuen Regel in ADR-0003 (AC-9).

**Voraussetzung:** Die Depotübersicht (`GET /`, `Orderbook.depot`) kommt
mit ext-0002 INC-4. Das erste Increment von ext-0003 läuft erst, wenn
ext-0002 vollständig auf `main` liegt.

## Design

- **Seiten statt Inline-Bearbeitung.** Order und Wertpapier werden auf
  eigenen Seiten bearbeitet (Wireframe, Ansichten 2 und 3; Produktinhaber,
  2026-12-10). Die Formulare folgen dem Muster des Kaufformulars: mit
  `HX-Request` tauscht htmx nur das Formular aus, ohne den Header kommt
  die ganze Seite oder ein 303; nach Erfolg `HX-Redirect` bzw. 303 zur
  Position.
- **Order bearbeiten.** Das Formular ist mit den gespeicherten Werten
  gefüllt. Die Auswahl „Wertpapier“ zeigt alle Wertpapiere; ein anderes
  ordnet die Order um (AC-3), ein neues Wertpapier lässt sich hier nicht
  anlegen. Die Prüfung ist `validate_purchase` aus ext-0002 mit Pflicht
  auf ein bekanntes Wertpapier, damit die Meldungen gleich lauten (AC-2).
  Nach dem Speichern führt die Seite zur Position, zu der die Order jetzt
  gehört.
- **Wertpapier bearbeiten.** Die Prüfung der Stammdaten wird aus
  `_new_security` als `validate_security` herausgelöst und vom
  Kaufformular weiter genutzt. Die Eindeutigkeit der ISIN prüft die
  Anwendung mit `securities.by_isin` vor dem UPDATE; die Bedingung
  `UNIQUE` des Schemas bleibt die letzte Sicherung. Meldung:
  „Diese ISIN gehört schon zu …“ mit dem Namen des anderen Wertpapiers
  (Wireframe, Ansicht 3b).
  (architect, 2026-12-10)
- **Löschen.** Der Knopf „Löschen“ ist ein Formular mit `POST` und
  `hx-confirm` mit dem Text aus dem Wireframe (Ansicht 4). Bricht man ab,
  sendet htmx nichts (AC-6). Danach `HX-Redirect` bzw. 303 zur Position,
  oder zum Depot `/`, wenn das Wertpapier keine Order mehr hat (AC-7).
- **Wertpapier ohne Orders.** `Orderbook.depot` lässt Wertpapiere ohne
  Order aus, und `GET /positions/{id}` eines solchen Wertpapiers leitet
  mit 303 zum Depot, statt an `value_position` zu scheitern, das eine
  Position ohne Kauf ablehnt. Das Wertpapier und seine Kurse bleiben in
  der Auswahl des Kaufformulars (AC-7).
  (architect, 2026-12-10)
- **Unbekannte Ids.** Eine unbekannte Order- oder Wertpapier-Id in einer
  Route ergibt 404, wie bei der Position aus ext-0002.
- **Englische Namen (AC-9).** Pfade der Routen, Templates, ids im HTML
  und Namen der Testdateien werden englisch (ADR-0003); Texte der
  Oberfläche bleiben deutsch. Die alten deutschen Pfade entfallen ohne
  Weiterleitung und antworten mit 404: die Anwendung läuft lokal für
  einen Nutzer und hat kein öffentliches API (architect, 2026-12-10).
  Umbenannt wird, was ext-0002 bis INC-4 anlegt:

  | ext-0002 | ext-0003 |
  | --- | --- |
  | `GET /kauf` | `GET /purchases/new` |
  | `POST /kauf` | `POST /purchases` |
  | `GET /kauf/neues-wertpapier` | `GET /purchases/new/security-fields` |
  | `GET /positionen/{id}` | `GET /positions/{id}` |
  | `POST /positionen/{id}/kurs` | `POST /positions/{id}/prices` |
  | `kauf.html`, `_kauf_form.html` | `purchase.html`, `_purchase_form.html` |
  | `_neues_wertpapier.html` | `_security_fields.html` |
  | `_position_body.html` | bleibt |
  | ids `kauf-form`, `neues-wertpapier` | `purchase-form`, `security-fields` |
  | `tests/web/test_kauf.py`, `test_kurs.py` | `test_purchase.py`, `test_prices.py` |

  Ein Template mit deutschem Namen aus ext-0002 INC-4 wird ebenso
  umbenannt. `GET /` bleibt das Depot.

## Interfaces

- **HTTP-Routen** (nur 127.0.0.1): die Routen aus ext-0002 unter neuen
  Pfaden (Tabelle in Design), dazu neu:
  - `GET /orders/{id}/edit`, `POST /orders/{id}/edit`
  - `POST /orders/{id}/delete`
  - `GET /securities/{id}/edit`, `POST /securities/{id}/edit`

  Die Formularfelder heißen wie im Kaufformular (`security_id`, `date`,
  `quantity`, `price`, `costs`, `venue`, `note`; `name`, `type`, `isin`).
  (architect, 2026-12-10)
- **Schema:** keine Änderung; nur UPDATE und DELETE auf `trade` und
  `security`.
- **Befehl:** keine Änderung.

## Program design

```python
# domain/validation.py
DUPLICATE_ISIN = "Diese ISIN gehört schon zu „{name}“."
def validate_security(name: str, type_text: str, isin: str,
                      security_id: int | None) -> Security | list[FieldError]
    # aus _new_security herausgelöst; validate_purchase nutzt es für ein neues Wertpapier
def validate_purchase_edit(form: PurchaseForm, purchase_id: int,
                           today: date) -> Purchase | list[FieldError]
    # wie validate_purchase, aber security_id ist Pflicht; ein neues Wertpapier gibt es hier nicht

# domain/ports.py  (Ergänzungen der Protocols)
class SecurityRepository: ...; update(s: Security) -> None
class PurchaseRepository: ...; get(id: int) -> Purchase | None; update(p: Purchase) -> None;
    delete(id: int) -> None

# application/orderbook.py  (Ergänzungen)
class Orderbook:
    purchase(purchase_id: int) -> Purchase | None
    correct_purchase(purchase_id: int, form: PurchaseForm) -> int | list[FieldError] | None
        # Security-Id der Order nach dem Speichern; None: Order unbekannt
    delete_purchase(purchase_id: int) -> DeleteResult | None   # None: Order unbekannt
    security(security_id: int) -> Security | None
    correct_security(security_id: int, name: str, type_text: str,
                     isin: str) -> list[FieldError] | None
        # []: gespeichert; None: Wertpapier unbekannt
    position(security_id: int) -> PositionValue | None   # None auch ohne Order
    depot() -> DepotValue                                # ohne Wertpapiere ohne Order

@dataclass(frozen=True) class DeleteResult: security_id: int; remaining: int
    # remaining: Zahl der Orders, die das Wertpapier nach dem Löschen noch hat

# adapters/sqlite/repositories.py: UPDATE security/trade, DELETE FROM trade WHERE id = ?
# adapters/web/app.py: Routen oben; Templates order_edit.html, _order_form.html,
#   security_edit.html, _security_form.html; _position_body.html mit den Aktionen
```

**Aufrufketten.**

- AC-1, AC-2, AC-3: `POST /orders/{id}/edit` →
  `Orderbook.correct_purchase` → `validate_purchase_edit` → (Fehler:
  Formular mit `FieldError`) oder `UnitOfWork`: `purchases.get`,
  `securities.get` (Ziel-Wertpapier), `purchases.update` → `HX-Redirect`
  zu `/positions/{security_id}`.
- AC-4, AC-5: `POST /securities/{id}/edit` →
  `Orderbook.correct_security` → `validate_security` →
  `securities.by_isin` (gehört die ISIN einem anderen?) →
  `securities.update` → `HX-Redirect` zu `/positions/{id}`.
- AC-6, AC-7: `POST /orders/{id}/delete` → `Orderbook.delete_purchase` →
  `purchases.get`, `purchases.delete`, `purchases.for_security` →
  `HX-Redirect` zu `/positions/{security_id}` oder, bei `remaining == 0`,
  zu `/`.
- AC-7: `GET /` → `Orderbook.depot` überspringt Wertpapiere ohne Order;
  `GET /positions/{id}` → `Orderbook.position` gibt `None` ohne Order →
  303 zu `/`, wenn das Wertpapier existiert, sonst 404.
- AC-9: alle Routen in `adapters/web/app.py` und alle Verweise in den
  Templates (`href`, `action`, `hx-get`, `hx-post`, `hx-target`); eine
  Suche `git grep -n -e /kauf -e /positionen -e neues-wertpapier src tests`
  findet nach dem Umbenennen nichts mehr.
- AC-8: wie AC-9 aus ext-0002; die Änderungen laufen durch dieselbe
  `UnitOfWork` mit Commit.

**Tests nach ADR-0004.** Unit: `validate_security` und
`validate_purchase_edit` mit fester `Clock` (AC-2, AC-5),
`Orderbook` mit einer `UnitOfWork` im Speicher oder der temporären Datei
für Umhängen, doppelte ISIN und Löschen (AC-3, AC-5, AC-6, AC-7).
Integration: UPDATE und DELETE, Schließen und Wiederöffnen (AC-8). Web:
TestClient für jede neue Route mit und ohne `HX-Request`, die Zahlen aus
AC-1 und AC-6, das Attribut `hx-confirm` am Knopf „Löschen“ (AC-6) und
das Depot nach dem Löschen der einzigen Order (AC-7), die neuen Pfade
und 404 für die alten (AC-9). Die Web-Tests aus ext-0002 ziehen auf die
neuen Pfade und Dateinamen um.

## Risks and triggers

- **interface:** neue und umbenannte Routen der Oberfläche; kein
  öffentliches API. Lesezeichen auf alte Pfade enden in 404.
- **Löschen ohne JavaScript:** Ohne htmx sendet der Knopf das Formular
  ohne Rückfrage und löscht sofort. Der Architekt nimmt das in Kauf
  (siehe Decisions); die Tests prüfen, dass der Knopf `hx-confirm`
  trägt, nicht den Dialog des Browsers.
- **Wertpapier ohne Orders** war in ext-0002 nicht möglich; Depot und
  Position müssen es ab jetzt aushalten (Design). Ein Test deckt beide
  Stellen ab.
- **ISIN-Änderung und Kursabruf:** ein späterer Kursabruf (US-04) liest
  die ISIN; eine korrigierte ISIN gilt ab dem nächsten Abruf. Kein
  Handlungsbedarf in diesem Item.
- Keine neue Abhängigkeit, kein neues Schema.

## Decisions

- Rückfrage beim Löschen mit `hx-confirm` statt einer eigenen Seite:
  weniger Code; ohne JavaScript löscht der Knopf ohne Rückfrage
  (architect, 2026-12-10).
- Bearbeiten auf eigenen Seiten, Aktionen je Order-Zeile, nach dem
  Löschen der einzigen Order zum Depot (Produktinhaber, 2026-12-10).
- Das Wertpapier bleibt beim Löschen der letzten Order mit seinen Kursen
  erhalten (Produktinhaber, 2026-12-09).
- Englische Namen für Routen, Templates, ids und Dateien, deutsche Texte
  der Oberfläche; als Regel in ADR-0003 (architect, 2026-12-10).
- Die alten Routen benennt dieses Item um, kein eigenes Item
  (architect, 2026-12-10).
