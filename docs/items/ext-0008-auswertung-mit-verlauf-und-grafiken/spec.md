---
schema: synapse/v1
type: spec
id: 'ext-0008'
title: 'Auswertung mit Verlauf und Grafiken'
description: 'Die Domäne rechnet Verlauf, Aufteilung, Gewinn je Position und Kursreihen; der Server schreibt sie als JSON in die Seite, und ein eigenes Skript zeichnet sie mit Apache ECharts, das als Datei unter static liegt (ADR-0007).'
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-12T12:00:00+01:00'
sources:
- id: intent
  resource: docs/items/ext-0008-auswertung-mit-verlauf-und-grafiken/intent.md
  title: Intent ext-0008
- id: wireframe
  resource: docs/items/ext-0008-auswertung-mit-verlauf-und-grafiken/wireframe.html
  title: Wireframe ext-0008
- id: spec-ext-0005
  resource: docs/items/ext-0005-dividenden-und-gesamtrendite/spec.md
  title: Spec ext-0005
adrs: ['0002', '0004', '0005', '0007']
triggers: [interface, dependency]
---

## Overview

Eine neue Seite `GET /analysis` mit dem Menüpunkt „Auswertung“ zeigt den
Verlauf des Depots (AC-1, AC-2), zwei Ringe zur Aufteilung (AC-3) und
den Gesamtgewinn je Position als Balken (AC-4); die Positionsseite
bekommt eine Kursgrafik (AC-5). Die Domäne rechnet alle Reihen; der
Server schreibt sie als JSON in die Seite, und ein kleines eigenes
Skript übergibt sie an Apache ECharts, das als Datei unter `static/`
liegt (AC-7, ADR-0007). Ohne Orders zeigt die Seite einen leeren Zustand
(AC-6).

**Voraussetzung:** ext-0002 bis ext-0007 liegen vollständig auf `main`.

## Design

- **Kurs an einem Tag.** `current_price` aus ext-0002 bekommt einen
  Parameter `as_of: date`: es zählen nur manuelle Kurse und Orderkurse an
  oder vor `as_of`, sonst gilt dieselbe Regel wie bisher (AC-2). Die
  heutige Bewertung ruft sie mit dem heutigen Datum.
- **Verlauf.** `domain/history.py`: `month_ends(first, today)` liefert
  die Monatsenden vom Monat der ersten Order bis vor heute und dazu
  heute. `depot_history(securities, today)` rechnet je Tag über alle
  Wertpapiere den Bestand und den Einstand der offenen Stück mit
  `allocate_fifo` auf den Trades bis zu diesem Tag und den Marktwert mit
  `current_price(as_of=Tag)`. Ein Wertpapier ohne Bestand an einem Tag
  zählt dort mit 0.
- **Aufteilung.** `allocation(positions, by)` mit `by` `security` oder
  `type` liefert Anteile mit Name, Marktwert und Prozent, nur offene
  Positionen, absteigend nach Marktwert; die Prozente rechnet die Domäne
  (ADR-0005), gerundet auf 0,01.
- **Gewinn je Position.** Die Balken nehmen `PositionValue.total_gain`
  aller Positionen aus ext-0005, auch geschlossener, absteigend.
- **Kursgrafik.** `price_series(trades, manual)` liefert die bekannten
  Kurse nach Datum mit Herkunft; `trade_marks(trades)` die Käufe und
  Verkäufe mit Datum, Art, Stück und Kurs.
- **Daten in die Seite.** Die Route baut aus den Reihen ein Dict und gibt
  es mit dem Filter `tojson` in `<script type="application/json"
  id="chart-data">` aus. Beträge stehen als JSON-Zahl mit zwei
  Nachkommastellen aus dem `Decimal`; erst der Browser macht daraus
  Gleitkommazahlen, nur zur Anzeige (architect, 2026-12-12).
- **Skript.** `static/charts.js` liest `chart-data`, baut je Grafik die
  Optionen für ECharts und formatiert Beträge und Daten im Hinweis mit
  `Intl.NumberFormat('de-DE', {style: 'currency', currency: 'EUR'})` und
  `toLocaleDateString('de-DE')` (AC-8). Es läuft bei `DOMContentLoaded`
  und nach `htmx:afterSwap`.
- **ECharts.** `static/echarts.min.js` in der neuesten Version der Reihe 6, in INC-1 festgelegt und in `static/README.md` mit Prüfsumme genannt (Produktinhaber, 2026-12-12), unverändert aus dem
  npm-Paket `echarts` (Apache-2.0); `static/README.md` nennt Version,
  Lizenz, Quelle und Prüfsumme für htmx und ECharts (ADR-0007).
- **Leerer Zustand.** Ohne Orders gibt die Route nur „Noch keine Orders
  erfasst.“ aus, ohne `chart-data` und ohne Skripte der Grafiken (AC-6).

## Interfaces

- **HTTP** (nur 127.0.0.1): neu `GET /analysis`; `GET /positions/{id}`
  enthält zusätzlich die Kursgrafik. Menüpunkt „Auswertung“ in
  `base.html`.
- **Statische Dateien:** neu `/static/echarts.min.js`,
  `/static/charts.js`, `static/README.md` (nicht ausgeliefert).
- **Schema:** keine Änderung.

## Program design

```python
# domain/history.py
@dataclass(frozen=True) class HistoryPoint: day: date; market_value: Decimal; cost: Decimal
def month_ends(first: date, today: date) -> list[date]
def depot_history(holdings: list[SecurityData], today: date) -> list[HistoryPoint]
    # SecurityData: Wertpapier mit Trades und manuellen Kursen, wie Orderbook.depot sie lädt

# domain/valuation.py  (Änderungen und neu)
def current_price(trades, manual, as_of: date) -> CurrentPrice | None
@dataclass(frozen=True) class Share: label: str; value: Decimal; pct: Decimal
def allocation(positions: list[PositionValue], by: Literal["security", "type"]) -> list[Share]
def price_series(trades, manual) -> list[tuple[date, Decimal, PriceOrigin]]
def trade_marks(trades) -> list[tuple[date, TradeKind, int, Decimal]]

# application/orderbook.py
def analysis(self) -> Analysis | None      # None: keine Orders
# Analysis: history, by_security, by_type, gains

# adapters/web/: Route /analysis, analysis.html, Kursgrafik in position.html,
#   static/charts.js, static/echarts.min.js, static/README.md
```

**Aufrufketten.**

- AC-1, AC-2: `GET /analysis` → `Orderbook.analysis` → `depot_history` →
  `month_ends`, `allocate_fifo`, `current_price(as_of)` → `chart-data`.
- AC-3, AC-4: `Orderbook.analysis` → `value_depot` → `allocation`,
  `total_gain` → `chart-data`.
- AC-5: `GET /positions/{id}` → `Orderbook.position` → `price_series`,
  `trade_marks` → `chart-data`.
- AC-6: `Orderbook.analysis` gibt `None` → leerer Zustand.
- AC-7, AC-8: `charts.js` mit `echarts.min.js` im Browser.

**Tests nach ADR-0004.** Unit: `month_ends` über Jahres- und
Monatsgrenzen, Schaltjahr; `depot_history` mit dem Beispiel (AC-1) und
einem Kurs nach einem Monatsende (AC-2); `current_price(as_of)`;
`allocation` nach Wertpapier und Art ohne geschlossene Positionen
(AC-3); `price_series` und `trade_marks` (AC-5). Web: `chart-data`
enthält die Reihen aus AC-1, AC-3, AC-4 und AC-5; leerer Zustand (AC-6);
keine Seite bindet `http://` oder `https://` ein, und die Prüfsummen in
`static/README.md` stimmen (AC-7). Den Hinweis im deutschen Format
(AC-8) und das Aussehen prüft die Person im Browser; ein Test im Browser
ist nicht Teil des Items.

## Risks and triggers

- **interface:** neue Route und neue statische Dateien.
- **dependency:** Apache ECharts, Reihe 6 (ADR-0007).
- **Gleitkomma im Browser:** nur zur Anzeige; alle Summen und Prozente
  rechnet die Domäne in `Decimal`.
- **Ohne Test im Browser:** `charts.js` ist nur von Hand geprüft; es
  bleibt klein und enthält keine Rechnung außer dem Formatieren.
- **Laufzeit des Verlaufs:** FIFO je Monatsende und Wertpapier; bei einem
  privaten Depot mit wenigen Jahren unkritisch.

## Decisions

- Verlauf je Monatsende und heute, mit dem letzten bekannten Kurs
  (Produktinhaber, 2026-12-12).
- Vier Grafiken: Verlauf, zwei Ringe, Balken, Kursgrafik der Position
  (Produktinhaber, 2026-12-12).
- Eigene Seite „Auswertung“ (Produktinhaber, 2026-12-12).
- Daten als JSON in der Seite, keine JSON-Routen (Produktinhaber,
  2026-12-12).
- ECharts als volle, unveränderte Datei unter `static/`, Regel in
  ADR-0007 (Produktinhaber, 2026-12-12).
