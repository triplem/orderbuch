---
schema: synapse/v1
type: spec
id: 'ext-0019'
title: 'Splits bereinigen abgerufene Kurse'
description: 'Nach dem Speichern eines Abrufs sucht eine reine Funktion Sprünge über den Faktor 1,8 in den abgerufenen Kursen; nur dann fragt der Abruf PriceSource.splits, und bestätigte Splits teilen die älteren abgerufenen Kurse über upsert_fetched.'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-19T17:09:50+01:00'
sources:
- id: intent
  resource: docs/items/ext-0019-splits-bereinigen-abgerufene-kurse/intent.md
  title: Intent ext-0019
- id: adr-0008
  resource: docs/adr/0008-outbound-calls-and-secrets.md
  title: ADR-0008
adrs: ['0005', '0008']
triggers: [interface]
---

## Overview

`Orderbook._fetch_security` speichert den Abruf wie heute. Danach sucht
die reine Funktion `find_jumps` in allen abgerufenen Kursen des Papiers
Sprünge zwischen zwei aufeinanderfolgenden Kurstagen, deren Verhältnis
über 1,8 oder unter 1/1,8 liegt (AC-4). Nur wenn es einen gibt, fragt der
Abruf `PriceSource.splits` einmal für dieses Papier. `adjust` rechnet die
abgerufenen Kurse vor jedem bestätigten Split um, und `upsert_fetched`
überschreibt sie (AC-1, AC-3, AC-6). Danach gibt es keinen Sprung mehr,
also auch keine Frage mehr (AC-2). Ein unbestätigter Sprung oder ein
Fehler der Split-Daten wird zum Hinweis am Ergebnis des Abrufs, und die
Kurse bleiben (AC-5).

## Design

**Sprung:** `find_jumps(prices)` geht die abgerufenen Kurse nach Datum
durch und gibt je Sprung das Paar (letzter Tag davor, Tag des Sprungs)
zurück. Die Schwelle 1,8 nach oben und unten fängt die üblichen Splits
von 2:1 an und lässt normale Tagesbewegungen von Fonds und Aktien
außen vor. Manuelle Kurse und Kurse aus Orders zählen nicht, weil sie
nie bereinigt werden und neben abgerufenen Kursen Sprünge vortäuschen
könnten.

**Split-Daten:** `PriceSource.splits(code, exchange, since)` gibt
`list[tuple[date, Decimal]]` zurück, je Split den Tag und den Faktor für
die Kurse davor. EODHD antwortet auf `GET /api/splits/{code}.{exchange}`
mit `from` als Liste von `{"date": "2026-02-23", "split":
"25.000000/1.000000"}` (neu/alt). Der Faktor ist alt/neu, also 1/25 für
25:1 und 10 für 1:10. `since` ist der Tag vor dem frühesten Sprung. Der
Adapter nutzt `_get` wie bisher, mit denselben Meldungen und ohne
Schlüssel in einer Meldung (ADR-0008). Ob die echte Antwort so aussieht,
zeigt erst ein Abruf von Hand; die Tests nutzen einen Fake-Server wie
`tests/integration/test_eodhd.py`.

**Bestätigen und Bereinigen:** Ein Split bestätigt einen Sprung, wenn
sein Tag nach dem letzten Kurs vor dem Sprung liegt und nicht nach dem
Tag des Sprungs. `adjust(prices, splits)` multipliziert jeden
abgerufenen Kurs mit dem Produkt der Faktoren aller bestätigten Splits,
deren Tag nach dem Tag des Kurses liegt. Das Ergebnis wird kaufmännisch
auf vier Nachkommastellen gerundet, so genau wie EODHD die Kurse liefert
(ADR-0005).

(architect, 2026-12-19: Q1)

Splits, die keinen Sprung bestätigen, bleiben unbeachtet, damit ein
Kurs nie zweimal bereinigt wird. `upsert_fetched` überschreibt die
bereinigten Kurse in einer Transaktion.

**Hinweis:** `FetchResult` bekommt das Feld `note: str | None = None`.

- Bleibt ein Sprung unbestätigt, lautet es „Möglicher Split am
  23.02.2026 nicht bestätigt: EODHD meldet keinen Split.“
- Scheitert die Frage mit `PriceSourceError`, steht statt des Grundes
  dessen Meldung, etwa „EODHD meldet, dass das Tageslimit erreicht
  ist.“
- Bei mehreren Sprüngen nennt der Hinweis den frühesten.

Der Kurs des Ergebnisses bleibt gesetzt, und der Abruf der übrigen
Papiere läuft weiter (AC-5). `_depot_body.html` zeigt den Hinweis hinter
dem Kurs des Papiers in der Liste des Berichts, mit der Klasse `note`.

**Aufrufe:** Ohne Sprung braucht ein Abruf so viele Aufrufe wie heute.
Ein unbestätigter Sprung kostet bei jedem Abruf einen Aufruf, bis man
ihn bereinigt oder die Kurse von Hand korrigiert. Das nimmt die Spec in
Kauf, weil solche Sprünge selten sind.

## Interfaces

- **Port `PriceSource`:** neue Methode `splits(code, exchange, since) ->
  list[tuple[date, Decimal]]`; sie wirft `PriceSourceError` wie die
  übrigen.
- **EODHD:** neuer Pfad `splits/{ticker}` über den Adapter unter
  `adapters/prices/`, die einzige Verbindung nach außen (ADR-0008).
- **`FetchResult.note`:** neues Feld mit Vorgabe `None`.

## Program design

```python
# domain/splits.py
JUMP = Decimal("1.8")


def find_jumps(prices: Sequence[FetchedPrice]) -> list[tuple[date, date]]: ...


def adjust(
    prices: Sequence[FetchedPrice], splits: Sequence[tuple[date, Decimal]]
) -> tuple[list[FetchedPrice], date | None]:
    """Die bereinigten Kurse und der früheste unbestätigte Sprung."""


# application/orderbook.py, _fetch_security nach upsert_fetched
with self._uow_factory() as uow:
    stored = uow.prices.fetched_for_security(security.id)
jumps = find_jumps(stored)
note = None
if jumps:
    try:
        splits = source.splits(listing.code, listing.exchange, jumps[0][0])
    except PriceSourceError as error:
        note = unconfirmed(jumps[0][1], str(error))
    else:
        adjusted, open_jump = adjust(stored, splits)
        # upsert_fetched(adjusted) in einer Transaktion; open_jump → note
```

- **AC-1, AC-6:** `fetch_prices` → `_fetch_security` → `find_jumps` →
  `splits` → `adjust` → `upsert_fetched`.
- **AC-2, AC-4:** `find_jumps` gibt nichts zurück, also kein Aufruf von
  `splits`.
- **AC-3:** derselbe Weg nach dem Speichern der ersten Historie.
- **AC-5:** `note` am `FetchResult` → `_depot_body.html`.

## Risks and triggers

- **Trigger interface:** Der Port bekommt eine Methode; der Fake in
  `tests/conftest.py` und `EodhdPriceSource` bekommen sie mit.
- **Antwort von EODHD:** Das Format der Split-Daten steht nur in der
  Doku von EODHD. Ein anderes Format ergibt „EODHD hat unerwartet
  geantwortet.“ als Hinweis, und keine Kurse ändern sich.
- **Tarif:** Liefert der kostenlose Tarif keine Split-Daten, bleibt der
  Hinweis aus AC-5. Der Produktinhaber kann die Kurse dann von Hand
  bereinigen oder den Tarif wechseln.
- **Echter Absturz:** Fällt ein Kurs wirklich auf weniger als 1/1,8, ohne
  Split, fragt jeder Abruf einmal nach. Die Kurse bleiben richtig, weil
  ohne Bestätigung nichts bereinigt wird.

## Decisions

- Nur bei einem Sprung nach Splits fragen, wegen des kostenlosen Tarifs
  (Produktinhaber, 2026-12-19).
- Bereinigt wird nur, was ein Split von EODHD bestätigt; gerundet auf
  vier Stellen (Q1).
