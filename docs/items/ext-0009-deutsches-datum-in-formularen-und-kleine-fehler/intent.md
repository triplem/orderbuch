---
schema: synapse/v1
type: intent
id: 'ext-0009'
title: 'Deutsches Datum in Formularen und kleine Fehler'
description: 'Alle Datumsfelder sind Textfelder im Format TT.MM.JJJJ, unabhängig von der Sprache des Browsers; dazu zwei kleine Fehler: Feldattribute werden nicht mehr escaped, und ein Depot nur aus geschlossenen Positionen zeigt seine Tabelle.'
profile: small
created: '2026-12-13T14:52:31+01:00'
blast_radius: {files: 9, directories: 3, interfaces: [], schemas: [], complexity: low}
generated:
  by: 'agent/claude-code:claude-opus-5-5'
  at: '2026-12-13T15:05:00+01:00'
sources:
- id: browser-test
  resource: Browsertest des Produktinhabers, 2026-12-13
  title: Datumsfelder erscheinen im US-Format
paths:
- src/orderbuch/adapters/web/app.py
- src/orderbuch/adapters/web/templates/**
- tests/web/**
---

## Goal

Ich als Anleger gebe jedes Datum im deutschen Format TT.MM.JJJJ ein und
sehe vorbelegte Daten in diesem Format, egal welche Sprache mein Browser
eingestellt hat. Dazu behebt das Item zwei kleine Fehler aus früheren
Items: Die Hinweise in den Feldern „Stück“, „Kurs“ und „Kosten“ erscheinen
wieder, und ein Depot nur aus geschlossenen Positionen zeigt seine
Tabelle statt „Noch keine Käufe erfasst.“.

## Value

Im Browsertest am 2026-12-13 zeigten alle Datumsfelder das US-Format,
weil `<input type="date">` die Sprache des Browsers nimmt und nicht die
der Seite. Die Oberfläche ist deutsch (ADR-0003), also soll es auch das
Datum sein. Die beiden Fehler sind klein und betreffen dieselben
Templates; sie kommen deshalb in dasselbe Item, vor der Auswertung
(ext-0008) (Produktinhaber, 2026-12-13).

## Acceptance criteria

Die Beispiele nutzen die Orders aus ext-0002 (Order 2 am 01.08.2025) und
die Dividende vom 15.06.2025 aus ext-0005; die Uhr steht auf dem
09.12.2026.

**AC-1** Given eines der fünf Formulare mit Datum (Kauf erfassen, Order
bearbeiten, Verkauf erfassen, Dividende erfassen oder bearbeiten,
manueller Kurs), when ich es öffne, then ist das Datum ein Textfeld mit
dem Platzhalter „TT.MM.JJJJ“ und nicht `type="date"`.

**AC-2** Given ein vorbelegtes Datum, when ich Order 2 bearbeite, die
Dividende vom 15.06.2025 bearbeite oder das Formular für einen manuellen
Kurs öffne, then steht dort „01.08.2025“, „15.06.2025“ bzw. „09.12.2026“.

**AC-3** Given ein Datumsfeld, when ich „1.8.2025“ oder „01.08.2025“
eingebe, then wird der 01.08.2025 gespeichert; bei „31.02.2025“ oder
„August“ steht dort „Bitte ein gültiges Datum angeben.“, und nichts wird
gespeichert. Nach einem Fehler steht im Feld wieder genau meine Eingabe.

**AC-4** Given das Formular „Kauf erfassen“, when ich es öffne, then hat
das Feld „Stück“ `inputmode="numeric"` und den Platzhalter „ganze Zahl“,
und kein Feld enthält `&#34;` in seinen Attributen (Fehler aus ext-0002).

**AC-5** Given ein Depot nur aus einer geschlossenen Position mit
realisiertem Gewinn 0,00 € und einer Dividende über 5,00 €, when ich die
Depotübersicht öffne, then zeigt sie die Summenzeile mit Dividenden 5,00
und den Schalter für geschlossene Positionen, nicht „Noch keine Käufe
erfasst.“. Ohne jede Order steht weiter „Noch keine Käufe erfasst.“
(Fehler aus ext-0004 INC-4).

## Out of scope

- Ein eigener Kalender zum Auswählen des Datums.
- Andere Formate als TT.MM.JJJJ und das ISO-Format, das der Server
  schon versteht.
- Zahlen im Format des Browsers; die Betragsfelder sind schon Textfelder.

(Produktinhaber, 2026-12-13)

## Blast radius

Nur die Oberfläche und eine Bedingung der Depotübersicht; Daten, Schema
und Rechnung bleiben gleich.

- **Dateien** (9 in 3 Verzeichnissen): `_field.html` und `depot.html`
  unter `adapters/web/templates/`, `adapters/web/app.py` (Vorbelegung,
  leeres Depot), unter `tests/web/` ein neues `test_form_dates.py` sowie
  `test_order_edit.py`, `test_dividends.py`, `test_prices.py`,
  `test_purchase.py` und
  `test_depot.py`. Die fünf Formular-Templates bleiben unverändert, weil
  das Makro `field` das Datumsfeld baut.
- **Schnittstellen:** keine; die Felder senden weiter `date` als Text.
- **Schemata:** keine.
- **Komplexität:** low. Personenbezogene Daten behandelt das Item nicht.

## Approach

- **Datum.** Das Makro `field` in `_field.html` gibt ein Feld mit
  `type="date"` als `type="text"` mit `placeholder="TT.MM.JJJJ"` aus;
  die fünf Formulare rufen es schon mit `type="date"` auf und bleiben
  unverändert. `_parse_date` in `domain/validation.py` versteht
  TT.MM.JJJJ und ISO schon und bleibt unverändert. Die Vorbelegung in
  `app.py` nimmt `_german_date` statt `isoformat()`.
- **Attribute.** `attrs` wird im Makro mit `|safe` ausgegeben; die Werte
  stehen fest in den Templates und kommen nie aus einer Eingabe.
- **Leeres Depot.** Ist die Liste der angezeigten Positionen leer, fragt
  die Route `GET /` in `app.py` `Orderbook.depot(include_closed=True)`
  und zeigt die Tabelle, sobald es dort eine Position gibt; die
  Bedingung in `depot.html` nimmt diesen Wert statt `depot.realized`.
  Domäne und Anwendung bleiben unverändert (Produktinhaber,
  2026-12-13).
- **Commits.** Jeder der drei Fixes kommt in einen eigenen Code-Commit
  mit `Fixes:` für das Inkrement, das den Fehler gebracht hat; das
  Inkrement ermittelt der Lauf aus `git log`.

## Steps

1. Tests zuerst in `tests/web/`: AC-1 bis AC-5. Bestehende Tests, die
   `type="date"` oder ISO-Werte im Feld erwarten (`test_order_edit.py`,
   `test_dividends.py`, `test_prices.py`), werden im selben Commit auf
   das deutsche Format umgestellt. Sie scheitern, weil die Felder noch
   `type="date"` und ISO-Werte haben.
2. Code: Datumsfelder und Vorbelegung (AC-1 bis AC-3).
3. Code: `attrs` ohne Escaping (AC-4).
4. Code: Bedingung des leeren Depots (AC-5).
5. Verifikation: Build grün; im Browser mit englischer Spracheinstellung
   ein Datum eingeben und eine Order bearbeiten.
